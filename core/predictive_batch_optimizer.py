"""
Predictive Batch Processing Optimizer

This module adds intelligence to batch processing by:
1. Predicting optimal batch sizes based on task complexity and historical data
2. Intelligent timing - submitting batches when system load is optimal
3. Resource optimization - balancing cost vs speed automatically
4. Learning from outcomes - improving predictions over time
5. Dynamic adaptation - adjusting strategies based on real-time conditions

The optimizer transforms basic batch processing into an intelligent, self-improving system.
"""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
import statistics
import math
from pathlib import Path
from loguru import logger
import asyncio


class BatchStrategy(Enum):
    """Different batch processing strategies."""
    COST_OPTIMIZED = "cost_optimized"      # Larger batches, longer wait times
    SPEED_OPTIMIZED = "speed_optimized"    # Smaller batches, faster processing
    BALANCED = "balanced"                  # Balance between cost and speed
    ADAPTIVE = "adaptive"                  # Dynamically adjust based on conditions


class TaskComplexity(Enum):
    """Task complexity levels for batch optimization."""
    SIMPLE = "simple"        # Basic tasks, fast processing
    MODERATE = "moderate"    # Standard tasks, normal processing
    COMPLEX = "complex"      # Complex tasks, slower processing
    CRITICAL = "critical"    # High-priority tasks, immediate processing


@dataclass
class BatchPrediction:
    """Prediction for optimal batch configuration."""
    optimal_batch_size: int
    estimated_processing_time: timedelta
    estimated_cost: float
    confidence: float  # 0.0-1.0
    strategy_used: BatchStrategy
    reasoning: List[str]
    recommended_timing: datetime
    resource_requirements: Dict[str, Any]


@dataclass
class BatchOutcome:
    """Actual outcome of a batch for learning purposes."""
    batch_id: str
    predicted_size: int
    actual_size: int
    predicted_time: timedelta
    actual_time: timedelta
    predicted_cost: float
    actual_cost: float
    success_rate: float
    strategy_used: BatchStrategy
    task_complexities: List[TaskComplexity]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class SystemLoad:
    """Current system load metrics."""
    cpu_usage: float
    memory_usage: float
    active_batches: int
    queue_length: int
    api_rate_limit_remaining: int
    estimated_wait_time: timedelta
    timestamp: datetime = field(default_factory=datetime.now)


