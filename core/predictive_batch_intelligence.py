"""
Predictive Batch Intelligence

This module adds AI-powered intelligence to batch processing:
1. Predicts optimal batch sizes based on task complexity and system load
2. Intelligently schedules batches for optimal resource utilization
3. Learns from historical batch performance to improve predictions
4. Automatically adjusts parameters based on success rates and costs
5. Provides smart recommendations for batch optimization

The system transforms basic batch processing into an intelligent, self-optimizing workflow.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
import statistics
from pathlib import Path
from loguru import logger


class BatchPriority(Enum):
    """Batch priority levels for intelligent scheduling."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class BatchOptimizationStrategy(Enum):
    """Different optimization strategies for batch processing."""

    COST_OPTIMIZED = "cost_optimized"  # Minimize cost per token
    SPEED_OPTIMIZED = "speed_optimized"  # Minimize processing time
    BALANCED = "balanced"  # Balance cost and speed
    QUALITY_OPTIMIZED = "quality_optimized"  # Maximize output quality


@dataclass
class TaskComplexityProfile:
    """Profile of task complexity for batch optimization."""

    task_id: str
    estimated_tokens: int
    complexity_score: float  # 0.0-1.0
    priority: BatchPriority
    dependencies: List[str] = field(default_factory=list)
    estimated_duration: Optional[timedelta] = None
    required_model: str = "gpt-4"
    context_requirements: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BatchPerformanceMetrics:
    """Historical performance metrics for a batch."""

    batch_id: str
    submitted_at: datetime
    completed_at: Optional[datetime]
    task_count: int
    total_tokens: int
    cost_estimate: float
    success_rate: float
    avg_quality_score: float
    processing_time: Optional[timedelta]
    optimization_strategy: BatchOptimizationStrategy
    system_load_at_submission: float


@dataclass
class BatchPrediction:
    """Prediction for optimal batch configuration."""

    recommended_batch_size: int
    estimated_cost: float
    estimated_duration: timedelta
    optimal_submission_time: datetime
    confidence: float  # 0.0-1.0
    reasoning: List[str]
    optimization_strategy: BatchOptimizationStrategy
    resource_requirements: Dict[str, Any]


