"""
Batch Manager - Unified OpenAI Batch API operations.

Consolidates logic from BatchManager and BatchProcessor into a single,
standardized manager.
"""

import json
import uuid
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from loguru import logger
import openai
from core.protocol_manager import ManagerProtocol


class BatchManager(ManagerProtocol):
    """Unified manager for OpenAI Batch API operations."""

    def __init__(self, config, ws_manager=None):
        self.config = config
        self.client = openai.OpenAI(api_key=config.openai_api_key.get_secret_value())
        self.batch_dir = Path("artifacts/batch")
        self.batch_dir.mkdir(parents=True, exist_ok=True)
        self.ws_manager = ws_manager
        logger.info("BatchManager initialized")

    async def submit_batch_intelligently(
        self,
        tasks: List[Dict[str, Any]],
        description: str,
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Submit a batch with intelligent optimization for size, timing, and resource allocation.
        
        This method uses the Predictive Batch Optimizer to determine optimal configuration.
        """
        try:
            # Get batch optimizer from hub if available
            batch_optimizer = None
            if hasattr(self, 'hub') and self.hub and hasattr(self.hub, 'batch_optimizer'):
                batch_optimizer = self.hub.batch_optimizer
            elif hasattr(self, '_batch_optimizer'):
                batch_optimizer = self._batch_optimizer
            
            if not batch_optimizer:
                # Fallback to regular batch submission
                logger.info("🔄 Batch optimizer not available, using standard submission")
                requests = self._convert_tasks_to_requests(tasks)
                batch_id = await self.submit_batch(requests, description, metadata or {})
                return {
                    "batch_id": batch_id,
                    "optimization_used": False,
                    "message": "Standard batch submission used"
                }
            
            # Parse deadline if provided
            deadline_dt = None
            if deadline:
                from datetime import datetime
                try:
                    deadline_dt = datetime.fromisoformat(deadline)
                except ValueError:
                    logger.warning(f"Invalid deadline format: {deadline}")
            
            # Get optimization prediction
            from core.predictive_batch_optimizer import BatchStrategy
            strategy_enum = BatchStrategy(strategy.lower()) if strategy.lower() in [s.value for s in BatchStrategy] else BatchStrategy.ADAPTIVE
            
            prediction = batch_optimizer.predict_optimal_batch_configuration(
                tasks=tasks,
                strategy=strategy_enum,
                priority=priority,
                deadline=deadline_dt
            )
            
            # Split tasks into optimal batches
            batch_groups = self._split_tasks_into_optimal_batches(tasks, prediction.optimal_batch_size)
            
            submitted_batches = []
            
            for i, task_group in enumerate(batch_groups):
                # Convert tasks to requests
                requests = self._convert_tasks_to_requests(task_group)
                
                # Enhanced metadata with prediction info
                enhanced_metadata = {
                    **(metadata or {}),
                    "optimization_used": True,
                    "predicted_batch_size": prediction.optimal_batch_size,
                    "predicted_processing_time_seconds": prediction.estimated_processing_time.total_seconds(),
                    "predicted_cost": prediction.estimated_cost,
                    "strategy_used": prediction.strategy_used.value,
                    "confidence": prediction.confidence,
                    "batch_group": i + 1,
                    "total_groups": len(batch_groups)
                }
                
                # Submit batch
                batch_description = f"{description} (Group {i+1}/{len(batch_groups)})"
                batch_id = await self.submit_batch(requests, batch_description, enhanced_metadata)
                
                submitted_batches.append({
                    "batch_id": batch_id,
                    "task_count": len(task_group),
                    "group_number": i + 1
                })
            
            # Return comprehensive result
            result = {
                "submitted_batches": submitted_batches,
                "optimization_used": True,
                "prediction": {
                    "optimal_batch_size": prediction.optimal_batch_size,
                    "estimated_processing_time_seconds": prediction.estimated_processing_time.total_seconds(),
                    "estimated_cost": prediction.estimated_cost,
                    "confidence": prediction.confidence,
                    "strategy_used": prediction.strategy_used.value,
                    "reasoning": prediction.reasoning,
                    "recommended_timing": prediction.recommended_timing.isoformat()
                },
                "total_tasks": len(tasks),
                "total_batches": len(batch_groups)
            }
            
            logger.success(f"🎯 Intelligently submitted {len(batch_groups)} optimized batches for {len(tasks)} tasks")
            return result
            
        except Exception as e:
            logger.error(f"Intelligent batch submission failed: {e}")
            # Fallback to regular submission
            requests = self._convert_tasks_to_requests(tasks)
            batch_id = await self.submit_batch(requests, description, metadata or {})
            return {
                "batch_id": batch_id,
                "optimization_used": False,
                "error": str(e),
                "message": "Fell back to standard batch submission"
            }

    def _convert_tasks_to_requests(self, tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert task objects to OpenAI batch request format."""
        requests = []
        
        for task in tasks:
            task_id = task.get("id", f"task-{len(requests)}")
            title = task.get("title", "Untitled Task")
            description = task.get("description", "")
            priority = task.get("priority", "medium")
            
            prompt = f"""Task: {title}
Task ID: {task_id}
Priority: {priority}
Description: {description}

Provide a comprehensive implementation plan for this task following AAS conventions.
Include specific steps, code examples, and testing approaches where applicable.
"""
            
            request = {
                "custom_id": task_id,
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": self.config.openai_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert software architect and implementation specialist. Provide detailed, actionable implementation plans."
                        },
                        {"role": "user", "content": prompt}
                    ],
                    "max_tokens": 4000,
                    "temperature": 0.7
                }
            }
            
            requests.append(request)
        
        return requests

    def _split_tasks_into_optimal_batches(
        self, 
        tasks: List[Dict[str, Any]], 
        optimal_batch_size: int
    ) -> List[List[Dict[str, Any]]]:
        """Split tasks into optimally-sized batches."""
        batches = []
        
        for i in range(0, len(tasks), optimal_batch_size):
            batch = tasks[i:i + optimal_batch_size]
            batches.append(batch)
        
        return batches

    def learn_from_batch_completion(
        self,
        batch_id: str,
        processing_time_seconds: float,
        cost: float,
        success_rate: float,
        request_count: int
    ):
        """
        Learn from batch completion to improve future predictions.
        
        This method should be called when a batch completes to enable learning.
        """
        try:
            # Get batch optimizer
            batch_optimizer = None
            if hasattr(self, 'hub') and self.hub and hasattr(self.hub, 'batch_optimizer'):
                batch_optimizer = self.hub.batch_optimizer
            
            if not batch_optimizer:
                logger.debug("Batch optimizer not available for learning")
                return
            
            # Get batch status to find original prediction
            batch_status = self.get_batch_status(batch_id)
            metadata = batch_status.get("metadata", {})
            
            if not metadata.get("optimization_used"):
                logger.debug(f"Batch {batch_id} was not optimized, skipping learning")
                return
            
            # Create prediction object from metadata
            from core.predictive_batch_optimizer import BatchPrediction, BatchStrategy
            from datetime import timedelta, datetime
            
            prediction = BatchPrediction(
                optimal_batch_size=metadata.get("predicted_batch_size", request_count),
                estimated_processing_time=timedelta(seconds=metadata.get("predicted_processing_time_seconds", 0)),
                estimated_cost=metadata.get("predicted_cost", 0.0),
                confidence=metadata.get("confidence", 0.5),
                strategy_used=BatchStrategy(metadata.get("strategy_used", "balanced")),
                reasoning=[],
                recommended_timing=datetime.now(),
                resource_requirements={}
            )
            
            # Create actual outcome
            actual_outcome = {
                "processing_time_seconds": processing_time_seconds,
                "cost": cost,
                "success_rate": success_rate,
                "request_count": request_count
            }
            
            # Learn from outcome
            batch_optimizer.learn_from_batch_outcome(batch_id, prediction, actual_outcome)
            
            logger.success(f"📊 Learned from batch completion: {batch_id}")
            
        except Exception as e:
            logger.error(f"Failed to learn from batch completion: {e}")

    async def submit_batch(
        self,
        requests: List[Dict[str, Any]],
        description: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Submit a batch job with automatic request formatting."""
        try:
            batch_id = await asyncio.to_thread(
                self._submit_batch_sync, requests, description, metadata or {}
            )
        except Exception as e:
            logger.error(f"Failed to submit batch: {e}")
            raise

        if self.ws_manager:
            from datetime import datetime

            await self.ws_manager.broadcast(
                {
                    "event_type": "BATCH_SUBMITTED",
                    "batch_id": batch_id,
                    "description": description,
                    "task_count": len(requests),
                    "timestamp": datetime.now().isoformat(),
                }
            )

        return batch_id

    def _submit_batch_sync(
        self,
        requests: List[Dict[str, Any]],
        description: str,
        metadata: Dict[str, Any],
    ) -> str:
        """Sync portion of batch submission to keep the event loop responsive."""
        # 1. Create JSONL locally
        batch_uuid = uuid.uuid4().hex[:32]
        input_file = self.batch_dir / f"batch_{batch_uuid}_input.jsonl"
        with open(input_file, "w", encoding="utf-8") as f:
            for req in requests:
                f.write(json.dumps(req) + "\n")

        # 2. Upload to OpenAI
        with open(input_file, "rb") as f:
            file_obj = self.client.files.create(file=f, purpose="batch")

        # 3. Submit batch
        batch = self.client.batches.create(
            input_file_id=file_obj.id,
            endpoint="/v1/chat/completions",
            completion_window="24h",
            metadata=metadata,
        )

        logger.success(f"Submitted batch {batch.id}: {description}")
        return batch.id

    def get_batch_status(self, batch_id: str) -> Dict[str, Any]:
        """Get batch status and progress."""
        try:
            batch = self.client.batches.retrieve(batch_id)
            return {
                "id": batch.id,
                "status": batch.status,
                "created_at": batch.created_at,
                "request_counts": {
                    "total": batch.request_counts.total,
                    "completed": batch.request_counts.completed,
                    "failed": batch.request_counts.failed,
                },
                "metadata": batch.metadata,
            }
        except Exception as e:
            logger.error(f"Failed to get batch status for {batch_id}: {e}")
            raise

    def list_active_batches(self) -> List[Dict[str, Any]]:
        """List all active/pending batches."""
        try:
            batches = self.client.batches.list(limit=100)
            return [
                {"id": b.id, "status": b.status, "metadata": b.metadata}
                for b in batches.data
                if b.status in ["validating", "in_progress", "finalizing"]
            ]
        except Exception as e:
            logger.error(f"Failed to list batches: {e}")
            return []

    # ===== Protocol Implementation =====

    def get_status(self) -> dict:
        """Return BatchManager status."""
        active = self.list_active_batches()
        return {
            "type": "BatchManager",
            "version": "2.0",
            "active_batches": len(active),
            "batch_dir": str(self.batch_dir),
        }

    def validate(self) -> bool:
        """Validate BatchManager state."""
        return self.batch_dir.exists()

    async def batch_task(
        self, task_id: str, task_details: Dict[str, Any]
    ) -> Optional[str]:
        """
        High-level method to batch a single task.
        """
        prompt = f"""Task: {task_details['title']}
Task ID: {task_id}
Priority: {task_details.get('priority', 'medium')}

Provide a comprehensive implementation plan for this task following AAS conventions.
"""
        request = {
            "custom_id": task_id,
            "method": "POST",
            "url": "/v1/chat/completions",
            "body": {
                "model": self.config.openai_model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert software architect.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 4000,
                "temperature": 0.7,
            },
        }

        return await self.submit_batch(
            requests=[request],
            description=f"Implementation plan for {task_id}",
            metadata={"task_id": task_id},
        )

    async def batch_multiple_tasks(self, tasks: List[Dict[str, Any]]) -> Optional[str]:
        """
        High-level method to batch multiple tasks.
        """
        requests = []
        for task in tasks:
            prompt = f"Task: {task['title']}\nTask ID: {task['id']}"
            requests.append(
                {
                    "custom_id": task["id"],
                    "method": "POST",
                    "url": "/v1/chat/completions",
                    "body": {
                        "model": self.config.openai_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 2000,
                    },
                }
            )

        return await self.submit_batch(
            requests=requests,
            description=f"Multi-task batch: {len(tasks)} tasks",
            metadata={"task_count": len(tasks)},
        )