class PredictiveBatchOptimizer:
    """
    Intelligent batch processing optimizer that learns and adapts.
    
    This system makes your batch processing magically smart by predicting
    optimal configurations and learning from outcomes.
    """

    def __init__(self, hub=None, config=None):
        """Initialize the predictive batch optimizer."""
        self.hub = hub
        self.config = config
        
        # Learning data storage
        self.batch_history: List[BatchOutcome] = []
        self.performance_metrics: Dict[str, List[float]] = {
            "batch_size_accuracy": [],
            "time_prediction_accuracy": [],
            "cost_prediction_accuracy": [],
            "success_rate": []
        }
        
        # Optimization parameters (learned over time)
        self.optimal_batch_sizes = {
            TaskComplexity.SIMPLE: 50,
            TaskComplexity.MODERATE: 25,
            TaskComplexity.COMPLEX: 10,
            TaskComplexity.CRITICAL: 5
        }
        
        # Cost and timing models
        self.cost_per_token_estimates = {
            "gpt-4": 0.00003,
            "gpt-4-turbo": 0.00001,
            "gpt-3.5-turbo": 0.000002
        }
        
        # Learning parameters
        self.learning_rate = 0.1
        self.confidence_threshold = 0.7
        self.min_history_for_learning = 5
        
        # Load historical data
        self._load_historical_data()
        
        logger.info("🔮 Predictive Batch Optimizer initialized")

    def predict_optimal_batch_configuration(
        self,
        tasks: List[Dict[str, Any]],
        strategy: BatchStrategy = BatchStrategy.ADAPTIVE,
        priority: str = "medium",
        deadline: Optional[datetime] = None
    ) -> BatchPrediction:
        """
        Predict the optimal batch configuration for a set of tasks.
        
        Args:
            tasks: List of tasks to batch
            strategy: Preferred batching strategy
            priority: Task priority level
            deadline: Optional deadline for completion
            
        Returns:
            BatchPrediction with optimal configuration
        """
        logger.info(f"🔮 Predicting optimal batch configuration for {len(tasks)} tasks")
        
        # Analyze task complexity
        task_complexities = [self._analyze_task_complexity(task) for task in tasks]
        avg_complexity = self._calculate_average_complexity(task_complexities)
        
        # Get current system load
        system_load = self._get_current_system_load()
        
        # Determine optimal strategy if adaptive
        if strategy == BatchStrategy.ADAPTIVE:
            strategy = self._determine_adaptive_strategy(
                task_complexities, system_load, priority, deadline
            )
        
        # Predict optimal batch size
        optimal_size = self._predict_optimal_batch_size(
            task_count=len(tasks),
            avg_complexity=avg_complexity,
            strategy=strategy,
            system_load=system_load
        )
        
        # Estimate processing time
        estimated_time = self._estimate_processing_time(
            batch_size=optimal_size,
            avg_complexity=avg_complexity,
            system_load=system_load
        )
        
        # Estimate cost
        estimated_cost = self._estimate_batch_cost(
            tasks=tasks,
            batch_size=optimal_size,
            model=self.config.openai_model if self.config else "gpt-4"
        )
        
        # Calculate confidence based on historical accuracy
        confidence = self._calculate_prediction_confidence(
            batch_size=optimal_size,
            complexity=avg_complexity,
            strategy=strategy
        )
        
        # Generate reasoning
        reasoning = self._generate_reasoning(
            optimal_size, strategy, avg_complexity, system_load, confidence
        )
        
        # Recommend timing
        recommended_timing = self._recommend_optimal_timing(
            estimated_time, system_load, priority, deadline
        )
        
        # Estimate resource requirements
        resource_requirements = self._estimate_resource_requirements(
            optimal_size, avg_complexity, estimated_time
        )
        
        prediction = BatchPrediction(
            optimal_batch_size=optimal_size,
            estimated_processing_time=estimated_time,
            estimated_cost=estimated_cost,
            confidence=confidence,
            strategy_used=strategy,
            reasoning=reasoning,
            recommended_timing=recommended_timing,
            resource_requirements=resource_requirements
        )
        
        logger.success(f"🎯 Predicted optimal batch: size={optimal_size}, "
                      f"time={estimated_time}, cost=${estimated_cost:.4f}, "
                      f"confidence={confidence:.2f}")
        
        return prediction

    def optimize_batch_submission_timing(
        self,
        predictions: List[BatchPrediction],
        max_concurrent_batches: int = 3
    ) -> List[Tuple[BatchPrediction, datetime]]:
        """
        Optimize the timing of multiple batch submissions for maximum efficiency.
        
        Args:
            predictions: List of batch predictions to schedule
            max_concurrent_batches: Maximum concurrent batches allowed
            
        Returns:
            List of (prediction, optimal_submission_time) tuples
        """
        logger.info(f"⏰ Optimizing submission timing for {len(predictions)} batches")
        
        # Sort by priority and deadline
        sorted_predictions = sorted(
            predictions,
            key=lambda p: (
                self._get_priority_score(p),
                p.recommended_timing.timestamp()
            )
        )
        
        scheduled_batches = []
        current_time = datetime.now()
        active_slots = []
        
        for prediction in sorted_predictions:
            # Find the next available slot
            optimal_time = self._find_next_available_slot(
                current_time, active_slots, prediction, max_concurrent_batches
            )
            
            scheduled_batches.append((prediction, optimal_time))
            
            # Add to active slots
            end_time = optimal_time + prediction.estimated_processing_time
            active_slots.append((optimal_time, end_time))
            
            # Clean up expired slots
            active_slots = [
                (start, end) for start, end in active_slots
                if end > optimal_time
            ]
        
        logger.success(f"📅 Optimized scheduling for {len(scheduled_batches)} batches")
        return scheduled_batches

    def learn_from_batch_outcome(
        self,
        batch_id: str,
        prediction: BatchPrediction,
        actual_outcome: Dict[str, Any]
    ):
        """
        Learn from actual batch outcomes to improve future predictions.
        
        Args:
            batch_id: The batch ID that completed
            prediction: The original prediction made
            actual_outcome: The actual results
        """
        logger.info(f"📊 Learning from batch outcome: {batch_id}")
        
        try:
            # Extract actual metrics
            actual_time = timedelta(seconds=actual_outcome.get("processing_time_seconds", 0))
            actual_cost = actual_outcome.get("cost", 0.0)
            success_rate = actual_outcome.get("success_rate", 1.0)
            actual_size = actual_outcome.get("request_count", prediction.optimal_batch_size)
            
            # Create outcome record
            outcome = BatchOutcome(
                batch_id=batch_id,
                predicted_size=prediction.optimal_batch_size,
                actual_size=actual_size,
                predicted_time=prediction.estimated_processing_time,
                actual_time=actual_time,
                predicted_cost=prediction.estimated_cost,
                actual_cost=actual_cost,
                success_rate=success_rate,
                strategy_used=prediction.strategy_used,
                task_complexities=[TaskComplexity.MODERATE]  # Default for now
            )
            
            # Add to history
            self.batch_history.append(outcome)
            
            # Update performance metrics
            self._update_performance_metrics(outcome)
            
            # Adjust optimization parameters
            self._adjust_optimization_parameters(outcome)
            
            # Save learning data
            self._save_historical_data()
            
            logger.success(f"📈 Learning completed for batch {batch_id}")
            
        except Exception as e:
            logger.error(f"Failed to learn from batch outcome: {e}")

    def get_optimization_insights(self) -> Dict[str, Any]:
        """
        Get insights about batch optimization performance and recommendations.
        
        Returns:
            Dictionary with optimization insights and metrics
        """
        if not self.batch_history:
            return {
                "status": "insufficient_data",
                "message": "Not enough historical data for insights",
                "recommendations": ["Process more batches to enable learning"]
            }
        
        recent_batches = self.batch_history[-20:]  # Last 20 batches
        
        # Calculate accuracy metrics
        time_accuracy = self._calculate_time_prediction_accuracy(recent_batches)
        cost_accuracy = self._calculate_cost_prediction_accuracy(recent_batches)
        size_accuracy = self._calculate_size_prediction_accuracy(recent_batches)
        
        # Strategy performance
        strategy_performance = self._analyze_strategy_performance(recent_batches)
        
        # Optimal batch sizes by complexity
        optimal_sizes = self._analyze_optimal_batch_sizes(recent_batches)
        
        # Generate recommendations
        recommendations = self._generate_optimization_recommendations(
            time_accuracy, cost_accuracy, size_accuracy, strategy_performance
        )
        
        insights = {
            "timestamp": datetime.now().isoformat(),
            "data_points": len(self.batch_history),
            "recent_performance": {
                "time_prediction_accuracy": time_accuracy,
                "cost_prediction_accuracy": cost_accuracy,
                "size_prediction_accuracy": size_accuracy,
                "average_success_rate": statistics.mean([b.success_rate for b in recent_batches])
            },
            "strategy_performance": strategy_performance,
            "optimal_batch_sizes": optimal_sizes,
            "recommendations": recommendations,
            "learning_status": {
                "learning_enabled": len(self.batch_history) >= self.min_history_for_learning,
                "confidence_level": self._calculate_overall_confidence(),
                "next_optimization_in": self._time_until_next_optimization()
            }
        }
        
        return insights

    # Private helper methods
    
    def _analyze_task_complexity(self, task: Dict[str, Any]) -> TaskComplexity:
        """Analyze the complexity of a single task."""
        title = task.get("title", "")
        description = task.get("description", "")
        priority = task.get("priority", "medium").lower()
        
        # Simple heuristics for complexity analysis
        text_length = len(f"{title} {description}")
        
        # Check for complexity indicators
        complex_keywords = [
            "refactor", "architecture", "design", "integration", "migration",
            "performance", "optimization", "security", "testing", "deployment",
            "algorithm", "database", "distributed", "scalability"
        ]
        
        text_lower = f"{title} {description}".lower()
        complexity_indicators = sum(1 for keyword in complex_keywords if keyword in text_lower)
        
        # Priority influence
        if priority in ["urgent", "critical"]:
            return TaskComplexity.CRITICAL
        elif complexity_indicators >= 3 or text_length > 500:
            return TaskComplexity.COMPLEX
        elif complexity_indicators >= 1 or text_length > 200:
            return TaskComplexity.MODERATE
        else:
            return TaskComplexity.SIMPLE

    def _calculate_average_complexity(self, complexities: List[TaskComplexity]) -> float:
        """Calculate average complexity score from complexity levels."""
        complexity_scores = {
            TaskComplexity.SIMPLE: 0.25,
            TaskComplexity.MODERATE: 0.5,
            TaskComplexity.COMPLEX: 0.75,
            TaskComplexity.CRITICAL: 1.0
        }
        
        scores = [complexity_scores[c] for c in complexities]
        return statistics.mean(scores) if scores else 0.5

    def _get_current_system_load(self) -> SystemLoad:
        """Get current system load metrics."""
        # In a real implementation, this would gather actual system metrics
        # For now, we'll simulate reasonable values
        
        active_batches = 0
        queue_length = 0
        
        # Try to get real data from hub if available
        if self.hub and hasattr(self.hub, 'batch_manager'):
            try:
                active_batches = len(self.hub.batch_manager.list_active_batches())
            except Exception:
                pass
        
        return SystemLoad(
            cpu_usage=0.3,  # 30% CPU usage
            memory_usage=0.4,  # 40% memory usage
            active_batches=active_batches,
            queue_length=queue_length,
            api_rate_limit_remaining=1000,  # Assume good rate limit status
            estimated_wait_time=timedelta(minutes=2)
        )

    def _determine_adaptive_strategy(
        self,
        task_complexities: List[TaskComplexity],
        system_load: SystemLoad,
        priority: str,
        deadline: Optional[datetime]
    ) -> BatchStrategy:
        """Determine the best strategy based on current conditions."""
        
        # High priority or tight deadline -> speed optimized
        if priority.lower() in ["urgent", "critical"] or (
            deadline and deadline < datetime.now() + timedelta(hours=2)
        ):
            return BatchStrategy.SPEED_OPTIMIZED
        
        # High system load -> cost optimized (fewer, larger batches)
        if system_load.active_batches > 5 or system_load.cpu_usage > 0.8:
            return BatchStrategy.COST_OPTIMIZED
        
        # Complex tasks -> balanced approach
        complex_count = sum(1 for c in task_complexities if c in [TaskComplexity.COMPLEX, TaskComplexity.CRITICAL])
        if complex_count > len(task_complexities) * 0.5:
            return BatchStrategy.BALANCED
        
        # Default to balanced
        return BatchStrategy.BALANCED

    def _predict_optimal_batch_size(
        self,
        task_count: int,
        avg_complexity: float,
        strategy: BatchStrategy,
        system_load: SystemLoad
    ) -> int:
        """Predict optimal batch size based on various factors."""
        
        # Base size from complexity
        base_size = int(50 * (1 - avg_complexity))  # 50 for simple, 25 for moderate, etc.
        
        # Strategy adjustments
        strategy_multipliers = {
            BatchStrategy.COST_OPTIMIZED: 1.5,
            BatchStrategy.SPEED_OPTIMIZED: 0.5,
            BatchStrategy.BALANCED: 1.0,
            BatchStrategy.ADAPTIVE: 1.0
        }
        
        adjusted_size = int(base_size * strategy_multipliers[strategy])
        
        # System load adjustments
        if system_load.active_batches > 3:
            adjusted_size = int(adjusted_size * 1.2)  # Larger batches when busy
        
        # Ensure reasonable bounds
        min_size = max(1, min(5, task_count))
        max_size = min(100, task_count)
        
        optimal_size = max(min_size, min(adjusted_size, max_size))
        
        return optimal_size

    def _estimate_processing_time(
        self,
        batch_size: int,
        avg_complexity: float,
        system_load: SystemLoad
    ) -> timedelta:
        """Estimate batch processing time."""
        
        # Base time per task (in seconds)
        base_time_per_task = 30 + (avg_complexity * 60)  # 30-90 seconds per task
        
        # Batch overhead (diminishing returns)
        batch_overhead = math.log(batch_size) * 10
        
        # System load impact
        load_multiplier = 1 + (system_load.cpu_usage * 0.5)
        
        total_seconds = (base_time_per_task * batch_size + batch_overhead) * load_multiplier
        
        return timedelta(seconds=total_seconds)

    def _estimate_batch_cost(
        self,
        tasks: List[Dict[str, Any]],
        batch_size: int,
        model: str
    ) -> float:
        """Estimate the cost of processing a batch."""
        
        # Estimate tokens per task
        avg_tokens_per_task = 0
        for task in tasks[:batch_size]:  # Only consider tasks that will be in this batch
            title = task.get("title", "")
            description = task.get("description", "")
            # Rough token estimation (1 token ≈ 4 characters)
            task_tokens = len(f"{title} {description}") / 4
            avg_tokens_per_task += task_tokens
        
        if batch_size > 0:
            avg_tokens_per_task /= min(batch_size, len(tasks))
        
        # Add response tokens (estimated)
        avg_tokens_per_task += 500  # Estimated response tokens
        
        # Get cost per token for model
        cost_per_token = self.cost_per_token_estimates.get(model, 0.00003)
        
        total_cost = avg_tokens_per_task * batch_size * cost_per_token
        
        return total_cost

    def _calculate_prediction_confidence(
        self,
        batch_size: int,
        complexity: float,
        strategy: BatchStrategy
    ) -> float:
        """Calculate confidence in the prediction based on historical accuracy."""
        
        if len(self.batch_history) < self.min_history_for_learning:
            return 0.5  # Default confidence with insufficient data
        
        # Base confidence from historical accuracy
        base_confidence = statistics.mean(self.performance_metrics.get("success_rate", [0.8]))
        
        # Adjust based on similarity to historical batches
        similar_batches = [
            b for b in self.batch_history[-20:]  # Recent batches
            if abs(b.predicted_size - batch_size) <= 10
        ]
        
        if similar_batches:
            similarity_bonus = 0.2
        else:
            similarity_bonus = 0.0
        
        confidence = min(1.0, base_confidence + similarity_bonus)
        
        return confidence

    def _generate_reasoning(
        self,
        optimal_size: int,
        strategy: BatchStrategy,
        avg_complexity: float,
        system_load: SystemLoad,
        confidence: float
    ) -> List[str]:
        """Generate human-readable reasoning for the prediction."""
        
        reasoning = []
        
        # Batch size reasoning
        if optimal_size <= 10:
            reasoning.append(f"Small batch size ({optimal_size}) due to high task complexity")
        elif optimal_size >= 50:
            reasoning.append(f"Large batch size ({optimal_size}) for cost efficiency")
        else:
            reasoning.append(f"Medium batch size ({optimal_size}) for balanced processing")
        
        # Strategy reasoning
        strategy_reasons = {
            BatchStrategy.COST_OPTIMIZED: "Cost-optimized strategy selected for efficiency",
            BatchStrategy.SPEED_OPTIMIZED: "Speed-optimized strategy for urgent processing",
            BatchStrategy.BALANCED: "Balanced strategy for optimal cost-speed tradeoff",
            BatchStrategy.ADAPTIVE: "Adaptive strategy based on current conditions"
        }
        reasoning.append(strategy_reasons[strategy])
        
        # System load reasoning
        if system_load.active_batches > 3:
            reasoning.append("Adjusted for high system load")
        
        # Confidence reasoning
        if confidence > 0.8:
            reasoning.append("High confidence based on historical accuracy")
        elif confidence < 0.6:
            reasoning.append("Lower confidence - limited historical data")
        
        return reasoning

    def _recommend_optimal_timing(
        self,
        estimated_time: timedelta,
        system_load: SystemLoad,
        priority: str,
        deadline: Optional[datetime]
    ) -> datetime:
        """Recommend optimal timing for batch submission."""
        
        now = datetime.now()
        
        # Immediate submission for urgent tasks
        if priority.lower() in ["urgent", "critical"]:
            return now
        
        # Consider deadline
        if deadline:
            latest_start = deadline - estimated_time - timedelta(minutes=30)  # Buffer
            if latest_start <= now:
                return now
        
        # Optimize for system load
        if system_load.active_batches > 3:
            # Delay submission to reduce load
            delay = timedelta(minutes=system_load.active_batches * 5)
            return now + delay
        
        # Default to immediate submission
        return now

    def _estimate_resource_requirements(
        self,
        batch_size: int,
        avg_complexity: float,
        estimated_time: timedelta
    ) -> Dict[str, Any]:
        """Estimate resource requirements for the batch."""
        
        return {
            "estimated_memory_mb": batch_size * 10 * (1 + avg_complexity),
            "estimated_cpu_cores": min(4, max(1, batch_size // 10)),
            "estimated_network_mb": batch_size * 2,
            "estimated_storage_mb": batch_size * 5,
            "concurrent_requests": min(10, batch_size),
            "estimated_duration_minutes": estimated_time.total_seconds() / 60
        }

    def _find_next_available_slot(
        self,
        current_time: datetime,
        active_slots: List[Tuple[datetime, datetime]],
        prediction: BatchPrediction,
        max_concurrent: int
    ) -> datetime:
        """Find the next available time slot for batch submission."""
        
        candidate_time = max(current_time, prediction.recommended_timing)
        
        while True:
            # Count overlapping batches at candidate time
            overlapping = sum(
                1 for start, end in active_slots
                if start <= candidate_time < end
            )
            
            if overlapping < max_concurrent:
                return candidate_time
            
            # Find next available slot
            next_end_time = min(
                end for start, end in active_slots
                if end > candidate_time
            )
            candidate_time = next_end_time
        
        return candidate_time

    def _get_priority_score(self, prediction: BatchPrediction) -> float:
        """Get priority score for scheduling."""
        strategy_priorities = {
            BatchStrategy.SPEED_OPTIMIZED: 1.0,
            BatchStrategy.BALANCED: 0.5,
            BatchStrategy.COST_OPTIMIZED: 0.3,
            BatchStrategy.ADAPTIVE: 0.7
        }
        
        return strategy_priorities.get(prediction.strategy_used, 0.5)

    def _update_performance_metrics(self, outcome: BatchOutcome):
        """Update performance metrics based on batch outcome."""
        
        # Time prediction accuracy
        time_error = abs(
            (outcome.actual_time - outcome.predicted_time).total_seconds() /
            outcome.predicted_time.total_seconds()
        )
        time_accuracy = max(0, 1 - time_error)
        self.performance_metrics["time_prediction_accuracy"].append(time_accuracy)
        
        # Cost prediction accuracy
        if outcome.predicted_cost > 0:
            cost_error = abs(outcome.actual_cost - outcome.predicted_cost) / outcome.predicted_cost
            cost_accuracy = max(0, 1 - cost_error)
            self.performance_metrics["cost_prediction_accuracy"].append(cost_accuracy)
        
        # Batch size accuracy
        size_error = abs(outcome.actual_size - outcome.predicted_size) / max(1, outcome.predicted_size)
        size_accuracy = max(0, 1 - size_error)
        self.performance_metrics["batch_size_accuracy"].append(size_accuracy)
        
        # Success rate
        self.performance_metrics["success_rate"].append(outcome.success_rate)
        
        # Keep only recent metrics (last 50 batches)
        for metric_list in self.performance_metrics.values():
            if len(metric_list) > 50:
                metric_list[:] = metric_list[-50:]

    def _adjust_optimization_parameters(self, outcome: BatchOutcome):
        """Adjust optimization parameters based on learning."""
        
        if len(self.batch_history) < self.min_history_for_learning:
            return
        
        # Adjust optimal batch sizes based on success
        if outcome.success_rate > 0.9 and outcome.actual_time < outcome.predicted_time:
            # Batch was successful and faster than expected - can increase size
            for complexity in self.optimal_batch_sizes:
                self.optimal_batch_sizes[complexity] = min(
                    100, 
                    int(self.optimal_batch_sizes[complexity] * (1 + self.learning_rate))
                )
        elif outcome.success_rate < 0.7:
            # Batch had issues - decrease size
            for complexity in self.optimal_batch_sizes:
                self.optimal_batch_sizes[complexity] = max(
                    5,
                    int(self.optimal_batch_sizes[complexity] * (1 - self.learning_rate))
                )

    def _calculate_time_prediction_accuracy(self, batches: List[BatchOutcome]) -> float:
        """Calculate time prediction accuracy from recent batches."""
        if not batches:
            return 0.0
        
        accuracies = []
        for batch in batches:
            if batch.predicted_time.total_seconds() > 0:
                error = abs(
                    (batch.actual_time - batch.predicted_time).total_seconds() /
                    batch.predicted_time.total_seconds()
                )
                accuracy = max(0, 1 - error)
                accuracies.append(accuracy)
        
        return statistics.mean(accuracies) if accuracies else 0.0

    def _calculate_cost_prediction_accuracy(self, batches: List[BatchOutcome]) -> float:
        """Calculate cost prediction accuracy from recent batches."""
        if not batches:
            return 0.0
        
        accuracies = []
        for batch in batches:
            if batch.predicted_cost > 0:
                error = abs(batch.actual_cost - batch.predicted_cost) / batch.predicted_cost
                accuracy = max(0, 1 - error)
                accuracies.append(accuracy)
        
        return statistics.mean(accuracies) if accuracies else 0.0

    def _calculate_size_prediction_accuracy(self, batches: List[BatchOutcome]) -> float:
        """Calculate batch size prediction accuracy."""
        if not batches:
            return 0.0
        
        accuracies = []
        for batch in batches:
            if batch.predicted_size > 0:
                error = abs(batch.actual_size - batch.predicted_size) / batch.predicted_size
                accuracy = max(0, 1 - error)
                accuracies.append(accuracy)
        
        return statistics.mean(accuracies) if accuracies else 0.0

    def _analyze_strategy_performance(self, batches: List[BatchOutcome]) -> Dict[str, Dict[str, float]]:
        """Analyze performance by strategy."""
        strategy_stats = {}
        
        for strategy in BatchStrategy:
            strategy_batches = [b for b in batches if b.strategy_used == strategy]
            if strategy_batches:
                strategy_stats[strategy.value] = {
                    "count": len(strategy_batches),
                    "avg_success_rate": statistics.mean([b.success_rate for b in strategy_batches]),
                    "avg_time_accuracy": self._calculate_time_prediction_accuracy(strategy_batches),
                    "avg_cost_accuracy": self._calculate_cost_prediction_accuracy(strategy_batches)
                }
        
        return strategy_stats

    def _analyze_optimal_batch_sizes(self, batches: List[BatchOutcome]) -> Dict[str, int]:
        """Analyze optimal batch sizes by complexity."""
        return {complexity.value: size for complexity, size in self.optimal_batch_sizes.items()}

    def _generate_optimization_recommendations(
        self,
        time_accuracy: float,
        cost_accuracy: float,
        size_accuracy: float,
        strategy_performance: Dict[str, Dict[str, float]]
    ) -> List[str]:
        """Generate optimization recommendations based on performance."""
        
        recommendations = []
        
        if time_accuracy < 0.7:
            recommendations.append("Time predictions need improvement - consider adjusting complexity analysis")
        
        if cost_accuracy < 0.8:
            recommendations.append("Cost predictions could be more accurate - review token estimation")
        
        if size_accuracy < 0.8:
            recommendations.append("Batch size predictions need refinement - analyze task complexity better")
        
        # Strategy recommendations
        best_strategy = max(
            strategy_performance.items(),
            key=lambda x: x[1].get("avg_success_rate", 0),
            default=(None, {})
        )
        
        if best_strategy[0]:
            recommendations.append(f"Consider using {best_strategy[0]} strategy more often (best performance)")
        
        if not recommendations:
            recommendations.append("System is performing well - continue current optimization approach")
        
        return recommendations

    def _calculate_overall_confidence(self) -> float:
        """Calculate overall system confidence."""
        if not self.performance_metrics["success_rate"]:
            return 0.5
        
        return statistics.mean(self.performance_metrics["success_rate"])

    def _time_until_next_optimization(self) -> str:
        """Estimate time until next optimization cycle."""
        batches_needed = max(0, self.min_history_for_learning - len(self.batch_history))
        if batches_needed == 0:
            return "Continuous learning active"
        else:
            return f"{batches_needed} more batches needed for optimization"

    def _load_historical_data(self):
        """Load historical batch data for learning."""
        try:
            data_file = Path("artifacts/batch/optimization_history.json")
            if data_file.exists():
                with open(data_file, 'r') as f:
                    data = json.load(f)
                    
                # Load batch history
                for batch_data in data.get("batch_history", []):
                    outcome = BatchOutcome(
                        batch_id=batch_data["batch_id"],
                        predicted_size=batch_data["predicted_size"],
                        actual_size=batch_data["actual_size"],
                        predicted_time=timedelta(seconds=batch_data["predicted_time_seconds"]),
                        actual_time=timedelta(seconds=batch_data["actual_time_seconds"]),
                        predicted_cost=batch_data["predicted_cost"],
                        actual_cost=batch_data["actual_cost"],
                        success_rate=batch_data["success_rate"],
                        strategy_used=BatchStrategy(batch_data["strategy_used"]),
                        task_complexities=[TaskComplexity(c) for c in batch_data["task_complexities"]],
                        timestamp=datetime.fromisoformat(batch_data["timestamp"])
                    )
                    self.batch_history.append(outcome)
                
                # Load optimization parameters
                if "optimal_batch_sizes" in data:
                    for complexity_str, size in data["optimal_batch_sizes"].items():
                        complexity = TaskComplexity(complexity_str)
                        self.optimal_batch_sizes[complexity] = size
                
                logger.info(f"📚 Loaded {len(self.batch_history)} historical batch records")
                
        except Exception as e:
            logger.debug(f"Could not load historical data: {e}")

    def _save_historical_data(self):
        """Save historical data for future learning."""
        try:
            data_file = Path("artifacts/batch/optimization_history.json")
            data_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Prepare data for serialization
            batch_history_data = []
            for outcome in self.batch_history[-100:]:  # Keep last 100 records
                batch_history_data.append({
                    "batch_id": outcome.batch_id,
                    "predicted_size": outcome.predicted_size,
                    "actual_size": outcome.actual_size,
                    "predicted_time_seconds": outcome.predicted_time.total_seconds(),
                    "actual_time_seconds": outcome.actual_time.total_seconds(),
                    "predicted_cost": outcome.predicted_cost,
                    "actual_cost": outcome.actual_cost,
                    "success_rate": outcome.success_rate,
                    "strategy_used": outcome.strategy_used.value,
                    "task_complexities": [c.value for c in outcome.task_complexities],
                    "timestamp": outcome.timestamp.isoformat()
                })
            
            data = {
                "batch_history": batch_history_data,
                "optimal_batch_sizes": {
                    complexity.value: size 
                    for complexity, size in self.optimal_batch_sizes.items()
                },
                "performance_metrics": self.performance_metrics,
                "last_updated": datetime.now().isoformat()
            }
            
            with open(data_file, 'w') as f:
                json.dump(data, f, indent=2)
                
            logger.debug("💾 Saved optimization history")
            
        except Exception as e:
            logger.error(f"Failed to save historical data: {e}")