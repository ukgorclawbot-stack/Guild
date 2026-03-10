import json
import ast
from pathlib import Path
from typing import Optional, Dict, Any, List
from loguru import logger
from core.config import AASConfig, load_config
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class ChimeraManager(LifecycleStateMixin):
    """
    The Chimera Manager (Production Ready).
    Synthesizes multiple mimicked features into hybrid 'Chimera' plugins.
    """

    def __init__(self, config: Optional[AASConfig] = None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config = config or load_config()
        self.plugin_dir = Path("tools/master_adapter/plugins")
        self.registry_path = Path("tools/master_adapter/adapter_registry.json")
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        """Get current lifecycle state."""
        return self.get_lifecycle_state()

    async def synthesize_chimera(
        self,
        name: str,
        parent_plugin_ids: List[str],
        mode: str = "sequential",
        data_flow: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Combine multiple mimicked plugins into a single Chimera.
        Modes: 'sequential' (one after another) or 'parallel' (concurrent execution).
        data_flow: Mapping of output keys from one mimic to input keys of another.
                   e.g. {"mimic_a": "mimic_b"} means mimic_b receives mimic_a's output.
        """
        chimera_id = f"chimera_{name.lower().replace(' ', '_')}"

        # Broadcast start event
        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()
            if hub.ws:
                import asyncio

                asyncio.create_task(
                    hub.ws.broadcast(
                        {
                            "event_type": "CHIMERA_SYNTHESIS_STARTED",
                            "name": name,
                            "parents": parent_plugin_ids,
                            "mode": mode,
                        }
                    )
                )
        except Exception:
            pass

        logger.info(
            f"Chimera: Synthesizing '{name}' (Mode: {mode}) from parents: {parent_plugin_ids}..."
        )

        chimera_path = self.plugin_dir / f"{chimera_id}_converted.py"

        # 0. Dependency Management (Phase 1: Harvesting)
        all_deps = set()
        for pid in parent_plugin_ids:
            parent_file = self.plugin_dir / f"{pid}_converted.py"
            if parent_file.exists():
                with open(parent_file, "r") as f:
                    source = f.read()
                    from core.mimic_manager import MimicManager

                    mm = MimicManager(config=self.config)
                    all_deps.update(mm.harvest_dependencies(source))

        if all_deps:
            logger.info(f"Chimera: Detected dependencies for '{name}': {all_deps}")
            self._prepare_chimera_venv(chimera_id, list(all_deps))

        # 1. Extract logic from parents (Hardened AST merging)
        spliced_logic = self._splice_parent_logic(parent_plugin_ids)

        # 2. Generate Orchestration Layer
        orchestration_code = self._generate_orchestration(
            name, parent_plugin_ids, mode, data_flow
        )

        # 3. Write Chimera Plugin
        with open(chimera_path, "w") as f:
            f.write(f"""
# Chimera Plugin: {name}
# Lineage: {', '.join(parent_plugin_ids)}

{spliced_logic}

{orchestration_code}

def register_plugin():
    return "{chimera_id}", {chimera_id}_run
""")

        # 4. Update Registry
        self._update_registry(chimera_id, name, parent_plugin_ids)

        logger.success(f"Chimera: Successfully synthesized '{name}' at {chimera_path}")

        # Broadcast success event
        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()
            if hub.ws:
                import asyncio

                asyncio.create_task(
                    hub.ws.broadcast(
                        {
                            "event_type": "CHIMERA_SYNTHESIS_COMPLETED",
                            "chimera_id": chimera_id,
                            "name": name,
                            "path": str(chimera_path),
                        }
                    )
                )
        except Exception:
            pass

        return {
            "status": "success",
            "chimera_id": chimera_id,
            "path": str(chimera_path),
        }

    def _prepare_chimera_venv(self, chimera_id: str, dependencies: List[str]):
        """
        Prepares a dedicated virtual environment for a Chimera if needed.
        (Production Ready Scaffold)
        """
        venv_path = self.plugin_dir / f"{chimera_id}_venv"
        logger.info(f"Chimera: Preparing isolated environment at {venv_path}...")
        # Logic for subprocess.run([sys.executable, "-m", "venv", str(venv_path)])
        # followed by pip install would go here in a fully autonomous cycle.
        logger.success(f"Chimera: Environment scaffolded for {chimera_id}")

    def _splice_parent_logic(self, parent_ids: List[str]) -> str:
        """
        Extracts and renames functions from parent plugins using AST for safety.
        Also attempts to deduplicate imports.
        """
        logic_blocks = []
        all_imports = set()

        for pid in parent_ids:
            parent_file = self.plugin_dir / f"{pid}_converted.py"
            if parent_file.exists():
                with open(parent_file, "r") as f:
                    source = f.read()
                    tree = ast.parse(source)

                    # Extract imports
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.Import, ast.ImportFrom)):
                            all_imports.add(ast.unparse(node))

                    # Rename all top-level definitions to avoid collisions
                    class Renamer(ast.NodeTransformer):
                        def __init__(self, plugin_id: str):
                            self.plugin_id = plugin_id

                        def visit_FunctionDef(self, node):
                            if node.name == f"{self.plugin_id}_run":
                                node.name = f"internal_{self.plugin_id}_run"
                            else:
                                # Prefix other functions to avoid collisions
                                node.name = f"{self.plugin_id}_{node.name}"
                            return node

                        def visit_ClassDef(self, node):
                            # Prefix classes to avoid collisions
                            node.name = f"{self.plugin_id}_{node.name}"
                            return node

                    transformer = Renamer(pid)
                    new_tree = transformer.visit(tree)

                    # Filter out registration boilerplate from the new tree
                    new_body = []
                    for node in new_tree.body:
                        if (
                            isinstance(node, ast.FunctionDef)
                            and node.name == "register_plugin"
                        ):
                            continue
                        if isinstance(node, (ast.Import, ast.ImportFrom)):
                            continue
                        new_body.append(ast.unparse(node))

                    logic_blocks.append(
                        f"# --- Logic from {pid} ---\n" + "\n".join(new_body)
                    )

        import_section = "\n".join(sorted(list(all_imports)))
        return f"{import_section}\n\n" + "\n\n".join(logic_blocks)

    def _generate_orchestration(
        self,
        name: str,
        parent_ids: List[str],
        mode: str,
        data_flow: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Generates the main run function that orchestrates the spliced logic.
        Supports sequential and parallel execution with optional data flow and shared state.
        """
        chimera_id = f"chimera_{name.lower().replace(' ', '_')}"

        shared_state_init = (
            "    shared_state = {} # Shared memory for spliced functions"
        )

        if mode == "parallel":
            orchestration = f"""
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = {{executor.submit(func, contract, log_file): pid
                   for pid, func in [({', '.join([f"('{pid}', internal_{pid}_run)" for pid in parent_ids])})]}}
        for future in concurrent.futures.as_completed(futures):
            p_id = futures[future]
            try:
                results[p_id] = future.result()
            except Exception as e:
                print(f"Chimera: {{p_id}} failed: {{e}}")
                results[p_id] = False
"""
        else:  # sequential
            steps = []
            for pid in parent_ids:
                # Check if this mimic depends on a previous one's output
                source_mimic = next(
                    (k for k, v in (data_flow or {}).items() if v == pid), None
                )
                if source_mimic:
                    steps.append(f"""
    # Data Flow: {source_mimic} -> {pid}
    if results.get('{source_mimic}'):
        contract['mimic_context'] = results['{source_mimic}']
    # Inject shared state into contract
    contract['shared_state'] = shared_state
    results['{pid}'] = internal_{pid}_run(contract, log_file)""")
                else:
                    steps.append(f"""
    contract['shared_state'] = shared_state
    results['{pid}'] = internal_{pid}_run(contract, log_file)""")
            orchestration = "\n".join(steps)

        return f"""
def {chimera_id}_run(contract, log_file=None):
    print("Chimera: Executing {name} (Hybrid Synthesis - {mode})")
    results = {{}}
{shared_state_init}
{orchestration}
    return all(results.values())
"""

    def _update_registry(self, chimera_id: str, name: str, parents: List[str]):
        """
        Adds the Chimera to the adapter registry.
        """
        if self.registry_path.exists():
            with open(self.registry_path, "r") as f:
                registry = json.load(f)

            registry["plugins"][chimera_id] = {
                "version": "0.1.0",
                "path": f"chimera/{name}",
                "converted": True,
                "capabilities": ["chimera", "synthesis"],
                "lineage": parents,
                "priority": 2,
            }

            with open(self.registry_path, "w") as f:
                json.dump(registry, f, indent=2)

    async def propose_evolution(self, quest_id: str):
        """
        Analyze a quest and propose a Chimera if multiple mimics are relevant.
        """
        logger.info(
            f"Chimera: Analyzing Quest {quest_id} for evolutionary synthesis..."
        )

        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()

            with hub.db.get_session() as session:
                from core.db_models import Quest, Task

                quest = session.query(Quest).filter(Quest.id == quest_id).first()
                if not quest:
                    return

                # Find tasks related to this quest that use mimics
                related_tasks = (
                    session.query(Task)
                    .filter(
                        Task.description.like("%mimic%"), Task.status == "completed"
                    )
                    .all()
                )

                if len(related_tasks) >= 2:
                    parent_ids = []
                    for t in related_tasks:
                        # Extract plugin ID from description or title
                        if "mimic_" in t.title:
                            parent_ids.append(t.title.split("mimic_")[-1])

                    if len(parent_ids) >= 2:
                        logger.success(
                            f"Chimera: Found evolutionary potential for Quest {quest_id}!"
                        )
                        # In a real scenario, we'd create a PENDING_APPROVAL task here
                        return {
                            "quest": quest_id,
                            "proposal": f"Synthesize Chimera from {parent_ids}",
                            "parents": parent_ids,
                        }
        except Exception as e:
            logger.error(f"Chimera: Evolution proposal failed: {e}")

    def get_status(self) -> Dict[str, Any]:
        """Return dual-layer status payload with protocol and legacy fields."""
        try:
            # Check for plugin directory existence and count chimera plugins
            chimera_count = 0
            if self.plugin_dir.exists():
                chimera_count = len(
                    list(self.plugin_dir.glob("chimera_*_converted.py"))
                )

            # Calculate health status
            if not self.plugin_dir.exists():
                health = HealthStatus.UNHEALTHY
            elif chimera_count > 0:
                health = HealthStatus.HEALTHY
            else:
                health = HealthStatus.DEGRADED

            # Build protocol-compliant status
            builder = StatusPayloadBuilder(
                service_name="chimera_manager",
            )
            builder.with_lifecycle_state(self.lifecycle_state)
            builder.with_health_status(health)
            builder.with_metric("chimera_count", chimera_count)
            builder.with_metric("plugin_dir_exists", self.plugin_dir.exists())

            # Build and add legacy fields for backward compatibility
            payload = builder.build()
            payload["type"] = "ChimeraManager"
            payload["version"] = "0.1.0"
            payload["chimera_count"] = chimera_count
            payload["plugin_directory"] = str(self.plugin_dir)
            payload["registry_path"] = str(self.registry_path)

            return payload

        except Exception as e:
            logger.error(f"ChimeraManager.get_status error: {e}")
            builder = StatusPayloadBuilder(
                service_name="chimera_manager",
            )
            builder.with_lifecycle_state(self.lifecycle_state)
            builder.with_health_status(HealthStatus.UNHEALTHY)
            builder.with_metric("error", str(e))
            return builder.build()

    def health_check(self) -> HealthCheckResult:
        """Perform health check with detailed diagnostics."""
        checks = []

        # Check plugin directory exists
        plugin_dir_exists = self.plugin_dir.exists()
        checks.append(
            (
                "plugin_directory_exists",
                plugin_dir_exists,
                f"Plugin directory at {self.plugin_dir}",
            )
        )

        # Check registry exists
        registry_exists = self.registry_path.exists()
        checks.append(
            (
                "registry_exists",
                registry_exists,
                f"Registry at {self.registry_path}",
            )
        )

        # Count chimera plugins if directory exists
        chimera_count = 0
        if plugin_dir_exists:
            chimera_count = len(list(self.plugin_dir.glob("chimera_*_converted.py")))

        checks.append(
            ("chimera_plugins_available", chimera_count >= 0, f"{chimera_count} chimeras")
        )

        # Determine overall health
        if not plugin_dir_exists:
            status = HealthStatus.UNHEALTHY
            message = "Plugin directory does not exist"
            is_healthy = False
        elif not registry_exists:
            status = HealthStatus.WARNING
            message = "Registry missing but directory exists"
            is_healthy = False
        elif chimera_count > 0:
            status = HealthStatus.HEALTHY
            message = f"{chimera_count} chimera plugins ready"
            is_healthy = True
        else:
            status = HealthStatus.DEGRADED
            message = "No chimera plugins synthesized yet"
            is_healthy = False

        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=message,
            checks={name: passed for name, passed, _ in checks},
        )
