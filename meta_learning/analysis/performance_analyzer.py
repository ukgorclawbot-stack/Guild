"""Main Performance Analyzer system for comprehensive strategy evaluation."""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import json
from pathlib import Path

from .metrics import MetricCollector, PerformanceMetrics
from .comparison import StrategyComparator, ComparisonResult
from ..strategy import LearningStrategy, StrategyRepository
from ..core.types import Domain, AlgorithmType
from ..config import get_config


class PerformanceAnalyzer:
    """Comprehensive performance analysis system for meta-learning strategies."""
    
    def __init__(self, strategy_repository: StrategyRepository, 
                 config: Optional[Dict[str, Any]] = None):
        self.strategy_repository = strategy_repository
        self.config = config or {}
        self.global_config = get_config()
        self.logger = logging.getLogger("meta_learning.performance_analyzer")
        
        # Core components
        self.metric_collector = MetricCollector()
        self.strategy_comparator = StrategyComparator(self.config.get("comparison", {}))
        
        # Performance data storage
        self._performance_history: Dict[str, List[PerformanceMetrics]] = defaultdict(list)
        self._comparison_history: List[ComparisonResult] = []
        
        # Analysis cache
        self._analysis_cache: Dict[str, Any] = {}
        self._cache_expiry: Dict[str, datetime] = {}
        
        # Configuration
        self.cache_duration = timedelta(minutes=self.config.get("cache_duration_minutes", 30))
        self.max_history_per_strategy = self.config.get("max_history_per_strategy", 100)
        
        # Storage path for persistence
        self.storage_path = Path(self.config.get("storage_path", "performance_data"))
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Load existing data
        self._load_performance_data()
    
    def start_performance_measurement(self, strategy: LearningStrategy, 
                                    task_id: Optional[str] = None) -> str:
        """Start measuring performance for a strategy execution."""
        measurement_id = f"{strategy.id}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        
        self.metric_collector.start_measurement(
            measurement_id=measurement_id,
            strategy_id=strategy.id,
            task_id=task_id
        )
        
        self.logger.info(f"Started performance measurement {measurement_id} for strategy {strategy.name}")
        return measurement_id
    
    def record_performance_sample(self, measurement_id: str, accuracy: float,
                                loss: Optional[float] = None, iteration: int = 0,
                                additional_metrics: Optional[Dict[str, float]] = None) -> None:
        """Record a performance sample during strategy execution."""
        self.metric_collector.record_performance_sample(
            measurement_id=measurement_id,
            accuracy=accuracy,
            loss=loss,
            iteration=iteration,
            additional_metrics=additional_metrics
        )
    
    def complete_performance_measurement(self, measurement_id: str, final_accuracy: float,
                                       convergence_iterations: int, converged: bool = True,
                                       additional_metrics: Optional[Dict[str, Any]] = None) -> PerformanceMetrics:
        """Complete performance measurement and store results."""
        metrics = self.metric_collector.end_measurement(
            measurement_id=measurement_id,
            final_accuracy=final_accuracy,
            convergence_iterations=convergence_iterations,
            converged=converged,
            additional_metrics=additional_metrics
        )
        
        # Store metrics in history
        strategy_id = metrics.strategy_id
        if strategy_id:
            self._performance_history[strategy_id].append(metrics)
            
            # Limit history size
            if len(self._performance_history[strategy_id]) > self.max_history_per_strategy:
                self._performance_history[strategy_id] = \
                    self._performance_history[strategy_id][-self.max_history_per_strategy:]
            
            # Update strategy performance in repository
            self.strategy_repository.update_strategy_performance(
                strategy_id=strategy_id,
                metric_name="accuracy",
                value=final_accuracy,
                context=f"measurement_{measurement_id}"
            )
            
            # Invalidate cache for this strategy
            self._invalidate_cache(strategy_id)
        
        # Save performance data
        self._save_performance_data()
        
        self.logger.info(f"Completed performance measurement {measurement_id}: "
                        f"accuracy={final_accuracy:.3f}, converged={converged}")
        
        return metrics
    
    def compare_strategies(self, strategy_a_id: str, strategy_b_id: str,
                          domain: Optional[Domain] = None,
                          min_samples: int = 3) -> Optional[ComparisonResult]:
        """Compare two strategies based on their performance history."""
        
        # Get strategies
        strategy_a = self.strategy_repository.get_strategy(strategy_a_id)
        strategy_b = self.strategy_repository.get_strategy(strategy_b_id)
        
        if not strategy_a or not strategy_b:
            self.logger.error(f"One or both strategies not found: {strategy_a_id}, {strategy_b_id}")
            return None
        
        # Get performance metrics
        metrics_a = self._performance_history.get(strategy_a_id, [])
        metrics_b = self._performance_history.get(strategy_b_id, [])
        
        # Filter by domain if specified
        if domain:
            metrics_a = [m for m in metrics_a if m.domain == domain]
            metrics_b = [m for m in metrics_b if m.domain == domain]
        
        # Check minimum sample requirements
        if len(metrics_a) < min_samples or len(metrics_b) < min_samples:
            self.logger.warning(f"Insufficient samples for comparison: "
                              f"{len(metrics_a)} vs {len(metrics_b)} (min: {min_samples})")
            return None
        
        # Perform comparison
        comparison = self.strategy_comparator.compare_strategies(
            strategy_a=strategy_a,
            strategy_b=strategy_b,
            metrics_a=metrics_a,
            metrics_b=metrics_b,
            domain=domain
        )
        
        # Store comparison result
        self._comparison_history.append(comparison)
        
        self.logger.info(f"Strategy comparison completed: {comparison.winner} wins "
                        f"with confidence {comparison.confidence:.2f}")
        
        return comparison
    
    def rank_strategies(self, domain: Optional[Domain] = None,
                       algorithm_type: Optional[AlgorithmType] = None,
                       min_samples: int = 1) -> List[Tuple[LearningStrategy, float]]:
        """Rank all strategies based on their performance."""
        
        # Get strategies to rank
        if domain:
            strategies = self.strategy_repository.get_strategies_by_domain(domain)
        elif algorithm_type:
            strategies = self.strategy_repository.get_strategies_by_type(algorithm_type)
        else:
            strategies = self.strategy_repository.get_all_strategies()
        
        # Filter strategies with sufficient performance data
        valid_strategies = []
        strategy_metrics = {}
        
        for strategy in strategies:
            metrics = self._performance_history.get(strategy.id, [])
            
            # Filter by domain if specified
            if domain:
                metrics = [m for m in metrics if m.domain == domain]
            
            if len(metrics) >= min_samples:
                valid_strategies.append(strategy)
                strategy_metrics[strategy.id] = metrics
        
        if not valid_strategies:
            self.logger.warning("No strategies with sufficient performance data for ranking")
            return []
        
        # Perform ranking
        rankings = self.strategy_comparator.rank_strategies(
            strategies=valid_strategies,
            strategy_metrics=strategy_metrics,
            domain=domain
        )
        
        self.logger.info(f"Ranked {len(rankings)} strategies. "
                        f"Top performer: {rankings[0][0].name if rankings else 'None'}")
        
        return rankings
    
    def get_strategy_performance_summary(self, strategy_id: str,
                                       domain: Optional[Domain] = None) -> Optional[Dict[str, Any]]:
        """Get comprehensive performance summary for a strategy."""
        
        cache_key = f"summary_{strategy_id}_{domain}"
        
        # Check cache
        if self._is_cache_valid(cache_key):
            return self._analysis_cache[cache_key]
        
        # Get strategy and metrics
        strategy = self.strategy_repository.get_strategy(strategy_id)
        if not strategy:
            return None
        
        metrics = self._performance_history.get(strategy_id, [])
        
        # Filter by domain if specified
        if domain:
            metrics = [m for m in metrics if m.domain == domain]
        
        if not metrics:
            return {
                "strategy_id": strategy_id,
                "strategy_name": strategy.name,
                "total_measurements": 0,
                "domain": domain.value if domain else None
            }
        
        # Calculate summary statistics
        accuracies = [m.accuracy for m in metrics]
        execution_times = [m.execution_time_seconds for m in metrics]
        memory_usage = [m.memory_usage_mb for m in metrics]
        convergence_rates = [m.convergence_speed for m in metrics]
        stability_scores = [m.stability_score for m in metrics]
        
        summary = {
            "strategy_id": strategy_id,
            "strategy_name": strategy.name,
            "algorithm_type": strategy.algorithm_type.value,
            "domain": domain.value if domain else None,
            "total_measurements": len(metrics),
            
            # Performance statistics
            "accuracy": {
                "mean": sum(accuracies) / len(accuracies),
                "min": min(accuracies),
                "max": max(accuracies),
                "std": self._calculate_std(accuracies)
            },
            
            "execution_time": {
                "mean": sum(execution_times) / len(execution_times),
                "min": min(execution_times),
                "max": max(execution_times),
                "std": self._calculate_std(execution_times)
            },
            
            "memory_usage": {
                "mean": sum(memory_usage) / len(memory_usage),
                "min": min(memory_usage),
                "max": max(memory_usage),
                "std": self._calculate_std(memory_usage)
            },
            
            "convergence_speed": {
                "mean": sum(convergence_rates) / len(convergence_rates),
                "min": min(convergence_rates),
                "max": max(convergence_rates),
                "std": self._calculate_std(convergence_rates)
            },
            
            "stability": {
                "mean": sum(stability_scores) / len(stability_scores),
                "min": min(stability_scores),
                "max": max(stability_scores),
                "std": self._calculate_std(stability_scores)
            },
            
            # Recent performance trend
            "recent_trend": self._calculate_performance_trend(metrics),
            
            # Efficiency metrics
            "efficiency": {
                "cpu_efficiency": sum(m.cpu_efficiency for m in metrics) / len(metrics),
                "memory_efficiency": sum(m.memory_efficiency for m in metrics) / len(metrics)
            },
            
            # Temporal information
            "first_measurement": min(m.timestamp for m in metrics).isoformat(),
            "last_measurement": max(m.timestamp for m in metrics).isoformat(),
            "measurement_span_days": (max(m.timestamp for m in metrics) - 
                                    min(m.timestamp for m in metrics)).days
        }
        
        # Cache the result
        self._analysis_cache[cache_key] = summary
        self._cache_expiry[cache_key] = datetime.now() + self.cache_duration
        
        return summary
    
    def get_performance_trends(self, strategy_id: str, 
                             days: int = 30) -> Optional[Dict[str, Any]]:
        """Get performance trends for a strategy over time."""
        
        metrics = self._performance_history.get(strategy_id, [])
        if not metrics:
            return None
        
        # Filter by time window
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_metrics = [m for m in metrics if m.timestamp >= cutoff_date]
        
        if not recent_metrics:
            return None
        
        # Sort by timestamp
        recent_metrics.sort(key=lambda m: m.timestamp)
        
        # Calculate trends
        timestamps = [m.timestamp for m in recent_metrics]
        accuracies = [m.accuracy for m in recent_metrics]
        execution_times = [m.execution_time_seconds for m in recent_metrics]
        
        return {
            "strategy_id": strategy_id,
            "time_window_days": days,
            "measurement_count": len(recent_metrics),
            "accuracy_trend": self._calculate_trend(timestamps, accuracies),
            "execution_time_trend": self._calculate_trend(timestamps, execution_times),
            "first_measurement": timestamps[0].isoformat(),
            "last_measurement": timestamps[-1].isoformat()
        }
    
    def _calculate_std(self, values: List[float]) -> float:
        """Calculate standard deviation."""
        if len(values) < 2:
            return 0.0
        
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
        return variance ** 0.5
    
    def _calculate_performance_trend(self, metrics: List[PerformanceMetrics]) -> str:
        """Calculate recent performance trend."""
        if len(metrics) < 3:
            return "insufficient_data"
        
        # Sort by timestamp
        sorted_metrics = sorted(metrics, key=lambda m: m.timestamp)
        
        # Compare recent vs older performance
        split_point = len(sorted_metrics) // 2
        older_metrics = sorted_metrics[:split_point]
        recent_metrics = sorted_metrics[split_point:]
        
        older_avg = sum(m.accuracy for m in older_metrics) / len(older_metrics)
        recent_avg = sum(m.accuracy for m in recent_metrics) / len(recent_metrics)
        
        improvement = recent_avg - older_avg
        
        if improvement > 0.05:
            return "improving"
        elif improvement < -0.05:
            return "declining"
        else:
            return "stable"
    
    def _calculate_trend(self, timestamps: List[datetime], values: List[float]) -> Dict[str, Any]:
        """Calculate trend statistics."""
        if len(values) < 2:
            return {"trend": "insufficient_data"}
        
        # Simple linear trend calculation
        n = len(values)
        x_values = list(range(n))
        
        # Calculate slope
        x_mean = sum(x_values) / n
        y_mean = sum(values) / n
        
        numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, values))
        denominator = sum((x - x_mean) ** 2 for x in x_values)
        
        if denominator == 0:
            slope = 0
        else:
            slope = numerator / denominator
        
        # Determine trend direction
        if slope > 0.01:
            trend = "increasing"
        elif slope < -0.01:
            trend = "decreasing"
        else:
            trend = "stable"
        
        return {
            "trend": trend,
            "slope": slope,
            "start_value": values[0],
            "end_value": values[-1],
            "change": values[-1] - values[0],
            "change_percent": ((values[-1] - values[0]) / values[0] * 100) if values[0] != 0 else 0
        }
    
    def _is_cache_valid(self, cache_key: str) -> bool:
        """Check if cache entry is valid."""
        if cache_key not in self._analysis_cache:
            return False
        
        expiry_time = self._cache_expiry.get(cache_key)
        if not expiry_time or datetime.now() > expiry_time:
            # Remove expired cache entry
            if cache_key in self._analysis_cache:
                del self._analysis_cache[cache_key]
            if cache_key in self._cache_expiry:
                del self._cache_expiry[cache_key]
            return False
        
        return True
    
    def _invalidate_cache(self, strategy_id: str) -> None:
        """Invalidate cache entries for a strategy."""
        keys_to_remove = [
            key for key in self._analysis_cache.keys()
            if key.startswith(f"summary_{strategy_id}")
        ]
        
        for key in keys_to_remove:
            if key in self._analysis_cache:
                del self._analysis_cache[key]
            if key in self._cache_expiry:
                del self._cache_expiry[key]
    
    def _save_performance_data(self) -> None:
        """Save performance data to persistent storage."""
        try:
            # Save performance history
            history_file = self.storage_path / "performance_history.json"
            history_data = {}
            
            for strategy_id, metrics_list in self._performance_history.items():
                history_data[strategy_id] = [m.to_dict() for m in metrics_list]
            
            with open(history_file, 'w') as f:
                json.dump(history_data, f, indent=2)
            
            # Save comparison history
            comparison_file = self.storage_path / "comparison_history.json"
            comparison_data = []
            
            for comp in self._comparison_history:
                comparison_data.append({
                    "strategy_a_id": comp.strategy_a_id,
                    "strategy_b_id": comp.strategy_b_id,
                    "winner": comp.winner,
                    "confidence": comp.confidence,
                    "accuracy_difference": comp.accuracy_difference,
                    "efficiency_difference": comp.efficiency_difference,
                    "stability_difference": comp.stability_difference,
                    "overall_score_difference": comp.overall_score_difference,
                    "p_value": comp.p_value,
                    "sample_size_a": comp.sample_size_a,
                    "sample_size_b": comp.sample_size_b,
                    "comparison_timestamp": comp.comparison_timestamp.isoformat(),
                    "domain": comp.domain.value if comp.domain else None
                })
            
            with open(comparison_file, 'w') as f:
                json.dump(comparison_data, f, indent=2)
            
            self.logger.debug("Performance data saved successfully")
            
        except Exception as e:
            self.logger.error(f"Error saving performance data: {e}")
    
    def _load_performance_data(self) -> None:
        """Load performance data from persistent storage."""
        try:
            # Load performance history
            history_file = self.storage_path / "performance_history.json"
            if history_file.exists():
                with open(history_file, 'r') as f:
                    history_data = json.load(f)
                
                for strategy_id, metrics_data in history_data.items():
                    metrics_list = [PerformanceMetrics.from_dict(m) for m in metrics_data]
                    self._performance_history[strategy_id] = metrics_list
                
                self.logger.info(f"Loaded performance history for {len(history_data)} strategies")
            
            # Load comparison history
            comparison_file = self.storage_path / "comparison_history.json"
            if comparison_file.exists():
                with open(comparison_file, 'r') as f:
                    comparison_data = json.load(f)
                
                for comp_data in comparison_data:
                    domain = Domain(comp_data["domain"]) if comp_data.get("domain") else None
                    timestamp = datetime.fromisoformat(comp_data["comparison_timestamp"])
                    
                    comparison = ComparisonResult(
                        strategy_a_id=comp_data["strategy_a_id"],
                        strategy_b_id=comp_data["strategy_b_id"],
                        winner=comp_data["winner"],
                        confidence=comp_data["confidence"],
                        accuracy_difference=comp_data["accuracy_difference"],
                        efficiency_difference=comp_data["efficiency_difference"],
                        stability_difference=comp_data["stability_difference"],
                        overall_score_difference=comp_data["overall_score_difference"],
                        p_value=comp_data.get("p_value"),
                        sample_size_a=comp_data["sample_size_a"],
                        sample_size_b=comp_data["sample_size_b"],
                        comparison_timestamp=timestamp,
                        domain=domain
                    )
                    
                    self._comparison_history.append(comparison)
                
                self.logger.info(f"Loaded {len(comparison_data)} comparison results")
            
        except Exception as e:
            self.logger.error(f"Error loading performance data: {e}")
    
    def get_analyzer_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the Performance Analyzer."""
        return {
            "total_strategies_tracked": len(self._performance_history),
            "total_measurements": sum(len(metrics) for metrics in self._performance_history.values()),
            "total_comparisons": len(self._comparison_history),
            "active_measurements": len(self.metric_collector.get_active_measurements()),
            "cache_entries": len(self._analysis_cache),
            "storage_path": str(self.storage_path)
        }