from __future__ import annotations

import asyncio
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from core.comm.envelope import HiveCommEnvelope
from core.comm.nats_publisher import NatsPublisher
from core.comm.validate import validate_outbound_or_log


@dataclass
class VerificationResult:
    ok: bool
    issues: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)


class ModuleKernel:
    module_id: str
    display_name: str

    def health(self) -> Dict[str, Any]:
        raise NotImplementedError

    def verify(self) -> VerificationResult:
        raise NotImplementedError

    def repair(self, reason: str, attempt: int) -> Dict[str, Any]:
        raise NotImplementedError

    def capabilities(self) -> List[str]:
        return []

    def handle_capability(self, capability: str, args: Dict[str, Any]) -> Any:
        raise NotImplementedError


class RedundantMessenger:
    def __init__(
        self,
        hub: Any,
        module_id: str,
        *,
        channels: Optional[List[str]] = None,
        outbox_root: Optional[Path] = None,
        nats_subject_prefix: Optional[str] = None,
        nats_publisher: Optional[NatsPublisher] = None,
    ) -> None:
        self.hub = hub
        self.module_id = module_id
        self.channels = [
            str(c).strip().lower() for c in (channels or ["event_bus", "outbox"])
        ]
        self.pending_acks: Dict[str, Dict[str, Any]] = {}
        base_root = outbox_root or (Path("artifacts") / "hives" / module_id)
        self.outbox_dir = base_root / "outbox"
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        self._sequence_path = base_root / "sequence.json"
        self._outbox_index_path = self.outbox_dir / "outbox_index.json"
        self._sequence = self._load_sequence()
        self._outbox_index: Dict[str, int] = self._load_outbox_index()
        max_index = os.getenv("AAS_HIVE_OUTBOX_MAX_INDEX", "4096")
        try:
            self._max_outbox_index = int(max_index)
        except Exception:
            self._max_outbox_index = 4096

        self._nats_subject_prefix = (
            nats_subject_prefix
            or os.getenv("AAS_HIVE_NATS_SUBJECT", "aas.hive").strip()
            or "aas.hive"
        )
        nats_url = NatsPublisher.resolve_url(getattr(hub, "config", None))
        nats_token = NatsPublisher.resolve_token(getattr(hub, "config", None))
        self._nats = nats_publisher or NatsPublisher(
            nats_url, subject_prefix=self._nats_subject_prefix, token=nats_token
        )

        self._nats_cursor_path = base_root / "outbox" / "nats_cursor.json"
        self._nats_cursor_sequence = self._load_nats_cursor()

        # Delivery cursor (ACK-based). Only relevant when require_ack is used.
        self._acked_cursor_path = base_root / "outbox" / "acked_cursor.json"
        self._acked_cursor_sequence, self._acked_buffer = self._load_acked_cursor()
        self._prune_acked_enabled = os.getenv(
            "AAS_HIVE_OUTBOX_PRUNE_ACKED", "true"
        ).strip().lower() in {"1", "true", "yes", "on"}
        try:
            self._prune_acked_batch = int(
                os.getenv("AAS_HIVE_OUTBOX_PRUNE_ACKED_BATCH", "200")
            )
        except Exception:
            self._prune_acked_batch = 200

    def _load_acked_cursor(self) -> tuple[int, set[int]]:
        if not self._acked_cursor_path.exists():
            return 0, set()
        try:
            payload = json.loads(self._acked_cursor_path.read_text(encoding="utf-8"))
            acked_up_to = int(payload.get("acked_up_to", 0))
            buffered = payload.get("buffered", [])
            buffer_set = set(
                int(x) for x in buffered if isinstance(x, (int, float, str))
            )
            buffer_set = {x for x in buffer_set if x > acked_up_to}
            return max(0, acked_up_to), buffer_set
        except Exception:
            return 0, set()

    def _persist_acked_cursor(self) -> None:
        try:
            self._acked_cursor_path.parent.mkdir(parents=True, exist_ok=True)
            buffered = sorted(list(self._acked_buffer))
            # Cap file size.
            if len(buffered) > 256:
                buffered = buffered[-256:]
            self._acked_cursor_path.write_text(
                json.dumps(
                    {
                        "acked_up_to": int(self._acked_cursor_sequence),
                        "buffered": buffered,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug(f"Failed to persist hive ACK cursor: {exc}")

    def _prune_acked_outbox(self) -> None:
        """Remove outbox entries that are confirmed delivered (ACKed).

        This prunes only ACK-required messages with `sequence <= acked_up_to`.
        Non-ACK messages are handled by the existing max-index pruning.
        """

        if not self._prune_acked_enabled:
            return
        cutoff = int(self._acked_cursor_sequence)
        if cutoff <= 0:
            return

        removed = 0
        changed = False
        for msg_id, seq in list(self._outbox_index.items()):
            if removed >= self._prune_acked_batch:
                break
            try:
                seq_int = int(seq)
            except Exception:
                continue
            if seq_int <= 0 or seq_int > cutoff:
                continue

            path = self.outbox_dir / f"{seq_int:012d}_{msg_id}.json"
            require_ack = False
            if path.exists():
                try:
                    envelope = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(envelope, dict):
                        require_ack = bool(
                            envelope.get("require_ack")
                            or (
                                isinstance(envelope.get("payload"), dict)
                                and envelope["payload"].get("require_ack")
                            )
                        )
                except Exception:
                    # If we can't parse it, keep it.
                    continue
            # Only prune ACK-required messages.
            if not require_ack:
                continue

            try:
                if path.exists():
                    path.unlink()
            except Exception:
                pass
            self._outbox_index.pop(msg_id, None)
            changed = True
            removed += 1

        if changed:
            self._persist_outbox_index()

    def _load_nats_cursor(self) -> int:
        try:
            if not self._nats_cursor_path.exists():
                return 0
            payload = json.loads(self._nats_cursor_path.read_text(encoding="utf-8"))
            return int(payload.get("last_sequence", 0))
        except Exception:
            return 0

    def _persist_nats_cursor(self) -> None:
        try:
            self._nats_cursor_path.parent.mkdir(parents=True, exist_ok=True)
            self._nats_cursor_path.write_text(
                json.dumps(
                    {"last_sequence": int(self._nats_cursor_sequence)}, indent=2
                ),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug(f"Failed to persist hive NATS cursor: {exc}")

    def _iter_outbox_messages(self) -> List[Path]:
        paths: List[Path] = []
        try:
            for path in self.outbox_dir.glob("*.json"):
                if path.name == self._outbox_index_path.name:
                    continue
                if path.name == self._nats_cursor_path.name:
                    continue
                if path.name == self._acked_cursor_path.name:
                    continue
                paths.append(path)
        except Exception:
            return []
        # filenames are prefixed with a zero-padded sequence
        paths.sort(key=lambda p: p.name)
        return paths

    async def replay_outbox_to_nats_once(self, *, max_messages: int = 100) -> int:
        if "nats" not in self.channels:
            return 0
        if "outbox" not in self.channels:
            return 0
        published = 0
        advanced = False

        for path in self._iter_outbox_messages():
            if published >= max_messages:
                break

            stem = path.stem
            if "_" not in stem:
                continue
            prefix, _msg_id = stem.split("_", 1)
            if not prefix.isdigit():
                continue
            try:
                seq = int(prefix)
            except Exception:
                continue
            # For ACK-required messages, replay is delivery-oriented (ACK cursor).
            # For non-ACK messages, replay is publish-oriented (NATS cursor).

            try:
                envelope = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                # Bad entry; skip but advance cursor so we don't get stuck.
                self._nats_cursor_sequence = seq
                advanced = True
                continue
            if not isinstance(envelope, dict):
                self._nats_cursor_sequence = seq
                advanced = True
                continue

            # Ensure source instance is present for ignore-self bridges.
            if "source" not in envelope:
                instance_id = getattr(
                    getattr(self.hub, "config", None), "instance_id", None
                ) or os.getenv("AAS_INSTANCE_ID")
                if instance_id:
                    envelope = dict(envelope)
                    envelope["source"] = {
                        "service": "aas-hub",
                        "component": "module-hive",
                        "instanceId": instance_id,
                        "plugin": self.module_id,
                    }

            event_type = str(envelope.get("event_type") or "")
            if not event_type:
                self._nats_cursor_sequence = seq
                advanced = True
                continue

            # Don't replay transient heartbeats or acks.
            if event_type in {"hive.heartbeat", "hive.ack"}:
                self._nats_cursor_sequence = seq
                advanced = True
                continue

            require_ack = bool(
                envelope.get("require_ack")
                or (
                    isinstance(envelope.get("payload"), dict)
                    and envelope["payload"].get("require_ack")
                )
            )

            if require_ack:
                if seq <= self._acked_cursor_sequence:
                    continue
            else:
                if seq <= self._nats_cursor_sequence:
                    continue

            ok = await self._nats.try_publish(self.module_id, event_type, envelope)
            if not ok:
                break

            if not require_ack:
                self._nats_cursor_sequence = seq
                advanced = True
            published += 1

            if published % 10 == 0:
                self._persist_nats_cursor()

        if advanced:
            self._persist_nats_cursor()
        return published

    async def outbox_replay_loop(self) -> None:
        interval_raw = os.getenv("AAS_HIVE_OUTBOX_REPLAY_INTERVAL_SEC", "5")
        batch_raw = os.getenv("AAS_HIVE_OUTBOX_REPLAY_BATCH", "100")
        try:
            interval = float(interval_raw)
        except Exception:
            interval = 5.0
        try:
            batch = int(batch_raw)
        except Exception:
            batch = 100
        interval = max(1.0, interval)
        batch = max(1, batch)
        while True:
            try:
                await self.replay_outbox_to_nats_once(max_messages=batch)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug(f"Hive outbox replay loop error: {exc}")
            await asyncio.sleep(interval)

    def _load_sequence(self) -> int:
        if not self._sequence_path.exists():
            return 0
        try:
            payload = json.loads(self._sequence_path.read_text(encoding="utf-8"))
            return int(payload.get("sequence", 0))
        except Exception:
            return 0

    def _persist_sequence(self) -> None:
        try:
            self._sequence_path.parent.mkdir(parents=True, exist_ok=True)
            self._sequence_path.write_text(
                json.dumps({"sequence": self._sequence}, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug(f"Failed to persist hive sequence: {exc}")

    def _next_sequence(self) -> int:
        self._sequence += 1
        self._persist_sequence()
        return self._sequence

    def _load_outbox_index(self) -> Dict[str, int]:
        if self._outbox_index_path.exists():
            try:
                payload = json.loads(
                    self._outbox_index_path.read_text(encoding="utf-8")
                )
                index = {str(key): int(value) for key, value in (payload or {}).items()}
                if index:
                    self._sequence = max(self._sequence, max(index.values()))
                return index
            except Exception:
                return {}
        index: Dict[str, int] = {}
        try:
            for path in self.outbox_dir.glob("*.json"):
                if path.name == self._outbox_index_path.name:
                    continue
                stem = path.stem
                if "_" not in stem:
                    continue
                prefix, msg_id = stem.split("_", 1)
                if not prefix.isdigit():
                    continue
                try:
                    seq = int(prefix)
                except Exception:
                    continue
                index[msg_id] = seq
            if index:
                self._sequence = max(self._sequence, max(index.values()))
        except Exception:
            return {}
        return index

    def _persist_outbox_index(self) -> None:
        try:
            self._outbox_index_path.write_text(
                json.dumps(self._outbox_index, indent=2), encoding="utf-8"
            )
        except Exception as exc:
            logger.debug(f"Failed to persist hive outbox index: {exc}")

    def _prune_outbox_index(self) -> None:
        if len(self._outbox_index) <= self._max_outbox_index:
            return
        sorted_items = sorted(self._outbox_index.items(), key=lambda item: item[1])
        remove_count = len(self._outbox_index) - self._max_outbox_index
        for msg_id, seq in sorted_items[:remove_count]:
            self._outbox_index.pop(msg_id, None)
            candidate = self.outbox_dir / f"{seq:012d}_{msg_id}.json"
            if candidate.exists():
                try:
                    candidate.unlink()
                except Exception:
                    pass
        self._persist_outbox_index()

    def _record_outbox(self, envelope: Dict[str, Any]) -> None:
        try:
            if not validate_outbound_or_log(envelope, context="hive-outbox"):
                return
            msg_id = envelope.get("message_id", uuid.uuid4().hex[:8])
            if msg_id in self._outbox_index:
                return
            sequence = envelope.get("sequence")
            if sequence is None:
                sequence = self._next_sequence()
                envelope["sequence"] = sequence
                payload = envelope.get("payload")
                if isinstance(payload, dict):
                    payload.setdefault("sequence", sequence)
            self._outbox_index[msg_id] = int(sequence)
            target = self.outbox_dir / f"{int(sequence):012d}_{msg_id}.json"
            target.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
            self._persist_outbox_index()
            self._prune_outbox_index()
        except Exception as exc:
            logger.debug(f"Failed to persist hive outbox message: {exc}")

    async def send(
        self,
        event_type: str,
        payload: Dict[str, Any],
        *,
        require_ack: bool = False,
        retries: int = 2,
        retry_delay: float = 4.0,
    ) -> str:
        payload = dict(payload)
        message_id = payload.get("message_id") or uuid.uuid4().hex
        sequence = payload.get("sequence") or self._next_sequence()
        payload["sequence"] = sequence

        env = HiveCommEnvelope.build(
            module_id=self.module_id,
            event_type=event_type,
            payload=payload,
            sequence=int(sequence),
            require_ack=require_ack,
            message_id=str(message_id),
            source={
                "service": "aas-hub",
                "component": "module-hive",
                "instanceId": getattr(
                    getattr(self.hub, "config", None), "instance_id", None
                )
                or os.getenv("AAS_INSTANCE_ID"),
                "plugin": self.module_id,
            },
        )
        envelope = env.to_dict()

        if not validate_outbound_or_log(envelope, context="hive-messenger:send"):
            return str(message_id)

        if "event_bus" in self.channels:
            if hasattr(self.hub, "events") and self.hub.events:
                self.hub.events.emit(
                    event_type,
                    envelope,
                    source_component="module-hive",
                    source_plugin=self.module_id,
                )

        if "nats" in self.channels:
            try:
                await self._nats.publish(self.module_id, event_type, envelope)
            except Exception as exc:
                logger.debug(f"Hive NATS publish failed: {exc}")

        if "outbox" in self.channels:
            self._record_outbox(envelope)

        if require_ack:
            self.pending_acks[message_id] = {
                "envelope": envelope,
                "sequence": sequence,
                "retries_left": retries,
                "retry_delay": retry_delay,
                "next_retry_at": asyncio.get_running_loop().time() + retry_delay,
            }

        return message_id

    def record_ack(
        self,
        message_id: str,
        *,
        sequence: Optional[int] = None,
    ) -> bool:
        """Record an ACK for a message.

        Returns True when the ACK cleared an in-memory pending item.
        Independently, this also advances the persisted ACK cursor when a
        sequence is provided.
        """

        cleared = False
        meta = self.pending_acks.get(message_id)
        if meta is not None:
            expected = meta.get("sequence")
            if sequence is not None and expected is not None:
                try:
                    if int(sequence) != int(expected):
                        return False
                except Exception:
                    return False
            self.pending_acks.pop(message_id, None)
            cleared = True

        if sequence is not None:
            try:
                seq = int(sequence)
            except Exception:
                return cleared
            if seq > self._acked_cursor_sequence:
                self._acked_buffer.add(seq)
                while (self._acked_cursor_sequence + 1) in self._acked_buffer:
                    self._acked_buffer.remove(self._acked_cursor_sequence + 1)
                    self._acked_cursor_sequence += 1
                self._persist_acked_cursor()
                self._prune_acked_outbox()
        return cleared

    async def retry_loop(self) -> None:
        while True:
            try:
                now = asyncio.get_running_loop().time()
                to_retry = [
                    (msg_id, meta)
                    for msg_id, meta in self.pending_acks.items()
                    if meta["next_retry_at"] <= now
                ]
                for msg_id, meta in to_retry:
                    if meta["retries_left"] <= 0:
                        self.pending_acks.pop(msg_id, None)
                        if hasattr(self.hub, "self_healing"):
                            self.hub.self_healing.handle_failure(
                                f"hive message {msg_id} ack timeout",
                                task_id=None,
                            )
                        continue
                    meta["retries_left"] -= 1
                    meta["next_retry_at"] = now + meta["retry_delay"]
                    envelope = meta["envelope"]
                    if "event_bus" in self.channels:
                        if hasattr(self.hub, "events") and self.hub.events:
                            self.hub.events.emit(
                                envelope["event_type"],
                                envelope,
                                source_component="module-hive",
                                source_plugin=self.module_id,
                            )
                    if "nats" in self.channels:
                        try:
                            await self._nats.publish(
                                self.module_id, envelope["event_type"], envelope
                            )
                        except Exception as exc:
                            logger.debug(f"Hive NATS retry publish failed: {exc}")
                    if "outbox" in self.channels:
                        self._record_outbox(envelope)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug(f"Hive messenger retry loop error: {exc}")
            await asyncio.sleep(1.0)


class ModuleHiveRuntime:
    def __init__(
        self,
        hub: Any,
        module_id: str,
        kernel: ModuleKernel,
        *,
        swarm_enabled: bool = True,
        verify_interval_sec: int = 20,
        repair_backoff_sec: int = 5,
        max_recursive_repairs: int = 3,
        heartbeat_interval_sec: int = 30,
        hive_core: Optional[Any] = None,
        default_require_ack: bool = False,
        default_retries: int = 2,
        communication_channels: Optional[List[str]] = None,
        communication_storage_root: Optional[Path] = None,
        nats_subject_prefix: Optional[str] = None,
    ) -> None:
        self.hub = hub
        self.module_id = module_id
        self.kernel = kernel
        self.swarm_enabled = swarm_enabled
        self.verify_interval_sec = max(3, int(verify_interval_sec))
        self.repair_backoff_sec = max(1, int(repair_backoff_sec))
        self.max_recursive_repairs = max(1, int(max_recursive_repairs))
        self.heartbeat_interval_sec = max(5, int(heartbeat_interval_sec))
        self.hive_core = hive_core
        self.default_require_ack = bool(default_require_ack)
        self.default_retries = max(0, int(default_retries))
        self.messenger = RedundantMessenger(
            hub,
            module_id,
            channels=communication_channels,
            outbox_root=communication_storage_root,
            nats_subject_prefix=nats_subject_prefix,
        )
        self.last_verification: Optional[VerificationResult] = None
        self.last_repair: Optional[Dict[str, Any]] = None
        self._verify_task: Optional[asyncio.Task] = None
        self._retry_task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._outbox_replay_task: Optional[asyncio.Task] = None
        self._swarm = None

    async def start(self) -> List[asyncio.Task]:
        tasks: List[asyncio.Task] = []

        if hasattr(self.hub, "events") and self.hub.events:
            self.hub.events.subscribe("hive.ack", self._handle_ack_event)

        if self.swarm_enabled:
            try:
                from core.merlin_swarm import AgentCollective, AgentProfile, SwarmRole

                if self.hive_core and getattr(self.hive_core, "merlin_swarm", None):
                    self._swarm = self.hive_core.merlin_swarm
                else:
                    self._swarm = AgentCollective()
                kernel_agent = AgentProfile(
                    agent_id=f"{self.module_id}-kernel",
                    name=f"{self.kernel.display_name} Kernel",
                    role=SwarmRole.COORDINATOR,
                    capabilities=self.kernel.capabilities(),
                    expertise_areas=[self.module_id, "kernel", "reliability"],
                )
                await self._swarm.register_agent(kernel_agent)
            except Exception as exc:
                logger.warning(f"{self.module_id} swarm init failed: {exc}")

        if os.getenv("AAS_SMART_HIVE_VERIFY", "true").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }:
            self._verify_task = asyncio.create_task(self._verification_loop())
            tasks.append(self._verify_task)

        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        tasks.append(self._heartbeat_task)

        self._retry_task = asyncio.create_task(self.messenger.retry_loop())
        tasks.append(self._retry_task)

        # If NATS is configured as a channel, replay outbox to NATS after reconnect.
        self._outbox_replay_task = asyncio.create_task(
            self.messenger.outbox_replay_loop()
        )
        tasks.append(self._outbox_replay_task)
        return tasks

    async def stop(self) -> None:
        for task in (self._verify_task, self._retry_task, self._outbox_replay_task):
            if task and not task.done():
                task.cancel()
        if self._heartbeat_task and not self._heartbeat_task.done():
            self._heartbeat_task.cancel()

    def status(self) -> Dict[str, Any]:
        health = self.kernel.health()
        capabilities = self.kernel.capabilities() or []
        return {
            "module_id": self.module_id,
            "display_name": self.kernel.display_name,
            "health": health,
            "capabilities": capabilities,
            "capability_count": len(capabilities),
            "verification": {
                "ok": self.last_verification.ok if self.last_verification else None,
                "issues": self.last_verification.issues
                if self.last_verification
                else [],
                "details": self.last_verification.details
                if self.last_verification
                else {},
            },
            "last_repair": self.last_repair,
            "pending_acks": len(self.messenger.pending_acks),
            "nats_outbox_cursor": getattr(
                self.messenger, "_nats_cursor_sequence", None
            ),
            "acked_cursor": getattr(self.messenger, "_acked_cursor_sequence", None),
        }

    def _handle_ack_event(self, envelope: Any) -> None:
        try:
            payload = envelope.payload if hasattr(envelope, "payload") else envelope
            msg_id = payload.get("message_id") or payload.get("payload", {}).get(
                "message_id"
            )
            sequence = payload.get("sequence") or payload.get("payload", {}).get(
                "sequence"
            )
            if msg_id:
                self.messenger.record_ack(msg_id, sequence=sequence)
        except Exception:
            return

    async def _verification_loop(self) -> None:
        while True:
            try:
                result = await asyncio.to_thread(self.kernel.verify)
                self.last_verification = result
                if not result.ok:
                    await self._recursive_repair(result)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug(f"{self.module_id} verification loop error: {exc}")
            await asyncio.sleep(self.verify_interval_sec)

    async def _heartbeat_loop(self) -> None:
        while True:
            try:
                await self.messenger.send(
                    "hive.heartbeat",
                    {
                        "message_id": uuid.uuid4().hex,
                        "module_id": self.module_id,
                        "health": self.kernel.health(),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    require_ack=self.default_require_ack,
                    retries=self.default_retries,
                )
                try:
                    if hasattr(self.hub, "heartbeat_swarm_node"):
                        self.hub.heartbeat_swarm_node(
                            node_id=f"module:{self.module_id}",
                            metadata={
                                "module_id": self.module_id,
                                "display_name": self.kernel.display_name,
                            },
                            capabilities=self.kernel.capabilities(),
                        )
                except Exception:
                    pass
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.debug(f"{self.module_id} heartbeat error: {exc}")
            await asyncio.sleep(self.heartbeat_interval_sec)

    async def _recursive_repair(self, result: VerificationResult) -> None:
        issues = ", ".join(result.issues) if result.issues else "unknown"
        for attempt in range(1, self.max_recursive_repairs + 1):
            try:
                repair = await asyncio.to_thread(
                    self.kernel.repair, f"verify_failed:{issues}", attempt
                )
                self.last_repair = repair
                await self.messenger.send(
                    "hive.repair",
                    {
                        "message_id": uuid.uuid4().hex,
                        "module_id": self.module_id,
                        "attempt": attempt,
                        "issues": result.issues,
                        "repair": repair,
                    },
                    require_ack=self.default_require_ack,
                    retries=self.default_retries,
                )
                if repair.get("ok"):
                    verify_again = await asyncio.to_thread(self.kernel.verify)
                    self.last_verification = verify_again
                    if verify_again.ok:
                        return
                await asyncio.sleep(self.repair_backoff_sec * attempt)
            except Exception as exc:
                logger.debug(f"{self.module_id} repair attempt {attempt} failed: {exc}")

        if hasattr(self.hub, "self_healing"):
            self.hub.self_healing.handle_failure(
                f"{self.module_id} verification failed after repairs: {issues}",
                task_id=None,
            )
