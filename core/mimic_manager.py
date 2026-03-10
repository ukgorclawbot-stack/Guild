import os
import json
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime
from loguru import logger

from core.config import AASConfig, load_config
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class MimicManager(LifecycleStateMixin):
    """
    The Mimic (Blue Mage) Manager.
    Takes external programs/features and adapts them into AAS plugins.
    """

    def __init__(self, config: Optional[AASConfig] = None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config = config or load_config()
        self.plugin_dir = Path(self.config.plugin_dir)
        self.plugin_dir.mkdir(parents=True, exist_ok=True)
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        """Get current lifecycle state."""
        return self.get_lifecycle_state()

    async def siphon_feature(
        self,
        source_description: str,
        target_name: str,
        master_adapter: bool = True,
        source_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Analyze a feature description and generate a plugin scaffold.
        Aligned with Master Adapter structure.
        If source_code is provided, uses LLM to extract functional logic.
        """
        # Broadcast start event
        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()
            if hub.ws:
                import asyncio

                asyncio.create_task(
                    hub.ws.broadcast(
                        {
                            "event_type": "MIMIC_SIPHON_STARTED",
                            "target": target_name,
                            "master_adapter": master_adapter,
                        }
                    )
                )
        except Exception:
            pass

        """
        Analyze a feature description and generate a plugin scaffold.
        Aligned with Master Adapter structure.
        If source_code is provided, uses LLM to extract functional logic.
        """
        logger.info(f"Mimic: Siphoning feature '{target_name}'...")

        plugin_id = f"mimic_{target_name.lower().replace(' ', '_')}"

        if master_adapter:
            plugin_path = Path("tools/master_adapter/plugins")
            plugin_path.mkdir(parents=True, exist_ok=True)
            converted_path = plugin_path / f"{plugin_id}_converted.py"

            logic = "# Converted logic\n    print(f'Mimic: Executing {target_name}')\n    return True"

            if source_code:
                logger.info("Mimic: Using LLM to extract logic from source code...")
                # Simulated LLM extraction
                logic = self._llm_extract_logic(source_code, target_name)

            with open(converted_path, "w") as f:
                f.write(f"""
def {plugin_id}_run(contract, log_file=None):
    {logic}

def register_plugin():
    return "{plugin_id}", {plugin_id}_run
""")

            # Update adapter_registry.json
            registry_path = Path("tools/master_adapter/adapter_registry.json")
            if registry_path.exists():
                with open(registry_path, "r") as f:
                    registry = json.load(f)

                registry["plugins"][plugin_id] = {
                    "version": "0.1.0",
                    "path": f"mimic/{target_name}",
                    "converted": True,
                    "capabilities": ["mimicry"],
                    "priority": 3,
                }

                with open(registry_path, "w") as f:
                    json.dump(registry, f, indent=2)

            logger.success(
                f"Mimic: Successfully adapted '{target_name}' into Master Adapter plugin at {converted_path}"
            )

            # Broadcast success event
            try:
                from core.managers import ManagerHub

                hub = ManagerHub.create()
                if hub.ws:
                    import asyncio

                    asyncio.create_task(
                        hub.ws.broadcast(
                            {
                                "event_type": "MIMIC_SIPHON_COMPLETED",
                                "plugin_id": plugin_id,
                                "target": target_name,
                                "path": str(converted_path),
                            }
                        )
                    )
            except Exception:
                pass

            return {
                "status": "success",
                "plugin_id": plugin_id,
                "path": str(converted_path),
            }

        else:
            # Legacy/Standard plugin structure
            manifest = {
                "pluginId": plugin_id,
                "name": target_name,
                "version": "0.1.0",
                "description": f"Mimicked feature: {source_description[:100]}...",
                "author": "AAS Mimic",
                "declaredCapabilities": ["Mimicry"],
                "entryPoint": "main.py",
            }

            plugin_path = self.plugin_dir / manifest["pluginId"]
            plugin_path.mkdir(parents=True, exist_ok=True)

            with open(plugin_path / "plugin.manifest.json", "w") as f:
                json.dump(manifest, f, indent=2)

            entry_code = f'"""\n{target_name} - Mimicked Plugin\n"""\n\ndef run():\n    print("Executing mimicked feature: {target_name}")\n\nif __name__ == "__main__":\n    run()\n'
            with open(plugin_path / "main.py", "w") as f:
                f.write(entry_code)

            logger.success(
                f"Mimic: Successfully adapted '{target_name}' into plugin at {plugin_path}"
            )
            return {
                "status": "success",
                "plugin_id": plugin_id,
                "path": str(plugin_path),
            }

    def list_mimicked_plugins(self) -> List[str]:
        """List all plugins created by the Mimic."""
        return [
            d.name
            for d in self.plugin_dir.iterdir()
            if d.is_dir() and d.name.startswith("mimic-")
        ]

    async def analyze_git_repo(self, repo_url: str) -> Dict[str, Any]:
        """
        Analyze a Git repository for useful features and propose adaptation.
        Implements Bloat Prevention by filtering for high-utility code.
        """
        logger.info(f"Mimic: Analyzing Git repository: {repo_url}...")

        # 1. Extract Repo Name
        repo_name = repo_url.split("/")[-1].replace(".git", "")

        # 2. Simulate Analysis (In a real implementation, we'd use git clone --depth 1)
        # and scan for specific patterns (e.g., API endpoints, CLI commands)

        # Bloat Prevention Logic:
        # - Check for 'utility' or 'core' directories
        # - Filter out large assets, docs, and tests
        # - Only propose if 'src' or 'lib' is found

        logger.info(f"Mimic: Performing utility analysis on {repo_name}...")

        # Propose a Mimic Quest with specific focus
        goal = f"Mimic Adaptation: Analyze the '{repo_name}' repository ({repo_url}). Identify high-utility core logic and adapt it into AAS plugins while excluding bloat (docs, assets, tests)."

        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()
            import asyncio

            try:
                loop = asyncio.get_running_loop()
                loop.create_task(
                    hub.tasks.accept_quest(goal, priority="medium", task_type="feature")
                )
            except RuntimeError:
                asyncio.run(
                    hub.tasks.accept_quest(goal, priority="medium", task_type="feature")
                )

            return {"status": "success", "repo": repo_name, "quest_proposed": True}
        except Exception as e:
            logger.error(f"Mimic: Git analysis failed: {e}")
            return {"status": "error", "message": str(e)}

    def calculate_utility_score(self, file_path: str) -> float:
        """
        Calculates a utility score for a file based on logic density.
        """
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                lines = content.splitlines()
                if not lines:
                    return 0.0

                # Count functional lines (not comments or empty)
                functional_lines = [
                    line
                    for line in lines
                    if line.strip() and not line.strip().startswith(("#", "//", "/*"))
                ]

                # Density = functional lines / total lines
                density = len(functional_lines) / len(lines)

                # Bonus for keywords
                keywords = ["def ", "class ", "async ", "await", "import ", "export "]
                keyword_count = sum(
                    1 for line in functional_lines if any(k in line for k in keywords)
                )

                score = (
                    (density * 0.7) + ((keyword_count / len(functional_lines)) * 0.3)
                    if functional_lines
                    else 0
                )
                return round(score, 2)
        except Exception:
            return 0.0

    async def discover_features(self, library_path: Optional[str] = None):
        """
        Autonomous Feature Discovery: Scan the library for other programs and propose Mimic Quests.
        """
        if library_path is None:
            # Default to Dev Library root (2 levels up from core/)
            library_path = str(Path(__file__).resolve().parents[2])

        logger.info(f"Mimic: Scanning {library_path} for feature discovery...")
        path = Path(library_path)
        if not path.exists():
            return

        # Scan for directories that look like projects
        for item in path.iterdir():
            if (
                item.is_dir()
                and not item.name.startswith(".")
                and item.name != "AaroneousAutomationSuite"
            ):
                # Propose a Mimic Quest for this project
                logger.info(f"Mimic: Discovered potential feature source: {item.name}")

                try:
                    from core.managers import ManagerHub

                    hub = ManagerHub.create()
                    goal = f"Mimic Discovery: Analyze the '{item.name}' project and adapt its core features into AAS plugins."

                    # Check if we already have a quest for this
                    with hub.db.get_session() as session:
                        from core.db_models import Quest

                        existing = (
                            session.query(Quest)
                            .filter(Quest.goal.like(f"%{item.name}%"))
                            .first()
                        )
                        if not existing:
                            import asyncio

                            try:
                                loop = asyncio.get_running_loop()
                                loop.create_task(
                                    hub.tasks.accept_quest(
                                        goal, priority="low", task_type="research"
                                    )
                                )
                            except RuntimeError:
                                asyncio.run(
                                    hub.tasks.accept_quest(
                                        goal, priority="low", task_type="research"
                                    )
                                )
                except Exception as e:
                    logger.debug(
                        f"Mimic discovery proposal failed for {item.name}: {e}"
                    )

    async def start_mimic_mission(self, context_query: str = "automation tools"):
        """
        Mimic's Mission: Harvest open source code and propose plugin builds.
        Prompts the user with a friendly "Can I build this" request.
        """
        logger.info(f"Mimic: Starting Mission with context: '{context_query}'")

        # 1. Harvest Open Source (Simulated discovery)
        potential_targets = await self._harvest_open_source(context_query)

        for target in potential_targets:
            # 2. Propose Mimicry with User Approval
            await self.propose_mimicry(
                name=target["name"],
                description=target["description"],
                source_url=target["url"],
            )

    def _llm_extract_logic(self, source_code: str, target_name: str) -> str:
        """
        Simulates an LLM call to extract functional logic from source code.
        In a real implementation, this would call an AAS Agent or LLM API.
        """
        # Placeholder for LLM-driven logic extraction
        return """# LLM Extracted Logic for {target_name}
    import os
    print(f"Mimic: Running AI-extracted logic for {target_name}")
    # Logic would be synthesized here based on source_code analysis
    return True"""

    def harvest_dependencies(self, source_code: str) -> List[str]:
        """
        Scans source code for import statements and returns a list of dependencies.
        """
        import re

        imports = re.findall(
            r"^(?:from|import)\s+([\w\d\.]+)", source_code, re.MULTILINE
        )
        # Filter out standard library (simplified)
        std_lib = [
            "os",
            "sys",
            "json",
            "pathlib",
            "typing",
            "datetime",
            "asyncio",
            "re",
        ]
        dependencies = [
            i.split(".")[0] for i in imports if i.split(".")[0] not in std_lib
        ]
        return list(set(dependencies))

    async def _harvest_open_source(self, query: str) -> List[Dict[str, str]]:
        """
        Harvesting logic: Searches for useful open source projects.
        In a real implementation, this would use GitHub API or local library search.
        """
        from core.github_search import search_repositories

        token = os.getenv("GITHUB_TOKEN") or os.getenv("GITHUB_PAT")
        response = search_repositories(query=query, token=token, per_page=6)
        items = response.get("items") or []

        if items:
            return [
                {
                    "name": item.get("name") or "Unknown",
                    "description": item.get("description") or "",
                    "url": item.get("url") or "",
                }
                for item in items
                if item.get("url")
            ]

        # Fallback for offline or rate-limited scenarios
        harvested = [
            {
                "name": "AutoScraper",
                "description": "A smart, automatic, fast and lightweight web scraper for Python.",
                "url": "https://github.com/alirezamika/autoscraper",
            },
            {
                "name": "PyAutoGUI",
                "description": "PyAutoGUI lets your Python scripts control the mouse and keyboard to automate interactions with other applications.",
                "url": "https://github.com/asweigart/pyautogui",
            },
        ]

        if not query:
            return harvested

        keywords = query.lower().split()
        results = []
        for entry in harvested:
            if any(
                kw in entry["name"].lower() or kw in entry["description"].lower()
                for kw in keywords
                if len(kw) > 3
            ):
                results.append(entry)

        return results or [harvested[0]]

    async def propose_mimicry(self, name: str, description: str, source_url: str):
        """
        Propose building a plugin from harvested source.
        Creates a task with PENDING_APPROVAL status.
        """
        logger.info(f"Mimic: Proposing mimicry for '{name}'...")

        try:
            from core.managers import ManagerHub
            from core.db_models import TaskStatus, TaskPriority

            hub = ManagerHub.create()

            title = f"Mimic's Mission: Build plugin for {name}"
            full_description = (
                f"Friendly Request: Can I build a plugin for '{name}'?\n\n"
                f"Context: {description}\n"
                f"Source: {source_url}\n\n"
                "This was harvested during a Mimic's Mission as a potential shortcut for Guild quests."
            )

            # Add task directly to DB with PENDING_APPROVAL status
            with hub.db.get_session() as session:
                from core.db_models import Task

                # Check if already proposed
                existing = session.query(Task).filter(Task.title == title).first()
                if existing:
                    logger.info(f"Mimic: Proposal for '{name}' already exists.")
                    return

                # Generate ID
                max_task = session.query(Task).order_by(Task.id.desc()).first()
                max_id = 0
                if max_task:
                    try:
                        max_id = int(max_task.id.split("-")[1])
                    except (IndexError, ValueError):
                        pass
                new_id = f"AAS-{max_id + 1:03d}"

                new_task = Task(
                    id=new_id,
                    title=title,
                    description=full_description,
                    priority=TaskPriority.MEDIUM,
                    status=TaskStatus.PENDING_APPROVAL,
                    tags=["mimic", "mission", "harvested"],
                )
                session.add(new_task)
                session.commit()

                # Sync to Markdown for visibility
                self._add_pending_task_to_markdown(new_task)

            logger.success(
                f"Mimic: Proposed mission for '{name}' (ID: {new_id}) - Awaiting user approval."
            )

        except Exception as e:
            logger.error(f"Mimic: Failed to propose mimicry for {name}: {e}")

    async def run_mission_for_quest(self, quest_id: str):
        """
        Run a Mimic's Mission specifically for a given Quest.
        Analyzes the quest goal and harvests relevant open source shortcuts.
        """
        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()

            with hub.db.get_session() as session:
                from core.db_models import Quest

                quest = session.query(Quest).filter(Quest.id == quest_id).first()
                if not quest:
                    logger.error(f"Mimic: Quest {quest_id} not found.")
                    return

                logger.info(
                    f"Mimic: Running mission for Quest {quest_id}: '{quest.goal[:50]}...'"
                )

                # Use quest goal as context for harvesting
                await self.start_mimic_mission(context_query=quest.goal)

        except Exception as e:
            logger.error(f"Mimic: Mission for quest {quest_id} failed: {e}")

    async def siphon_ui(self, source_exe: str, target_project: str) -> Dict[str, Any]:
        """
        Analyze an external executable's UI and propose mimicry for a target project.
        """
        logger.info(f"Mimic: Siphoning UI from {source_exe} for {target_project}...")

        # Simulated UI Analysis
        ui_metadata = {
            "primary_color": "#1E1E2E",
            "accent_color": "#F5E0DC",
            "font_family": "Segoe UI",
            "button_style": "flat",
            "border_radius": "4px",
        }

        description = (
            f"Friendly Request: Can I reuse the UI design from '{os.path.basename(source_exe)}' for our {target_project}?\n\n"
            f"Detected Palette: {ui_metadata['primary_color']} / {ui_metadata['accent_color']}\n"
            f"Style: {ui_metadata['button_style']} with {ui_metadata['border_radius']} rounding.\n\n"
            "This will align our installer with the harvested aesthetic."
        )

        await self.propose_mimicry(
            name=f"{target_project} UI Refresh",
            description=description,
            source_url=f"local://{source_exe}",
        )

        return {"status": "proposed", "metadata": ui_metadata}

    async def shadow_process(self, command: str, target_name: str) -> Dict[str, Any]:
        """
        Shadowing (Behavioral Mimicry): Monitor a process and generate a mock plugin.
        """
        logger.info(
            f"Mimic: Shadowing process '{command}' to create '{target_name}'..."
        )

        # 1. Execute and Trace (Simulated)
        trace_log = [
            {"input": "help", "output": "Available commands: status, start, stop"},
            {"input": "status", "output": "System is idle"},
        ]

        # 2. Generate Mock Logic
        plugin_id = f"mimic_{target_name.lower().replace(' ', '_')}_shadow"
        plugin_path = Path("tools/master_adapter/plugins")
        plugin_path.mkdir(parents=True, exist_ok=True)
        converted_path = plugin_path / f"{plugin_id}_converted.py"

        mock_logic = f"""
def {plugin_id}_run(contract, log_file=None):
    # Shadowed Mock Logic for {target_name}
    trace_data = {json.dumps(trace_log)}
    print("Mimic Shadow: Simulating {target_name} behavior")
    return True
"""
        with open(converted_path, "w") as f:
            f.write(f"""
{mock_logic}

def register_plugin():
    return "{plugin_id}", {plugin_id}_run
""")

        logger.success(f"Mimic: Successfully created shadow plugin for '{target_name}'")
        return {
            "status": "success",
            "plugin_id": plugin_id,
            "path": str(converted_path),
        }

    def _add_pending_task_to_markdown(self, task):
        """Helper to add a pending approval task to ACTIVE_TASKS.md."""
        try:
            from core.managers import ManagerHub

            hub = ManagerHub.create()

            # Use the same board path logic as TaskManager
            board_path = Path(hub.config.artifact_dir) / "ACTIVE_TASKS.md"
            logger.debug(f"Mimic: Attempting to sync to {board_path}")

            if not board_path.exists():
                # Try legacy locations
                potential_paths = [
                    Path(os.getcwd()) / "artifacts" / "guild" / "ACTIVE_TASKS.md",
                    Path(os.getcwd()) / "guild" / "ACTIVE_TASKS.md",
                ]
                for p in potential_paths:
                    if p.exists():
                        board_path = p
                        logger.debug(f"Mimic: Found board at legacy path: {board_path}")
                        break

            if not board_path.exists():
                logger.warning("Mimic: Task board not found. Skipping Markdown sync.")
                return

            with open(board_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            today = datetime.now().strftime("%Y-%m-%d")
            # Status is 'pending' in markdown for clarity
            priority_val = (
                task.priority.value
                if hasattr(task.priority, "value")
                else str(task.priority)
            )
            new_row = f" | {task.id} | {priority_val.capitalize()} | {task.title} | - | pending | - | {today} | {today} | \n"

            # Find the end of the table
            table_end = 0
            for i, line in enumerate(lines):
                if "|" in line:
                    table_end = i + 1

            if table_end > 0:
                lines.insert(table_end, new_row)
                logger.debug(f"Mimic: Inserted row at line {table_end}")
            else:
                # If no table found, append it
                lines.append("\n" + new_row)
                logger.debug("Mimic: Appended row to end of file")

            # Add details section
            lines.append(f"\n### {task.id}: {task.title}\n")
            lines.append(f"- **Description**: {task.description}\n")
            lines.append(
                "- **Status**: PENDING APPROVAL (User must change to 'queued' to start)\n"
            )

            with open(board_path, "w", encoding="utf-8") as f:
                f.writelines(lines)
            logger.success(f"Mimic: Synced pending task {task.id} to {board_path}")
        except Exception as e:
            logger.error(
                f"Mimic: Failed to sync pending task {task.id} to Markdown: {e}"
            )

    def get_status(self) -> Dict[str, Any]:
        """Return dual-layer status payload with protocol and legacy fields."""
        try:
            plugin_dir_exists = self.plugin_dir.exists()
            mimic_count = 0
            if plugin_dir_exists:
                mimic_count = len(
                    list(self.plugin_dir.glob("mimic_*_converted.py"))
                )

            if not plugin_dir_exists:
                health = HealthStatus.UNHEALTHY
            elif mimic_count > 0:
                health = HealthStatus.HEALTHY
            else:
                health = HealthStatus.DEGRADED

            builder = StatusPayloadBuilder(service_name="mimic_manager")
            builder.with_lifecycle_state(self.lifecycle_state)
            builder.with_health_status(health)
            builder.with_metric("mimic_count", mimic_count)
            builder.with_metric("plugin_dir_exists", plugin_dir_exists)

            payload = builder.build()
            # Legacy fields for backward compatibility
            payload["type"] = "MimicManager"
            payload["version"] = "0.1.0"
            payload["mimic_count"] = mimic_count
            payload["plugin_directory"] = str(self.plugin_dir)
            return payload

        except Exception as e:
            logger.error(f"MimicManager.get_status error: {e}")
            builder = StatusPayloadBuilder(service_name="mimic_manager")
            builder.with_lifecycle_state(self.lifecycle_state)
            builder.with_health_status(HealthStatus.UNHEALTHY)
            builder.with_metric("error", str(e))
            return builder.build()

    def health_check(self) -> HealthCheckResult:
        """Perform health check with detailed diagnostics."""
        checks = []

        plugin_dir_exists = self.plugin_dir.exists()
        checks.append(("plugin_directory_exists", plugin_dir_exists))

        mimic_count = 0
        if plugin_dir_exists:
            mimic_count = len(list(self.plugin_dir.glob("mimic_*_converted.py")))

        checks.append(("has_mimicked_plugins", mimic_count > 0))

        registry_path = Path("tools/master_adapter/adapter_registry.json")
        registry_accessible = registry_path.exists()
        checks.append(("registry_accessible", registry_accessible))

        if not plugin_dir_exists:
            status = HealthStatus.UNHEALTHY
            message = "Plugin directory does not exist"
            is_healthy = False
        elif mimic_count > 0:
            status = HealthStatus.HEALTHY
            message = f"{mimic_count} mimicked plugins ready"
            is_healthy = True
        else:
            status = HealthStatus.DEGRADED
            message = "No mimicked plugins created yet"
            is_healthy = False

        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=message,
            checks={name: passed for name, passed in checks},
        )