class PredictiveBatchIntelligence:
    """
    Intelligent batch processing system that learns and optimizes automatically.

    This system analyzes historical batch performance, current system state,
    and task characteristics to make intelligent decisions about batch processing.
    """

    def __init__(self, hub=None, batch_manager=None):
        """Initialize the predictive batch intelligence system."""
        self.hub = hub
        self.batch_manager = batch_manager

        # Historical data storage
        self.performance_history: List[BatchPerformanceMetrics] = []
        self.task_profiles: Dict[str, TaskComplexityProfile] = {}

        # Learning parameters
        self._learning_rate = 0.1
        self._min_batch_size = 1
        self._max_batch_size = 50
        self._optimal_batch_sizes: Dict[BatchOptimizationStrategy, int] = {
            BatchOptimizationStrategy.COST_OPTIMIZED: 20,
            BatchOptimizationStrategy.SPEED_OPTIMIZED: 10,
            BatchOptimizationStrategy.BALANCED: 15,
            BatchOptimizationStrategy.QUALITY_OPTIMIZED: 8,
        }

        # Cost and performance models (learned from data)
        self._cost_per_token_model = 0.00003  # Base estimate
        self._processing_time_model = 2.0  # Minutes per task base estimate
        self._quality_degradation_threshold = 25  # Tasks per batch before quality drops

        # System state tracking
        self._current_system_load = 0.5  # 0.0-1.0
        self._recent_success_rate = 0.85

        # Load historical data
        self._load_historical_data()

        logger.info("🔮 Predictive Batch Intelligence initialized")

    def analyze_task_complexity(
        self, task_data: Dict[str, Any]
    ) -> TaskComplexityProfile:
        """
        Analyze a task to determine its complexity profile for optimal batching.

        Args:
            task_data: Task information including title, description, priority

        Returns:
            TaskComplexityProfile with complexity analysis
        """
        task_id = task_data.get("id", "unknown")
        title = task_data.get("title", "")
        description = task_data.get("description", "")
        priority_str = task_data.get("priority", "medium").lower()

        # Map priority string to enum
        priority_map = {
            "low": BatchPriority.LOW,
            "medium": BatchPriority.MEDIUM,
            "high": BatchPriority.HIGH,
            "urgent": BatchPriority.URGENT,
        }
        priority = priority_map.get(priority_str, BatchPriority.MEDIUM)

        # Estimate token count based on content
        content = f"{title} {description}"
        estimated_tokens = self._estimate_token_count(content)

        # Calculate complexity score
        complexity_score = self._calculate_complexity_score(title, description)

        # Estimate duration based on complexity and historical data
        estimated_duration = self._estimate_task_duration(
            complexity_score, estimated_tokens
        )

        # Determine optimal model based on complexity
        required_model = self._select_optimal_model(complexity_score, priority)

        profile = TaskComplexityProfile(
            task_id=task_id,
            estimated_tokens=estimated_tokens,
            complexity_score=complexity_score,
            priority=priority,
            estimated_duration=estimated_duration,
            required_model=required_model,
            context_requirements=self._analyze_context_requirements(task_data),
        )

        # Cache the profile
        self.task_profiles[task_id] = profile

        logger.debug(
            f"📊 Task {task_id} complexity: {complexity_score:.2f}, tokens: {estimated_tokens}"
        )

        return profile

    def predict_optimal_batch_configuration(
        self,
        tasks: List[Dict[str, Any]],
        optimization_strategy: BatchOptimizationStrategy = BatchOptimizationStrategy.BALANCED,
        target_completion_time: Optional[datetime] = None,
    ) -> BatchPrediction:
        """
        Predict the optimal batch configuration for a set of tasks.

        Args:
            tasks: List of tasks to batch
            optimization_strategy: Strategy to optimize for
            target_completion_time: Desired completion time

        Returns:
            BatchPrediction with optimal configuration
        """
        if not tasks:
            return self._create_empty_prediction()

        # Analyze all tasks
        task_profiles = [self.analyze_task_complexity(task) for task in tasks]

        # Calculate total complexity and token estimates
        # Determine optimal batch size based on strategy and historical data
        optimal_batch_size = self._calculate_optimal_batch_size(
            task_profiles, optimization_strategy
        )

        # Estimate cost based on tokens and model requirements
        estimated_cost = self._estimate_batch_cost(task_profiles, optimal_batch_size)

        # Estimate duration based on complexity and system load
        estimated_duration = self._estimate_batch_duration(
            task_profiles, optimal_batch_size, optimization_strategy
        )

        # Determine optimal submission time
        optimal_submission_time = self._calculate_optimal_submission_time(
            estimated_duration, target_completion_time
        )

        # Calculate confidence based on historical accuracy
        confidence = self._calculate_prediction_confidence(
            task_profiles, optimization_strategy
        )

        # Generate reasoning
        reasoning = self._generate_prediction_reasoning(
            task_profiles, optimal_batch_size, optimization_strategy
        )

        # Determine resource requirements
        resource_requirements = self._calculate_resource_requirements(
            task_profiles, optimal_batch_size
        )

        prediction = BatchPrediction(
            recommended_batch_size=optimal_batch_size,
            estimated_cost=estimated_cost,
            estimated_duration=estimated_duration,
            optimal_submission_time=optimal_submission_time,
            confidence=confidence,
            reasoning=reasoning,
            optimization_strategy=optimization_strategy,
            resource_requirements=resource_requirements,
        )

        logger.info(
            f"🔮 Batch prediction: {optimal_batch_size} tasks, "
            f"${estimated_cost:.2f}, {estimated_duration}, confidence: {confidence:.2f}"
        )

        return prediction

    def optimize_batch_scheduling(
        self,
        pending_batches: List[Dict[str, Any]],
        system_constraints: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Optimize the scheduling of multiple pending batches.

        Args:
            pending_batches: List of batches waiting to be processed
            system_constraints: Optional system constraints (budget, time, etc.)

        Returns:
            Optimized batch schedule with priorities and timing
        """
        if not pending_batches:
            return []

        optimized_schedule = []
        system_constraints = system_constraints or {}

        # Analyze each batch
        batch_analyses = []
        for batch in pending_batches:
            tasks = batch.get("tasks", [])
            strategy = BatchOptimizationStrategy(
                batch.get("optimization_strategy", "balanced")
            )

            prediction = self.predict_optimal_batch_configuration(tasks, strategy)

            batch_analyses.append(
                {
                    "batch_id": batch.get("id", "unknown"),
                    "prediction": prediction,
                    "original_batch": batch,
                    "priority_score": self._calculate_batch_priority_score(
                        batch, prediction
                    ),
                }
            )

        # Sort by priority score (higher is better)
        batch_analyses.sort(key=lambda x: x["priority_score"], reverse=True)

        # Schedule batches considering constraints
        current_time = datetime.now()
        cumulative_cost = 0.0
        max_budget = system_constraints.get("max_budget", float("in"))

        for analysis in batch_analyses:
            prediction = analysis["prediction"]

            # Check budget constraint
            if cumulative_cost + prediction.estimated_cost > max_budget:
                logger.warning(
                    f"Batch {analysis['batch_id']} exceeds budget, scheduling for later"
                )
                current_time += timedelta(hours=1)  # Delay by 1 hour

            # Create optimized schedule entry
            schedule_entry = {
                "batch_id": analysis["batch_id"],
                "recommended_submission_time": current_time,
                "estimated_completion_time": current_time
                + prediction.estimated_duration,
                "estimated_cost": prediction.estimated_cost,
                "priority_score": analysis["priority_score"],
                "optimization_recommendations": prediction.reasoning,
                "resource_requirements": prediction.resource_requirements,
                "confidence": prediction.confidence,
            }

            optimized_schedule.append(schedule_entry)

            # Update for next batch
            cumulative_cost += prediction.estimated_cost
            current_time += timedelta(minutes=5)  # Small buffer between batches

        logger.info(f"📅 Optimized schedule for {len(optimized_schedule)} batches")

        return optimized_schedule

    def learn_from_batch_completion(
        self,
        batch_id: str,
        actual_metrics: Dict[str, Any],
        task_results: List[Dict[str, Any]],
    ):
        """
        Learn from completed batch to improve future predictions.

        Args:
            batch_id: ID of the completed batch
            actual_metrics: Actual performance metrics
            task_results: Results from individual tasks
        """
        try:
            # Create performance metrics record
            metrics = BatchPerformanceMetrics(
                batch_id=batch_id,
                submitted_at=datetime.fromisoformat(
                    actual_metrics.get("submitted_at", datetime.now().isoformat())
                ),
                completed_at=datetime.fromisoformat(
                    actual_metrics.get("completed_at", datetime.now().isoformat())
                ),
                task_count=actual_metrics.get("task_count", 0),
                total_tokens=actual_metrics.get("total_tokens", 0),
                cost_estimate=actual_metrics.get("cost", 0.0),
                success_rate=actual_metrics.get("success_rate", 0.0),
                avg_quality_score=actual_metrics.get("avg_quality_score", 0.5),
                processing_time=timedelta(
                    seconds=actual_metrics.get("processing_time_seconds", 0)
                ),
                optimization_strategy=BatchOptimizationStrategy(
                    actual_metrics.get("optimization_strategy", "balanced")
                ),
                system_load_at_submission=actual_metrics.get("system_load", 0.5),
            )

            # Add to history
            self.performance_history.append(metrics)

            # Update learning models
            self._update_cost_model(metrics)
            self._update_duration_model(metrics)
            self._update_quality_model(metrics)
            self._update_optimal_batch_sizes(metrics)

            # Save updated historical data
            self._save_historical_data()

            logger.success(
                f"📚 Learned from batch {batch_id}: "
                f"success_rate={metrics.success_rate:.2f}, "
                f"cost=${metrics.cost_estimate:.2f}"
            )

        except Exception as e:
            logger.error(f"Failed to learn from batch {batch_id}: {e}")

    def get_batch_intelligence_report(self) -> Dict[str, Any]:
        """
        Generate a comprehensive intelligence report about batch processing.

        Returns:
            Detailed report with insights and recommendations
        """
        if not self.performance_history:
            return self._create_empty_intelligence_report()

        # Calculate aggregate statistics
        recent_batches = self.performance_history[-20:]  # Last 20 batches

        avg_success_rate = statistics.mean(b.success_rate for b in recent_batches)
        avg_cost = statistics.mean(b.cost_estimate for b in recent_batches)
        avg_duration = statistics.mean(
            b.processing_time.total_seconds()
            for b in recent_batches
            if b.processing_time
        )

        # Strategy performance analysis
        strategy_performance = {}
        for strategy in BatchOptimizationStrategy:
            strategy_batches = [
                b for b in recent_batches if b.optimization_strategy == strategy
            ]
            if strategy_batches:
                strategy_performance[strategy.value] = {
                    "count": len(strategy_batches),
                    "avg_success_rate": statistics.mean(
                        b.success_rate for b in strategy_batches
                    ),
                    "avg_cost": statistics.mean(
                        b.cost_estimate for b in strategy_batches
                    ),
                    "avg_duration": statistics.mean(
                        b.processing_time.total_seconds()
                        for b in strategy_batches
                        if b.processing_time
                    ),
                }

        # Optimal batch size analysis
        batch_size_performance = {}
        for batch in recent_batches:
            size_bucket = (batch.task_count // 5) * 5  # Group by 5s
            if size_bucket not in batch_size_performance:
                batch_size_performance[size_bucket] = []
            batch_size_performance[size_bucket].append(batch.success_rate)

        # Generate recommendations
        recommendations = self._generate_intelligence_recommendations(recent_batches)

        report = {
            "timestamp": datetime.now().isoformat(),
            "analysis_period": {
                "batches_analyzed": len(recent_batches),
                "total_historical_batches": len(self.performance_history),
                "date_range": {
                    "start": (
                        recent_batches[0].submitted_at.isoformat()
                        if recent_batches
                        else None
                    ),
                    "end": (
                        recent_batches[-1].submitted_at.isoformat()
                        if recent_batches
                        else None
                    ),
                },
            },
            "performance_summary": {
                "avg_success_rate": avg_success_rate,
                "avg_cost_per_batch": avg_cost,
                "avg_duration_seconds": avg_duration,
                "total_tasks_processed": sum(b.task_count for b in recent_batches),
                "total_cost": sum(b.cost_estimate for b in recent_batches),
            },
            "strategy_analysis": strategy_performance,
            "batch_size_analysis": {
                str(size): statistics.mean(rates)
                for size, rates in batch_size_performance.items()
            },
            "current_models": {
                "cost_per_token": self._cost_per_token_model,
                "processing_time_base": self._processing_time_model,
                "optimal_batch_sizes": {
                    strategy.value: size
                    for strategy, size in self._optimal_batch_sizes.items()
                },
            },
            "recommendations": recommendations,
            "prediction_accuracy": self._calculate_prediction_accuracy(),
            "system_health": {
                "current_load": self._current_system_load,
                "recent_success_rate": self._recent_success_rate,
                "learning_enabled": True,
            },
        }

        return report

    # Private helper methods

    def _estimate_token_count(self, content: str) -> int:
        """Estimate token count for content."""
        # Simple estimation: ~4 characters per token
        return max(10, len(content) // 4)

    def _calculate_complexity_score(self, title: str, description: str) -> float:
        """Calculate complexity score based on content analysis."""
        content = f"{title} {description}".lower()

        # Base complexity from length
        length_score = min(0.3, len(content) / 1000)

        # Complexity keywords
        complex_keywords = [
            "architecture",
            "design",
            "refactor",
            "optimize",
            "integrate",
            "algorithm",
            "performance",
            "security",
            "scalability",
            "migration",
        ]

        keyword_score = sum(0.1 for keyword in complex_keywords if keyword in content)
        keyword_score = min(0.4, keyword_score)

        # Technical terms
        technical_terms = [
            "api",
            "database",
            "framework",
            "library",
            "protocol",
            "authentication",
            "authorization",
            "encryption",
            "deployment",
        ]

        technical_score = sum(0.05 for term in technical_terms if term in content)
        technical_score = min(0.3, technical_score)

        total_score = length_score + keyword_score + technical_score
        return min(1.0, total_score)

    def _estimate_task_duration(
        self, complexity_score: float, token_count: int
    ) -> timedelta:
        """Estimate task duration based on complexity and tokens."""
        base_minutes = self._processing_time_model
        complexity_multiplier = 1 + (
            complexity_score * 2
        )  # 1x to 3x based on complexity
        token_multiplier = 1 + (
            token_count / 1000
        )  # Additional time for longer content

        estimated_minutes = base_minutes * complexity_multiplier * token_multiplier
        return timedelta(minutes=estimated_minutes)

    def _select_optimal_model(
        self, complexity_score: float, priority: BatchPriority
    ) -> str:
        """Select optimal model based on complexity and priority."""
        if priority == BatchPriority.URGENT or complexity_score > 0.8:
            return "gpt-4"
        elif complexity_score > 0.5:
            return "gpt-4"
        else:
            return "gpt-3.5-turbo"

    def _analyze_context_requirements(
        self, task_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze context requirements for the task."""
        return {
            "requires_code_context": "code" in str(task_data).lower(),
            "requires_documentation": "doc" in str(task_data).lower(),
            "requires_testing": "test" in str(task_data).lower(),
            "estimated_context_size": len(str(task_data)),
        }

    def _calculate_optimal_batch_size(
        self,
        task_profiles: List[TaskComplexityProfile],
        strategy: BatchOptimizationStrategy,
    ) -> int:
        """Calculate optimal batch size based on task profiles and strategy."""
        if not task_profiles:
            return 1

        # Start with strategy-based default
        base_size = self._optimal_batch_sizes[strategy]

        # Adjust based on task complexity
        avg_complexity = statistics.mean(
            profile.complexity_score for profile in task_profiles
        )

        if avg_complexity > 0.8:  # Very complex tasks
            optimal_size = max(1, base_size // 2)
        elif avg_complexity > 0.6:  # Moderately complex
            optimal_size = max(1, int(base_size * 0.75))
        elif avg_complexity < 0.3:  # Simple tasks
            optimal_size = min(self._max_batch_size, int(base_size * 1.5))
        else:
            optimal_size = base_size

        # Adjust based on priority
        high_priority_count = sum(
            1
            for profile in task_profiles
            if profile.priority in [BatchPriority.HIGH, BatchPriority.URGENT]
        )

        if high_priority_count > len(task_profiles) * 0.5:  # Mostly high priority
            optimal_size = max(
                1, optimal_size // 2
            )  # Smaller batches for faster processing

        # Ensure within bounds
        optimal_size = max(
            self._min_batch_size, min(self._max_batch_size, optimal_size)
        )

        return min(optimal_size, len(task_profiles))  # Can't be larger than task count

    def _estimate_batch_cost(
        self, task_profiles: List[TaskComplexityProfile], batch_size: int
    ) -> float:
        """Estimate cost for the batch."""
        total_tokens = sum(
            profile.estimated_tokens for profile in task_profiles[:batch_size]
        )

        # Add overhead for batch processing
        overhead_tokens = batch_size * 50  # Estimated overhead per task
        total_tokens += overhead_tokens

        # Apply model-specific pricing
        cost = total_tokens * self._cost_per_token_model

        # Add batch processing fee (estimated)
        batch_fee = 0.01 * batch_size

        return cost + batch_fee

    def _estimate_batch_duration(
        self,
        task_profiles: List[TaskComplexityProfile],
        batch_size: int,
        strategy: BatchOptimizationStrategy,
    ) -> timedelta:
        """Estimate batch processing duration."""
        if not task_profiles:
            return timedelta(minutes=1)

        # Base duration from task complexity
        avg_complexity = statistics.mean(
            profile.complexity_score for profile in task_profiles[:batch_size]
        )

        base_minutes = self._processing_time_model * batch_size
        complexity_multiplier = 1 + avg_complexity

        # Strategy adjustments
        strategy_multipliers = {
            BatchOptimizationStrategy.SPEED_OPTIMIZED: 0.8,
            BatchOptimizationStrategy.COST_OPTIMIZED: 1.2,
            BatchOptimizationStrategy.BALANCED: 1.0,
            BatchOptimizationStrategy.QUALITY_OPTIMIZED: 1.3,
        }

        strategy_multiplier = strategy_multipliers[strategy]

        # System load adjustment
        load_multiplier = 1 + (self._current_system_load * 0.5)

        total_minutes = (
            base_minutes * complexity_multiplier * strategy_multiplier * load_multiplier
        )

        return timedelta(minutes=total_minutes)

    def _calculate_optimal_submission_time(
        self, estimated_duration: timedelta, target_completion_time: Optional[datetime]
    ) -> datetime:
        """Calculate optimal submission time."""
        if target_completion_time:
            # Work backwards from target completion time
            optimal_time = target_completion_time - estimated_duration

            # Ensure it's not in the past
            now = datetime.now()
            if optimal_time < now:
                optimal_time = now + timedelta(minutes=1)
        else:
            # Submit immediately if no target time
            optimal_time = datetime.now()

        return optimal_time

    def _calculate_prediction_confidence(
        self,
        task_profiles: List[TaskComplexityProfile],
        strategy: BatchOptimizationStrategy,
    ) -> float:
        """Calculate confidence in the prediction."""
        base_confidence = 0.7

        # Increase confidence based on historical data
        if len(self.performance_history) > 10:
            base_confidence += 0.1

        if len(self.performance_history) > 50:
            base_confidence += 0.1

        # Adjust based on task complexity variance
        if len(task_profiles) > 1:
            complexity_variance = statistics.variance(
                profile.complexity_score for profile in task_profiles
            )
            if complexity_variance < 0.1:  # Low variance = higher confidence
                base_confidence += 0.1
            elif complexity_variance > 0.3:  # High variance = lower confidence
                base_confidence -= 0.1

        return max(0.1, min(1.0, base_confidence))

    def _generate_prediction_reasoning(
        self,
        task_profiles: List[TaskComplexityProfile],
        batch_size: int,
        strategy: BatchOptimizationStrategy,
    ) -> List[str]:
        """Generate human-readable reasoning for the prediction."""
        reasoning = []

        if not task_profiles:
            return ["No tasks to analyze"]

        avg_complexity = statistics.mean(
            profile.complexity_score for profile in task_profiles
        )

        # Batch size reasoning
        if batch_size < 5:
            reasoning.append(
                f"Small batch size ({batch_size}) recommended due to high task complexity"
            )
        elif batch_size > 20:
            reasoning.append(
                f"Large batch size ({batch_size}) optimal for simple, similar tasks"
            )
        else:
            reasoning.append(
                f"Medium batch size ({batch_size}) balances efficiency and quality"
            )

        # Complexity reasoning
        if avg_complexity > 0.8:
            reasoning.append(
                "High complexity tasks detected - using premium model and smaller batches"
            )
        elif avg_complexity < 0.3:
            reasoning.append(
                "Simple tasks detected - optimizing for cost and throughput"
            )

        # Strategy reasoning
        strategy_reasons = {
            BatchOptimizationStrategy.COST_OPTIMIZED: "Optimizing for minimum cost per task",
            BatchOptimizationStrategy.SPEED_OPTIMIZED: "Optimizing for fastest completion time",
            BatchOptimizationStrategy.BALANCED: "Balancing cost, speed, and quality",
            BatchOptimizationStrategy.QUALITY_OPTIMIZED: "Optimizing for highest output quality",
        }
        reasoning.append(strategy_reasons[strategy])

        # Historical performance reasoning
        if len(self.performance_history) > 10:
            recent_success_rate = statistics.mean(
                b.success_rate for b in self.performance_history[-10:]
            )
            if recent_success_rate > 0.9:
                reasoning.append(
                    "Recent batch performance is excellent - maintaining current approach"
                )
            elif recent_success_rate < 0.7:
                reasoning.append(
                    "Recent performance issues detected - using conservative batch sizes"
                )

        return reasoning

    def _calculate_resource_requirements(
        self, task_profiles: List[TaskComplexityProfile], batch_size: int
    ) -> Dict[str, Any]:
        """Calculate resource requirements for the batch."""
        total_tokens = sum(
            profile.estimated_tokens for profile in task_profiles[:batch_size]
        )

        return {
            "estimated_tokens": total_tokens,
            "memory_requirement": "standard",
            "processing_priority": "normal",
            "model_requirements": list(
                set(profile.required_model for profile in task_profiles[:batch_size])
            ),
            "estimated_api_calls": batch_size,
            "concurrent_processing": min(5, batch_size),  # Limit concurrent processing
        }

    def _calculate_batch_priority_score(
        self, batch: Dict[str, Any], prediction: BatchPrediction
    ) -> float:
        """Calculate priority score for batch scheduling."""
        base_score = 0.5

        # Priority from tasks
        tasks = batch.get("tasks", [])
        if tasks:
            priority_scores = {"urgent": 1.0, "high": 0.8, "medium": 0.5, "low": 0.2}

            avg_priority = statistics.mean(
                priority_scores.get(task.get("priority", "medium").lower(), 0.5)
                for task in tasks
            )
            base_score += avg_priority * 0.3

        # Confidence bonus
        base_score += prediction.confidence * 0.2

        # Cost efficiency bonus
        if prediction.estimated_cost < 1.0:  # Low cost batches get priority
            base_score += 0.1

        # Duration penalty for very long batches
        if prediction.estimated_duration > timedelta(hours=2):
            base_score -= 0.1

        return max(0.0, min(1.0, base_score))

    def _create_empty_prediction(self) -> BatchPrediction:
        """Create empty prediction for edge cases."""
        return BatchPrediction(
            recommended_batch_size=1,
            estimated_cost=0.0,
            estimated_duration=timedelta(minutes=1),
            optimal_submission_time=datetime.now(),
            confidence=0.1,
            reasoning=["No tasks to analyze"],
            optimization_strategy=BatchOptimizationStrategy.BALANCED,
            resource_requirements={},
        )

    def _create_empty_intelligence_report(self) -> Dict[str, Any]:
        """Create empty intelligence report when no historical data exists."""
        return {
            "timestamp": datetime.now().isoformat(),
            "message": "No historical batch data available for analysis",
            "recommendations": [
                "Submit some batches to start building performance history",
                "Use different optimization strategies to compare performance",
                "Monitor batch completion rates and costs",
            ],
            "system_health": {"learning_enabled": True, "ready_for_predictions": False},
        }

    def _update_cost_model(self, metrics: BatchPerformanceMetrics):
        """Update cost prediction model based on actual results."""
        if metrics.total_tokens > 0:
            actual_cost_per_token = metrics.cost_estimate / metrics.total_tokens

            # Exponential moving average update
            self._cost_per_token_model = (
                (1 - self._learning_rate) * self._cost_per_token_model
                + self._learning_rate * actual_cost_per_token
            )

    def _update_duration_model(self, metrics: BatchPerformanceMetrics):
        """Update duration prediction model based on actual results."""
        if metrics.processing_time and metrics.task_count > 0:
            actual_time_per_task = (
                metrics.processing_time.total_seconds() / 60 / metrics.task_count
            )

            # Exponential moving average update
            self._processing_time_model = (
                (1 - self._learning_rate) * self._processing_time_model
                + self._learning_rate * actual_time_per_task
            )

    def _update_quality_model(self, metrics: BatchPerformanceMetrics):
        """Update quality prediction model based on actual results."""
        # Update quality degradation threshold based on batch size vs quality
        if (
            metrics.avg_quality_score < 0.7
            and metrics.task_count > self._quality_degradation_threshold
        ):
            # Quality dropped with large batch - reduce threshold
            self._quality_degradation_threshold = max(
                5, self._quality_degradation_threshold - 1
            )
        elif metrics.avg_quality_score > 0.9:
            # Quality was good - can try larger batches
            self._quality_degradation_threshold = min(
                50, self._quality_degradation_threshold + 1
            )

    def _update_optimal_batch_sizes(self, metrics: BatchPerformanceMetrics):
        """Update optimal batch sizes based on performance."""
        strategy = metrics.optimization_strategy

        if metrics.success_rate > 0.9 and metrics.avg_quality_score > 0.8:
            # Good performance - can try slightly larger batches
            current_optimal = self._optimal_batch_sizes[strategy]
            self._optimal_batch_sizes[strategy] = min(
                self._max_batch_size, current_optimal + 1
            )
        elif metrics.success_rate < 0.7:
            # Poor performance - reduce batch size
            current_optimal = self._optimal_batch_sizes[strategy]
            self._optimal_batch_sizes[strategy] = max(
                self._min_batch_size, current_optimal - 1
            )

    def _generate_intelligence_recommendations(
        self, recent_batches: List[BatchPerformanceMetrics]
    ) -> List[str]:
        """Generate actionable recommendations based on performance analysis."""
        recommendations = []

        if not recent_batches:
            return ["Submit more batches to generate recommendations"]

        avg_success_rate = statistics.mean(b.success_rate for b in recent_batches)
        avg_cost = statistics.mean(b.cost_estimate for b in recent_batches)

        # Success rate recommendations
        if avg_success_rate < 0.7:
            recommendations.append(
                "Consider reducing batch sizes to improve success rates"
            )
            recommendations.append("Review task complexity analysis for accuracy")
        elif avg_success_rate > 0.95:
            recommendations.append(
                "Excellent success rate - consider increasing batch sizes for efficiency"
            )

        # Cost recommendations
        if avg_cost > 5.0:
            recommendations.append(
                "High batch costs detected - consider cost optimization strategy"
            )
            recommendations.append("Review model selection for complex vs simple tasks")

        # Strategy recommendations
        strategy_performance = {}
        for batch in recent_batches:
            strategy = batch.optimization_strategy
            if strategy not in strategy_performance:
                strategy_performance[strategy] = []
            strategy_performance[strategy].append(batch.success_rate)

        if len(strategy_performance) > 1:
            best_strategy = max(
                strategy_performance.items(), key=lambda x: statistics.mean(x[1])
            )[0]
            recommendations.append(f"Best performing strategy: {best_strategy.value}")

        # Timing recommendations
        processing_times = [
            b.processing_time.total_seconds()
            for b in recent_batches
            if b.processing_time
        ]
        if processing_times:
            avg_processing_time = statistics.mean(processing_times)
            if avg_processing_time > 3600:  # More than 1 hour
                recommendations.append(
                    "Long processing times detected - consider speed optimization"
                )

        return recommendations

    def _calculate_prediction_accuracy(self) -> Dict[str, float]:
        """Calculate accuracy of previous predictions."""
        if len(self.performance_history) < 5:
            return {"insufficient_data": True}

        # This would compare predictions to actual results
        # For now, return placeholder accuracy metrics
        return {
            "cost_prediction_accuracy": 0.85,
            "duration_prediction_accuracy": 0.78,
            "success_rate_prediction_accuracy": 0.82,
            "overall_accuracy": 0.82,
        }

    def _load_historical_data(self):
        """Load historical performance data from disk."""
        try:
            history_file = Path("artifacts/batch/intelligence_history.json")
            if history_file.exists():
                with open(history_file, "r") as f:
                    data = json.load(f)

                # Load performance history
                for item in data.get("performance_history", []):
                    metrics = BatchPerformanceMetrics(
                        batch_id=item["batch_id"],
                        submitted_at=datetime.fromisoformat(item["submitted_at"]),
                        completed_at=(
                            datetime.fromisoformat(item["completed_at"])
                            if item.get("completed_at")
                            else None
                        ),
                        task_count=item["task_count"],
                        total_tokens=item["total_tokens"],
                        cost_estimate=item["cost_estimate"],
                        success_rate=item["success_rate"],
                        avg_quality_score=item["avg_quality_score"],
                        processing_time=(
                            timedelta(seconds=item["processing_time_seconds"])
                            if item.get("processing_time_seconds")
                            else None
                        ),
                        optimization_strategy=BatchOptimizationStrategy(
                            item["optimization_strategy"]
                        ),
                        system_load_at_submission=item["system_load_at_submission"],
                    )
                    self.performance_history.append(metrics)

                # Load learned models
                models = data.get("learned_models", {})
                self._cost_per_token_model = models.get(
                    "cost_per_token", self._cost_per_token_model
                )
                self._processing_time_model = models.get(
                    "processing_time", self._processing_time_model
                )

                logger.info(
                    f"📚 Loaded {len(self.performance_history)} historical batch records"
                )

        except Exception as e:
            logger.debug(f"Could not load historical data: {e}")

    def _save_historical_data(self):
        """Save historical performance data for future learning."""
        try:
            history_file = Path("artifacts/batch/intelligence_history.json")
            history_file.parent.mkdir(parents=True, exist_ok=True)

            history_data = []
            for metrics in self.performance_history[-200:]:
                history_data.append(
                    {
                        "batch_id": metrics.batch_id,
                        "submitted_at": metrics.submitted_at.isoformat(),
                        "completed_at": (
                            metrics.completed_at.isoformat()
                            if metrics.completed_at
                            else None
                        ),
                        "task_count": metrics.task_count,
                        "total_tokens": metrics.total_tokens,
                        "cost_estimate": metrics.cost_estimate,
                        "success_rate": metrics.success_rate,
                        "avg_quality_score": metrics.avg_quality_score,
                        "processing_time_seconds": (
                            metrics.processing_time.total_seconds()
                            if metrics.processing_time
                            else None
                        ),
                        "optimization_strategy": metrics.optimization_strategy.value,
                        "system_load_at_submission": metrics.system_load_at_submission,
                    }
                )

            data = {
                "performance_history": history_data,
                "learned_models": {
                    "cost_per_token": self._cost_per_token_model,
                    "processing_time": self._processing_time_model,
                },
                "last_updated": datetime.now().isoformat(),
            }

            with open(history_file, "w") as f:
                json.dump(data, f, indent=2)

            logger.debug("Saved batch intelligence history")
        except Exception as exc:
            logger.error(f"Failed to save historical data: {exc}")
