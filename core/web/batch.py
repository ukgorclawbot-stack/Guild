import asyncio
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_batch_routes(app: FastAPI, hub: ManagerHub):
    @app.post("/batch/submit-intelligent")
    async def submit_batch_intelligent(
        tasks: List[dict],
        description: str,
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: str = None,
    ):
        """Submit a batch with intelligent optimization."""
        try:
            if hasattr(hub, "batch_manager") and hasattr(
                hub.batch_manager, "submit_batch_intelligently"
            ):
                result = await hub.batch_manager.submit_batch_intelligently(
                    tasks=tasks,
                    description=description,
                    strategy=strategy,
                    priority=priority,
                    deadline=deadline,
                )
                return {"ok": True, **result}
            else:
                return {
                    "ok": False,
                    "message": "Intelligent batch processing not available",
                }
        except Exception as e:
            logger.error(f"Web: Failed to submit intelligent batch: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/batch/optimization/insights")
    async def get_batch_optimization_insights():
        """Get batch optimization insights and performance metrics."""
        try:
            if hasattr(hub, "batch_optimizer"):
                insights = hub.batch_optimizer.get_optimization_insights()
                return {"ok": True, "insights": insights}
            else:
                return {"ok": False, "message": "Batch optimizer not available"}
        except Exception as e:
            logger.error(f"Web: Failed to get optimization insights: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/batch/optimization/predict")
    async def predict_batch_configuration(
        tasks: List[dict],
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: str = None,
    ):
        """Get batch configuration prediction without submitting."""
        try:
            if hasattr(hub, "batch_optimizer"):
                from core.batch_datamodel import BatchStrategy
                from datetime import datetime

                # Parse inputs
                strategy_enum = (
                    BatchStrategy(strategy.lower())
                    if strategy.lower() in [s.value for s in BatchStrategy]
                    else BatchStrategy.ADAPTIVE
                )
                deadline_dt = None
                if deadline:
                    try:
                        deadline_dt = datetime.fromisoformat(deadline)
                    except ValueError:
                        pass

                # Get prediction
                prediction = hub.batch_optimizer.predict_optimal_batch_configuration(
                    tasks=tasks,
                    strategy=strategy_enum,
                    priority=priority,
                    deadline=deadline_dt,
                )

                return {
                    "ok": True,
                    "prediction": {
                        "optimal_batch_size": prediction.optimal_batch_size,
                        "estimated_processing_time_seconds": prediction.estimated_processing_time.total_seconds(),
                        "estimated_cost": prediction.estimated_cost,
                        "confidence": prediction.confidence,
                        "strategy_used": prediction.strategy_used.value,
                        "reasoning": prediction.reasoning,
                        "recommended_timing": prediction.recommended_timing.isoformat(),
                        "resource_requirements": prediction.resource_requirements,
                    },
                }
            else:
                return {"ok": False, "message": "Batch optimizer not available"}
        except Exception as e:
            logger.error(f"Web: Failed to predict batch configuration: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/batch/status")
    async def batch_status():
        """Get all active batches and their status."""
        if not hub.batch_manager:
            return {"error": "Batch API not configured"}

        active = []
        try:
            active = await asyncio.wait_for(
                asyncio.to_thread(hub.batch_manager.list_active_batches), timeout=3.0
            )
        except Exception as exc:
            logger.warning(f"Batch status lookup failed or timed out: {exc}")

        # Calculate mock cost savings based on completed tasks
        # In a real scenario, we'd track tokens and compare pricing
        completed_tasks = 0
        for b in active:
            if b.get("status") == "completed":
                completed_tasks += b.get("request_counts", {}).get("completed", 0)

        savings = "50%" if completed_tasks > 0 else "0%"

        return {
            "active_batches": active,
            "total": len(active),
            "configured": True,
            "auto_monitor_enabled": hub.config.batch_auto_monitor,
            "cost_savings": savings,
        }

    @app.get("/batch/summary")
    async def batch_summary():
        """Return aggregate batch monitoring stats without hitting remote APIs."""
        summary_path = Path("artifacts/batch/monitor_state.json")
        if summary_path.exists():
            try:
                payload = json.loads(summary_path.read_text(encoding="utf-8"))
                stats = payload.get("stats") or {}
                return {
                    "batches_submitted": stats.get("batches_submitted", 0),
                    "batches_completed": stats.get("batches_completed", 0),
                    "tasks_processed": stats.get("tasks_processed", 0),
                    "total_cost_saved": stats.get("total_cost_saved", 0),
                }
            except Exception as exc:
                logger.warning(f"Failed to read batch summary: {exc}")

        # Fallback: base summary on active batches (no remote calls).
        active = []
        try:
            active = await asyncio.wait_for(
                asyncio.to_thread(hub.batch_manager.list_active_batches), timeout=2.0
            )
        except Exception:
            active = []
        return {
            "batches_submitted": len(active),
            "batches_completed": 0,
            "tasks_processed": 0,
            "total_cost_saved": 0,
        }

    @app.get("/batch/auto-monitor")
    async def get_auto_monitor():
        """Get auto-monitor status."""
        return {"enabled": hub.config.batch_auto_monitor}

    @app.post("/batch/auto-monitor")
    async def set_auto_monitor(request: Request):
        """Enable or disable batch auto-monitoring."""
        body = await request.json()
        enabled = body.get("enabled", False)

        # Update config
        hub.config.batch_auto_monitor = enabled

        # Persist to database
        from core.db_repositories import ConfigRepository

        with hub.db.get_session() as session:
            ConfigRepository.set(
                session, "batch_auto_monitor", enabled, value_type="bool"
            )

        # Broadcast event
        if hub.ws:
            await hub.ws.broadcast(
                {
                    "event_type": "AUTO_MONITOR_TOGGLED",
                    "enabled": enabled,
                    "timestamp": __import__("datetime").datetime.now().isoformat(),
                }
            )

        logger.info(
            f"Batch auto-monitor {'enabled' if enabled else 'disabled'} via Web API"
        )

        return {
            "enabled": enabled,
            "message": f"Auto-monitor {'enabled' if enabled else 'disabled'}. Change is active immediately.",
        }

    @app.get("/batch/{batch_id}")
    async def get_batch(batch_id: str):
        """Get detailed status of a specific batch."""
        if not hub.batch_manager:
            return {"error": "Batch API not configured"}

        try:
            status = hub.batch_manager.get_batch_status(batch_id)
            return status
        except Exception as e:
            return {"error": str(e)}

    @app.post("/batch/submit")
    async def submit_batch(request: Request):
        """Submit eligible tasks for batch processing."""
        if not hub.batch_manager:
            return {"error": "Batch API not configured"}

        try:
            body = await request.json()
            # This would normally pull from a queue or pending tasks table
            # For now, we allow explicit task passing for testing
            tasks = body.get("tasks", [])
            result = await asyncio.to_thread(hub.batch_manager.submit_batch, tasks)
            return {"ok": True, "batch": result}
        except Exception as e:
            logger.error(f"Batch submission failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
