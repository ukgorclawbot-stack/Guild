"""Airflow Orchestration Plugin - Enterprise task orchestration via Apache Airflow."""

from loguru import logger
from typing import Optional, Dict, Any, List
import aiohttp
import base64
from pydantic import Field
from pydantic_settings import BaseSettings


class AirflowConfig(BaseSettings):
    """Airflow configuration."""

    enabled: bool = Field(default=False, alias="AIRFLOW_ENABLED")
    airflow_url: str = Field(default="http://localhost:8080", alias="AIRFLOW_URL")
    airflow_user: str = Field(default="airflow", alias="AIRFLOW_USER")
    airflow_password: str = Field(default="airflow", alias="AIRFLOW_PASSWORD")
    dags_folder: str = Field(default="./dags", alias="AIRFLOW_DAGS_FOLDER")

    class Config:
        env_file = ".env"


class AirflowService:
    """Airflow API client for DAG orchestration and monitoring."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize Airflow service."""
        if isinstance(config, dict):
            self.config = AirflowConfig(**config)
        else:
            self.config = AirflowConfig()

        self.session: Optional[aiohttp.ClientSession] = None
        self.dags: Dict[str, Dict[str, Any]] = {}
        self._dag_runs: Dict[str, List[Dict]] = {}
        logger.info(f"AirflowService initialized: {self.config.airflow_url}")

    def _get_auth(self) -> str:
        """Get Basic Auth header."""
        credentials = f"{self.config.airflow_user}:{self.config.airflow_password}"
        encoded = base64.b64encode(credentials.encode()).decode()
        return f"Basic {encoded}"

    async def connect(self):
        """Create aiohttp session with Basic auth."""
        if not self.session:
            headers = {
                "Authorization": self._get_auth(),
                "Content-Type": "application/json",
            }
            self.session = aiohttp.ClientSession(headers=headers)

            try:
                async with self.session.get(
                    f"{self.config.airflow_url}/api/v1/health",
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    if resp.status == 200:
                        logger.info(
                            f"✓ Connected to Airflow at {self.config.airflow_url}"
                        )
                    else:
                        logger.warning(f"Airflow health check returned {resp.status}")
            except Exception as e:
                logger.warning(f"Could not verify Airflow connection: {e}")

    async def disconnect(self):
        """Close session."""
        if self.session:
            await self.session.close()
            self.session = None
        logger.info("Disconnected from Airflow")

    async def create_dag(
        self,
        dag_id: str,
        tasks: List[Dict[str, Any]],
        schedule_interval: str = "@daily",
    ) -> Dict[str, Any]:
        """Create a new DAG in Airflow."""
        await self.connect()
        try:
            dag_spec = {
                "dag_id": dag_id,
                "description": "DAG created by AAS Hub",
                "owner": "airflow",
                "schedule_interval": schedule_interval,
                "is_paused": False,
                "tasks": tasks,
                "start_date": "2024-01-01",
                "catchup": False,
            }

            # Call Airflow REST API
            async with self.session.post(
                f"{self.config.airflow_url}/api/v1/dags", json=dag_spec
            ) as resp:
                if resp.status == 200:
                    self.dags[dag_id] = dag_spec
                    logger.info(f"✓ DAG created: {dag_id} ({len(tasks)} tasks)")
                    return {
                        "status": "success",
                        "dag_id": dag_id,
                        "task_count": len(tasks),
                        "schedule": schedule_interval,
                    }
                else:
                    error_text = await resp.text()
                    logger.error(f"DAG creation failed: {resp.status} - {error_text}")
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"DAG creation failed: {e}")
            return {"status": "error", "message": str(e)}

    async def trigger_dag(
        self, dag_id: str, conf: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Trigger a DAG run."""
        await self.connect()
        if dag_id not in self.dags:
            try:
                # Try to fetch from Airflow
                async with self.session.get(
                    f"{self.config.airflow_url}/api/v1/dags/{dag_id}"
                ) as resp:
                    if resp.status != 200:
                        return {
                            "status": "error",
                            "message": f"DAG not found: {dag_id}",
                        }
            except Exception:
                return {"status": "error", "message": f"DAG not found: {dag_id}"}

        try:
            payload = {
                "conf": conf or {},
                "dag_run_id": f"{dag_id}_run_{len(self._dag_runs.get(dag_id, []))}",
                "execution_date": "2024-01-01T00:00:00Z",
            }

            async with self.session.post(
                f"{self.config.airflow_url}/api/v1/dags/{dag_id}/dagRuns", json=payload
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    run_id = result.get("dag_run_id")

                    if dag_id not in self._dag_runs:
                        self._dag_runs[dag_id] = []
                    self._dag_runs[dag_id].append(
                        {"run_id": run_id, "state": "running"}
                    )

                    logger.info(f"✓ DAG triggered: {dag_id} (run: {run_id})")
                    return {
                        "status": "success",
                        "dag_id": dag_id,
                        "run_id": run_id,
                        "state": "running",
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"DAG trigger failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_dag_status(
        self, dag_id: str, run_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get status of a DAG or specific DAG run."""
        await self.connect()
        try:
            if run_id:
                # Get specific DAG run status
                async with self.session.get(
                    f"{self.config.airflow_url}/api/v1/dags/{dag_id}/dagRuns/{run_id}"
                ) as resp:
                    if resp.status == 200:
                        run_data = await resp.json()
                        return {
                            "status": "success",
                            "dag_id": dag_id,
                            "run_id": run_id,
                            "state": run_data.get("state"),
                            "start_date": run_data.get("start_date"),
                            "end_date": run_data.get("end_date"),
                        }
            else:
                # Get DAG info
                async with self.session.get(
                    f"{self.config.airflow_url}/api/v1/dags/{dag_id}"
                ) as resp:
                    if resp.status == 200:
                        dag_data = await resp.json()
                        return {
                            "status": "success",
                            "dag_id": dag_id,
                            "is_paused": dag_data.get("is_paused"),
                            "tasks_total": len(dag_data.get("tasks", [])),
                            "description": dag_data.get("description"),
                        }

            return {"status": "error", "message": "DAG or run not found"}
        except Exception as e:
            logger.error(f"Status retrieval failed: {e}")
            return {"status": "error", "message": str(e)}

    async def list_dags(self, limit: int = 100) -> Dict[str, Any]:
        """List all available DAGs."""
        await self.connect()
        try:
            async with self.session.get(
                f"{self.config.airflow_url}/api/v1/dags", params={"limit": limit}
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    dags = data.get("dags", [])
                    logger.info(f"✓ Retrieved {len(dags)} DAGs")
                    return {
                        "status": "success",
                        "total_entries": data.get("total_entries", len(dags)),
                        "dags": [
                            {
                                "dag_id": d.get("dag_id"),
                                "is_paused": d.get("is_paused"),
                                "owner": d.get("owner"),
                                "tasks": len(d.get("tasks", [])),
                            }
                            for d in dags
                        ],
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"DAG listing failed: {e}")
            return {"status": "error", "message": str(e)}

    async def convert_guild_task(self, task_spec: Dict[str, Any]) -> Dict[str, Any]:
        """Convert AAS Guild task to Airflow DAG specification."""
        try:
            dag_id = f"guild_{task_spec.get('id', 'unknown').replace('-', '_').lower()}"
            steps = task_spec.get("steps", [])

            # Convert guild steps to Airflow operators
            airflow_tasks = []
            for i, step in enumerate(steps):
                task_def = {
                    "task_id": f"step_{i}",
                    "operator": "BashOperator",
                    "bash_command": (
                        step.get("command", 'echo "step"')
                        if isinstance(step, dict)
                        else f'echo "{step}"'
                    ),
                    "depends_on_past": False,
                }
                airflow_tasks.append(task_def)

            # Create the DAG
            result = await self.create_dag(
                dag_id, airflow_tasks, schedule_interval="@once"
            )

            if result["status"] == "success":
                logger.info(f"✓ Guild task converted: {task_spec.get('id')} → {dag_id}")
            return result
        except Exception as e:
            logger.error(f"Guild task conversion failed: {e}")
            return {"status": "error", "message": str(e)}

    async def get_task_logs(
        self, dag_id: str, run_id: str, task_id: str
    ) -> Dict[str, Any]:
        """Get logs for a specific task in a DAG run."""
        await self.connect()
        try:
            async with self.session.get(
                f"{self.config.airflow_url}/api/v1/dags/{dag_id}/dagRuns/{run_id}/taskInstances/{task_id}/logs"
            ) as resp:
                if resp.status == 200:
                    logs = await resp.text()
                    return {
                        "status": "success",
                        "dag_id": dag_id,
                        "run_id": run_id,
                        "task_id": task_id,
                        "logs": logs,
                    }
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"Log retrieval failed: {e}")
            return {"status": "error", "message": str(e)}

    async def pause_dag(self, dag_id: str) -> Dict[str, Any]:
        """Pause a DAG."""
        await self.connect()
        try:
            async with self.session.patch(
                f"{self.config.airflow_url}/api/v1/dags/{dag_id}",
                json={"is_paused": True},
            ) as resp:
                if resp.status == 200:
                    logger.info(f"✓ DAG paused: {dag_id}")
                    return {"status": "success", "dag_id": dag_id, "paused": True}
                else:
                    return {"status": "error", "code": resp.status}
        except Exception as e:
            logger.error(f"DAG pause failed: {e}")
            return {"status": "error", "message": str(e)}


class AirflowPlugin:
    """Airflow orchestration plugin."""

    def __init__(self, hub):
        """Initialize plugin."""
        self.hub = hub
        self.service: Optional[AirflowService] = None
        logger.info("AirflowPlugin initialized")

    async def setup(self):
        """Setup plugin on hub startup."""
        config = getattr(self.hub.config, "plugins", {}).get(
            "airflow_orchestration", {}
        )
        if isinstance(config, dict) and not config.get("enabled", False):
            logger.info("Airflow plugin disabled in config")
            return

        self.service = AirflowService(config if isinstance(config, dict) else None)
        await self.service.connect()

        # Register all commands
        self.hub.register_command("airflow_create_dag", self.service.create_dag)
        self.hub.register_command("airflow_trigger_dag", self.service.trigger_dag)
        self.hub.register_command("airflow_get_status", self.service.get_dag_status)
        self.hub.register_command("airflow_list_dags", self.service.list_dags)
        self.hub.register_command(
            "airflow_convert_task", self.service.convert_guild_task
        )
        self.hub.register_command("airflow_get_logs", self.service.get_task_logs)
        self.hub.register_command("airflow_pause_dag", self.service.pause_dag)

        logger.info("✓ Airflow orchestration plugin ready with 7 commands")

    async def teardown(self):
        """Cleanup on Hub shutdown."""
        if self.service:
            await self.service.disconnect()


def register(hub) -> AirflowPlugin:
    """Plugin entry point."""
    return AirflowPlugin(hub)
