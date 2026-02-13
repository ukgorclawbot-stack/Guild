from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.module_hive_runtime import ModuleHiveRuntime, ModuleKernel
from core.module_kernels import (
    MerlinKernel,
    HubKernel,
    MaelstromKernel,
    LocalAgentKernel,
    MyFortressKernel,
    AndroidAppKernel,
    PluginShelfKernel,
    ProjectShellKernel,
)
from core.hive_evolution import HiveNodeType, HiveIntelligenceLevel


@dataclass
class ModuleManifest:
    module_id: str
    name: str
    root: Path
    kernel: Dict[str, Any] = field(default_factory=dict)
    hive: Dict[str, Any] = field(default_factory=dict)
    plugins: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ModuleRegistry:
    def __init__(
        self,
        hub: Any,
        workspace_root: Optional[Path] = None,
        *,
        dedupe_state_path: Optional[Path] = None,
    ) -> None:
        self.hub = hub
        self.workspace_root = workspace_root or Path.cwd()
        self.manifests: Dict[str, ModuleManifest] = {}
        self.hives: Dict[str, ModuleHiveRuntime] = {}
        self._ack_listener_registered = False
        self._seen_messages: Dict[str, float] = {}
        self._last_sequences: Dict[str, int] = {}
        self._seen_ttl = self._read_int_env("AAS_HIVE_DEDUPE_TTL", 300)
        self._seen_max = self._read_int_env("AAS_HIVE_DEDUPE_MAX", 2048)

        self._dedupe_persist_enabled = os.getenv(
            "AAS_HIVE_DEDUPE_PERSIST", "true"
        ).strip().lower() in {"1", "true", "yes", "on"}
        try:
            self._dedupe_persist_interval = float(
                os.getenv("AAS_HIVE_DEDUPE_PERSIST_INTERVAL_SEC", "5")
            )
        except Exception:
            self._dedupe_persist_interval = 5.0
        self._dedupe_dirty = False
        self._dedupe_last_persist_at = 0.0

        instance_id = (
            getattr(getattr(hub, "config", None), "instance_id", None)
            or os.getenv("AAS_INSTANCE_ID")
            or "primary"
        )
        default_path = (
            Path("artifacts") / "hives" / f"dedupe_state.{str(instance_id)}.json"
        )
        self._dedupe_state_path = dedupe_state_path or default_path
        self._load_dedupe_state()
        self._load_manifests()

    def _load_dedupe_state(self) -> None:
        if not self._dedupe_persist_enabled:
            return
        path = self._dedupe_state_path
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(payload, dict):
            return
        seen = payload.get("seen")
        last_sequences = payload.get("last_sequences")
        if isinstance(seen, dict):
            try:
                self._seen_messages.update({str(k): float(v) for k, v in seen.items()})
            except Exception:
                pass
        if isinstance(last_sequences, dict):
            try:
                self._last_sequences.update(
                    {str(k): int(v) for k, v in last_sequences.items()}
                )
            except Exception:
                pass

        # Prune immediately on load.
        now = time.time()
        if self._seen_ttl > 0:
            expired = [
                msg_id
                for msg_id, ts in self._seen_messages.items()
                if (now - ts) > self._seen_ttl
            ]
            for msg_id in expired:
                self._seen_messages.pop(msg_id, None)
        if len(self._seen_messages) > self._seen_max:
            sorted_items = sorted(self._seen_messages.items(), key=lambda item: item[1])
            trim = len(self._seen_messages) - self._seen_max
            for msg_id, _ in sorted_items[:trim]:
                self._seen_messages.pop(msg_id, None)

    def _persist_dedupe_state(self, now: float) -> None:
        if not self._dedupe_persist_enabled:
            return
        path = self._dedupe_state_path
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            payload = {
                "version": 1,
                "updated_at": now,
                "seen": self._seen_messages,
                "last_sequences": self._last_sequences,
            }
            tmp.write_text(
                json.dumps(payload, indent=2, ensure_ascii=True) + "\n",
                encoding="utf-8",
            )
            tmp.replace(path)
            self._dedupe_last_persist_at = now
            self._dedupe_dirty = False
        except Exception as exc:
            logger.debug(f"Failed to persist hive dedupe state: {exc}")

    def _maybe_persist_dedupe_state(self, now: float) -> None:
        if not self._dedupe_persist_enabled:
            return
        if not self._dedupe_dirty:
            return
        if self._dedupe_persist_interval <= 0:
            self._persist_dedupe_state(now)
            return
        if (now - self._dedupe_last_persist_at) >= self._dedupe_persist_interval:
            self._persist_dedupe_state(now)

    def flush_dedupe_state(self) -> None:
        """Force persist current dedupe state."""

        now = time.time()
        self._persist_dedupe_state(now)

    @staticmethod
    def _read_int_env(name: str, default: int) -> int:
        raw = os.getenv(name)
        if raw is None:
            return default
        try:
            return int(raw)
        except Exception:
            return default

    def _note_message_seen(
        self,
        message_id: str,
        *,
        module_id: Optional[str] = None,
        sequence: Optional[Any] = None,
    ) -> bool:
        now = time.time()
        duplicate = False
        prior = self._seen_messages.get(message_id)
        if prior is not None:
            if self._seen_ttl <= 0 or (now - prior) <= self._seen_ttl:
                duplicate = True

        self._seen_messages[message_id] = now
        self._dedupe_dirty = True

        if module_id and sequence is not None:
            try:
                seq_val = int(sequence)
            except Exception:
                seq_val = None
            if seq_val is not None:
                last_seq = self._last_sequences.get(module_id)
                if last_seq is not None and seq_val <= last_seq:
                    duplicate = True
                if last_seq is None or seq_val > last_seq:
                    self._last_sequences[module_id] = seq_val
                    self._dedupe_dirty = True

        if self._seen_ttl > 0:
            expired = [
                msg_id
                for msg_id, ts in self._seen_messages.items()
                if (now - ts) > self._seen_ttl
            ]
            for msg_id in expired:
                self._seen_messages.pop(msg_id, None)

        if len(self._seen_messages) > self._seen_max:
            sorted_items = sorted(self._seen_messages.items(), key=lambda item: item[1])
            trim = len(self._seen_messages) - self._seen_max
            for msg_id, _ in sorted_items[:trim]:
                self._seen_messages.pop(msg_id, None)

        self._maybe_persist_dedupe_state(now)
        return duplicate

    def _load_manifest_file(self, path: Path) -> Optional[ModuleManifest]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Failed to load module manifest {path}: {exc}")
            return None

        module_id = str(payload.get("id") or payload.get("module_id") or "")
        name = str(payload.get("name") or module_id or path.parent.name)
        if not module_id:
            logger.warning(f"Module manifest {path} missing id")
            return None

        hive_data = {}
        hive_path = path.parent / "aas-hive.json"
        if hive_path.exists():
            try:
                hive_data = json.loads(hive_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning(f"Failed to load hive manifest {hive_path}: {exc}")

        manifest = ModuleManifest(
            module_id=module_id,
            name=name,
            root=path.parent,
            kernel=payload.get("kernel", {}),
            hive={**payload.get("hive", {}), **hive_data},
            plugins=payload.get("plugins", {}),
            metadata=payload.get("metadata", {}),
        )
        return manifest

    def _load_manifests(self) -> None:
        root = self.workspace_root
        root_manifest_path = root / "aas-module.json"
        if root_manifest_path.exists():
            manifest = self._load_manifest_file(root_manifest_path)
            if manifest:
                self.manifests[manifest.module_id] = manifest
        for candidate in root.iterdir():
            if not candidate.is_dir():
                continue
            manifest_path = candidate / "aas-module.json"
            if not manifest_path.exists():
                continue
            manifest = self._load_manifest_file(manifest_path)
            if manifest:
                self.manifests[manifest.module_id] = manifest

        if "merlin" not in self.manifests:
            merlin_root = root / "Merlin"
            if merlin_root.exists():
                self.manifests["merlin"] = ModuleManifest(
                    module_id="merlin",
                    name="Merlin",
                    root=merlin_root,
                    kernel={"type": "process"},
                    hive={"swarm_enabled": True},
                    plugins={"paths": ["Merlin/plugins"]},
                    metadata={"source": "default"},
                )

    def _create_kernel(self, manifest: ModuleManifest) -> ModuleKernel:
        if manifest.module_id in {"hub-core", "core"}:
            return HubKernel(self.hub, manifest)
        if manifest.module_id == "merlin":
            return MerlinKernel(self.hub, manifest)
        if manifest.module_id == "maelstrom":
            return MaelstromKernel(self.hub, manifest)
        if manifest.module_id in {"local-agent", "local_agent"}:
            return LocalAgentKernel(self.hub, manifest)
        if manifest.module_id in {"myfortress", "my_fortress"}:
            return MyFortressKernel(self.hub, manifest)
        if manifest.module_id in {"android", "android_app", "android-app"}:
            return AndroidAppKernel(self.hub, manifest)
        if manifest.module_id in {"library", "workbench"}:
            return PluginShelfKernel(self.hub, manifest)
        if manifest.module_id in {
            "guild-tray",
            "handoff-utility",
            "installer",
            "ui-audit-runner",
            "ui-audit-diff",
            "ui-audit-selfcapture",
            "functional-test-runner",
        }:
            return ProjectShellKernel(self.hub, manifest)
        if manifest.module_id == "guild":
            try:
                kernel = self.hub.guild_kernel
                if kernel is not None:
                    return kernel
            except Exception:
                kernel = None
            try:
                from core.guild_kernel import (
                    GuildKernel,
                    MarkdownGuildAdapter,
                    LinearGuildAdapter,
                )

                kernel = GuildKernel(hub=self.hub, manifest=manifest)
                try:
                    task_manager = getattr(self.hub, "tasks", None)
                    guild_manager = task_manager.guild if task_manager else None
                except Exception:
                    task_manager = None
                    guild_manager = None
                markdown_adapter = MarkdownGuildAdapter(
                    task_manager=task_manager,
                    guild_manager=guild_manager,
                )
                kernel.register_adapter(markdown_adapter, primary=True)
                kernel.register_adapter(LinearGuildAdapter(config=self.hub.config))
                return kernel
            except Exception as exc:
                raise ValueError(f"Failed to initialize guild kernel: {exc}") from exc
        raise ValueError(f"Unsupported module: {manifest.module_id}")

    async def start_all(self) -> List[Any]:
        tasks: List[Any] = []
        self._register_ack_listener()
        for module_id, manifest in self.manifests.items():
            if module_id in self.hives:
                continue
            try:

                def _as_int(value: Any, default: int) -> int:
                    try:
                        return int(value)
                    except Exception:
                        return default

                kernel = self._create_kernel(manifest)
                hive_config = manifest.hive or {}
                max_repairs = hive_config.get("max_recursive_repairs")
                if max_repairs is None:
                    max_repairs = hive_config.get("repair", {}).get("max_attempts", 3)
                verify_interval = hive_config.get("verify_interval_sec")
                if verify_interval is None:
                    verify_interval = hive_config.get("verification", {}).get(
                        "interval_sec", 20
                    )
                repair_backoff = hive_config.get("repair_backoff_sec")
                if repair_backoff is None:
                    repair_backoff = hive_config.get("repair", {}).get("backoff_sec", 5)
                heartbeat_interval = hive_config.get("heartbeat_interval_sec")
                if heartbeat_interval is None:
                    heartbeat_interval = hive_config.get("communication", {}).get(
                        "heartbeat_sec", 30
                    )
                require_ack = bool(
                    hive_config.get("require_ack")
                    or hive_config.get("communication", {}).get("require_ack", False)
                )
                retries = hive_config.get("retries")
                if retries is None:
                    retries = hive_config.get("communication", {}).get("retries", 2)

                communication = hive_config.get("communication", {})
                channels = communication.get("channels")
                if not isinstance(channels, list) or not channels:
                    channels = None

                nats_subject_prefix = communication.get("nats_subject_prefix")
                if isinstance(nats_subject_prefix, str):
                    nats_subject_prefix = nats_subject_prefix.strip() or None
                else:
                    nats_subject_prefix = None

                storage_root = communication.get("storage_root")
                storage_root_path: Optional[Path] = None
                if isinstance(storage_root, str) and storage_root.strip():
                    storage_root_path = Path(storage_root.strip())
                    if not storage_root_path.is_absolute():
                        storage_root_path = self.workspace_root / storage_root_path

                hive_core = None
                if os.getenv("AAS_HIVE_CORE_ENABLED", "true").lower() in {
                    "1",
                    "true",
                    "yes",
                    "on",
                }:
                    hive_core = getattr(self.hub, "hive_core", None)

                hive = ModuleHiveRuntime(
                    hub=self.hub,
                    module_id=module_id,
                    kernel=kernel,
                    swarm_enabled=bool(hive_config.get("swarm_enabled", True)),
                    verify_interval_sec=_as_int(verify_interval, 20),
                    repair_backoff_sec=_as_int(repair_backoff, 5),
                    max_recursive_repairs=_as_int(max_repairs, 3),
                    heartbeat_interval_sec=_as_int(heartbeat_interval, 30),
                    hive_core=hive_core,
                    default_require_ack=require_ack,
                    default_retries=_as_int(retries, 2),
                    communication_channels=channels,
                    communication_storage_root=storage_root_path,
                    nats_subject_prefix=nats_subject_prefix,
                )
                module_tasks = await hive.start()
                tasks.extend(module_tasks)
                self.hives[module_id] = hive
                logger.info(f"Module hive started: {module_id}")

                if hive_core:
                    node_type = HiveNodeType.PLUGIN_NODE
                    if module_id in {"hub-core", "core"}:
                        node_type = HiveNodeType.CORE_HUB
                    elif module_id == "merlin":
                        node_type = HiveNodeType.MERLIN_AGENT
                    elif module_id == "maelstrom":
                        node_type = HiveNodeType.EXTERNAL_SYSTEM
                    elif module_id in {"myfortress", "my_fortress"}:
                        node_type = HiveNodeType.EXTERNAL_SYSTEM
                    elif module_id in {"local-agent", "local_agent"}:
                        node_type = HiveNodeType.EDGE_GATEWAY
                    elif module_id in {"android", "android_app", "android-app"}:
                        node_type = HiveNodeType.EXTERNAL_SYSTEM
                    elif module_id == "guild":
                        node_type = HiveNodeType.EXTERNAL_SYSTEM
                    elif module_id in {
                        "guild-tray",
                        "handoff-utility",
                        "installer",
                        "ui-audit-runner",
                        "ui-audit-diff",
                        "ui-audit-selfcapture",
                        "functional-test-runner",
                    }:
                        node_type = HiveNodeType.EXTERNAL_SYSTEM
                    await hive_core.register_hive_node(
                        node_id=f"module:{module_id}",
                        node_type=node_type,
                        intelligence_level=HiveIntelligenceLevel.ADAPTIVE,
                        capabilities=kernel.capabilities(),
                        metadata={
                            "module_id": module_id,
                            "display_name": kernel.display_name,
                        },
                    )
                try:
                    node_type_label = "plugin_node"
                    if module_id in {"hub-core", "core"}:
                        node_type_label = "core_hub"
                    elif module_id == "merlin":
                        node_type_label = "merlin_agent"
                    elif module_id == "maelstrom":
                        node_type_label = "external_system"
                    elif module_id in {"myfortress", "my_fortress"}:
                        node_type_label = "external_system"
                    elif module_id in {"local-agent", "local_agent"}:
                        node_type_label = "edge_gateway"
                    elif module_id in {"android", "android_app", "android-app"}:
                        node_type_label = "external_system"
                    elif module_id == "guild":
                        node_type_label = "external_system"
                    self.hub.register_swarm_node(
                        node_id=f"module:{module_id}",
                        node_type=node_type_label,
                        capabilities=kernel.capabilities(),
                        metadata={
                            "module_id": module_id,
                            "display_name": kernel.display_name,
                        },
                    )
                except Exception as exc:
                    logger.debug(f"Swarm registration failed for {module_id}: {exc}")
            except Exception as exc:
                logger.warning(f"Failed to start module hive {module_id}: {exc}")
        return tasks

    def _register_ack_listener(self) -> None:
        if self._ack_listener_registered:
            return
        if not hasattr(self.hub, "events") or self.hub.events is None:
            return

        def _maybe_ack(envelope: Any) -> None:
            try:
                if getattr(envelope, "event_type", "") == "hive.ack":
                    return
                payload = getattr(envelope, "payload", None)
                if not isinstance(payload, dict):
                    return
                if not payload.get("require_ack"):
                    return
                message_id = payload.get("message_id")
                if not message_id:
                    return
                module_id = payload.get("module_id")
                sequence = payload.get("sequence")
                duplicate = self._note_message_seen(
                    message_id,
                    module_id=module_id,
                    sequence=sequence,
                )
                ack_payload = {
                    "message_id": message_id,
                    "module_id": module_id,
                    "sequence": sequence,
                    "duplicate": duplicate,
                    "source": "hub",
                }
                self.hub.events.emit(
                    "hive.ack",
                    ack_payload,
                    source_component="module-hive",
                )
            except Exception:
                return

        self.hub.events.subscribe("*", _maybe_ack)
        self._ack_listener_registered = True

    async def stop_all(self) -> None:
        for hive in self.hives.values():
            await hive.stop()

    def status_all(self) -> Dict[str, Any]:
        return {
            "modules": [hive.status() for hive in self.hives.values()],
            "count": len(self.hives),
        }

    def status_one(self, module_id: str) -> Dict[str, Any]:
        hive = self.hives.get(module_id)
        if not hive:
            return {"error": "module_not_found", "module_id": module_id}
        return hive.status()

    def find_capability(
        self, capability: str, provider: Optional[str] = None
    ) -> Optional[ModuleHiveRuntime]:
        if provider:
            provider_key = provider.lower()
            for module_id, hive in self.hives.items():
                if provider_key not in {
                    module_id.lower(),
                    hive.kernel.display_name.lower(),
                }:
                    continue
                if capability in hive.kernel.capabilities():
                    return hive
                return None

        for hive in self.hives.values():
            if capability in hive.kernel.capabilities():
                return hive
        return None
