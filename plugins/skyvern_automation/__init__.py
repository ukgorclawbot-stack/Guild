"""Skyvern Automation Plugin - LLM-powered web/game automation."""

from loguru import logger
from typing import Optional, Dict, Any, List
import base64
import aiohttp
from pydantic import Field
from pydantic_settings import BaseSettings


class SkyvernConfig(BaseSettings):
    """Skyvern configuration."""

    enabled: bool = Field(default=False, alias="SKYVERN_ENABLED")
    skyvern_url: str = Field(default="http://localhost:8000", alias="SKYVERN_URL")
    api_key: str = Field(default="", alias="SKYVERN_API_KEY")
    model: str = Field(default="gpt-4v", alias="SKYVERN_MODEL")
    timeout: int = Field(default=60, alias="SKYVERN_TIMEOUT")

    class Config:
        env_file = ".env"


class SkyvernService:
    """Skyvern API client for intelligent visual automation."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Skyvern service."""
        if isinstance(config, dict):
            self.config = SkyvernConfig(**config)
        else:
            self.config = SkyvernConfig()

        self.session: Optional[aiohttp.ClientSession] = None
        self.workflows: Dict[str, Dict[str, Any]] = {}
        self._task_cache: Dict[str, Dict[str, Any]] = {}
        logger.info(f"SkyvernService initialized: {self.config.skyvern_url}")

    async def connect(self):
        """Create aiohttp session."""
        if not self.session:
            headers = {}
            if self.config.api_key:
                headers["Authorization"] = f"Bearer {self.config.api_key}"
            self.session = aiohttp.ClientSession(headers=headers)

            try:
                async with self.session.get(
                    f"{self.config.skyvern_url}/api/health",
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    if resp.status == 200:
                        logger.info(
                            f"✓ Connected to Skyvern at {self.config.skyvern_url}"
                        )
                    else:
                        logger.warning(f"Skyvern health check returned {resp.status}")
            except Exception as e:
                logger.warning(f"Could not verify Skyvern connection: {e}")

    async def disconnect(self):
        """Close session."""
        if self.session:
            await self.session.close()
            self.session = None
        logger.info("Disconnected from Skyvern")

    async def analyze_screenshot(self, image_path: str) -> Dict[str, Any]:
        """Analyze screenshot with LLM and return action plan."""
        await self.connect()
        try:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode()

            payload = {
                "image": image_data,
                "model": self.config.model,
                "instructions": "Analyze this screenshot and identify interactive UI elements",
            }

            # Call Skyvern API
            async with self.session.post(
                f"{self.config.skyvern_url}/api/v1/analyze",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout),
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    logger.info(f"✓ Screenshot analyzed: {image_path}")
                    return {
                        "status": "success",
                        "analysis": result.get("analysis", {}),
                        "ui_elements": result.get("elements", []),
                        "recommended_actions": result.get("actions", []),
                        "confidence": result.get("confidence", 0.0),
                        "model": self.config.model,
                    }
                else:
                    error_text = await resp.text()
                    logger.error(
                        f"Screenshot analysis failed: {resp.status} - {error_text}"
                    )
                    return {"status": "error", "code": resp.status}
        except FileNotFoundError:
            logger.error(f"Image file not found: {image_path}")
            return {"status": "error", "message": f"File not found: {image_path}"}
        except Exception as e:
            logger.error(f"Screenshot analysis failed: {e}")
            return {"status": "error", "message": str(e)}

    async def execute_action(
        self,
        action_type: str,
        target: Optional[str] = None,
        parameters: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Execute a single action (click, type, scroll, etc)."""
        await self.connect()
        try:
            payload = {
                "action_type": action_type,
                "target": target or "",
                "parameters": parameters or {},
            }

            async with self.session.post(
                f"{self.config.skyvern_url}/api/v1/execute",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout),
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    logger.info(f"✓ Action executed: {action_type} on {target}")
                    return {
                        "status": "success",
                        "action_type": action_type,
                        "result": result.get("result", {}),
                    }
                else:
                    logger.error(f"Action execution failed: {resp.status}")
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Action execution failed: {e}")
            return {"status": "error", "message": str(e)}

    async def record_workflow(
        self, workflow_name: str, steps: List[Dict]
    ) -> Dict[str, Any]:
        """Record a new workflow from action steps."""
        try:
            import datetime

            self.workflows[workflow_name] = {
                "name": workflow_name,
                "steps": steps,
                "created_at": datetime.datetime.now().isoformat(),
                "status": "recorded",
                "step_count": len(steps),
            }
            logger.info(f"✓ Workflow recorded: {workflow_name} ({len(steps)} steps)")
            return {"status": "success", "workflow": workflow_name, "steps": len(steps)}
        except Exception as e:
            logger.error(f"Workflow recording failed: {e}")
            return {"status": "error", "message": str(e)}

    async def replay_workflow(self, workflow_name: str) -> Dict[str, Any]:
        """Replay a recorded workflow."""
        if workflow_name not in self.workflows:
            logger.error(f"Workflow not found: {workflow_name}")
            return {
                "status": "error",
                "message": f"Workflow not found: {workflow_name}",
            }

        try:
            workflow = self.workflows[workflow_name]
            steps = workflow.get("steps", [])
            executed_count = 0

            for step in steps:
                result = await self.execute_action(
                    action_type=step.get("action_type"),
                    target=step.get("target"),
                    parameters=step.get("parameters"),
                )
                if result["status"] == "success":
                    executed_count += 1
                else:
                    logger.warning(f"Step failed in workflow: {step}")
                    break

            logger.info(
                f"✓ Workflow replayed: {workflow_name} ({executed_count}/{len(steps)} steps)"
            )
            return {
                "status": "success",
                "workflow": workflow_name,
                "steps_executed": executed_count,
                "total_steps": len(steps),
                "complete": executed_count == len(steps),
            }
        except Exception as e:
            logger.error(f"Workflow replay failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_action_plan(
        self, screenshot: str, instructions: str
    ) -> Dict[str, Any]:
        """Generate action plan from screenshot and natural language instructions."""
        try:
            analysis = await self.analyze_screenshot(screenshot)
            if analysis["status"] != "success":
                return analysis

            await self.connect()
            payload = {
                "instructions": instructions,
                "analysis": analysis["analysis"],
                "model": self.config.model,
            }

            async with self.session.post(
                f"{self.config.skyvern_url}/api/v1/plan",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=self.config.timeout),
            ) as resp:
                if resp.status == 200:
                    plan_result = await resp.json()
                    logger.info("✓ Action plan generated")
                    return {
                        "status": "success",
                        "instructions": instructions,
                        "actions": plan_result.get("actions", []),
                        "estimated_steps": len(plan_result.get("actions", [])),
                        "confidence": plan_result.get("confidence", 0.0),
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Action plan generation failed: {e}")
            return {"status": "error", "message": str(e)}

    async def list_workflows(self) -> Dict[str, Any]:
        """List all recorded workflows."""
        workflows_list = [
            {
                "name": name,
                "steps": workflow.get("step_count", len(workflow.get("steps", []))),
                "created_at": workflow.get("created_at"),
            }
            for name, workflow in self.workflows.items()
        ]
        return {
            "status": "success",
            "workflows": workflows_list,
            "total": len(workflows_list),
        }

    async def delete_workflow(self, workflow_name: str) -> Dict[str, Any]:
        """Delete a recorded workflow."""
        if workflow_name in self.workflows:
            del self.workflows[workflow_name]
            logger.info(f"✓ Workflow deleted: {workflow_name}")
            return {"status": "success", "workflow": workflow_name}
        else:
            return {
                "status": "error",
                "message": f"Workflow not found: {workflow_name}",
            }


class SkyvernPlugin:
    """Skyvern automation plugin."""

    def __init__(self, hub):
        """Initialize plugin."""
        self.hub = hub
        self.service: Optional[SkyvernService] = None
        logger.info("SkyvernPlugin initialized")

    async def setup(self):
        """Setup plugin on hub startup."""
        config = getattr(self.hub.config, "plugins", {}).get("skyvern_automation", {})
        if isinstance(config, dict) and not config.get("enabled", False):
            logger.info("Skyvern plugin disabled in config")
            return

        self.service = SkyvernService(config if isinstance(config, dict) else None)
        await self.service.connect()

        # Register all commands
        self.hub.register_command("skyvern_analyze", self.service.analyze_screenshot)
        self.hub.register_command("skyvern_execute", self.service.execute_action)
        self.hub.register_command("skyvern_record", self.service.record_workflow)
        self.hub.register_command("skyvern_replay", self.service.replay_workflow)
        self.hub.register_command("skyvern_plan", self.service.get_action_plan)
        self.hub.register_command("skyvern_list_workflows", self.service.list_workflows)
        self.hub.register_command(
            "skyvern_delete_workflow", self.service.delete_workflow
        )

        logger.info("✓ Skyvern automation plugin ready with 7 commands")

    async def teardown(self):
        """Cleanup on Hub shutdown."""
        if self.service:
            await self.service.disconnect()


def register(hub) -> SkyvernPlugin:
    """Plugin entry point."""
    return SkyvernPlugin(hub)
