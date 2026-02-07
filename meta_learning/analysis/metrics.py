"""Comprehensive performance metrics collection and analysis."""

import time
import psutil
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import numpy as np
from threading import Lock

from ..core.types import AlgorithmType, Domain


@dataclass
class PerformanceMetrics:
    """Comprehensive performance metrics for a learning strategy execution."""

    # Execution metrics (required fields first)
    execution_time_seconds: float
    convergence_iterations: int
    memory_usage_mb: float
    cpu_utilization_percent: float
    accuracy: float
    convergence_speed: float  # iterations per second to reach target
    stability_score: float  # variance in performance over time
    final_convergence: bool  # whether algorithm fully converged
    memory_efficiency: float  # performance per MB used
    cpu_efficiency: float  # performance per CPU second

    # Optional learning metrics
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    loss: Optional[float] = None

    # Optional efficiency metrics
    energy_efficiency: Optional[float] = None  # performance per joule (if available)

    # Optional meta-learning specific metrics
    transfer_effectiveness: Optional[float] = None  # how well knowledge transfers
    adaptation_speed: Optional[float] = None  # speed of adapting to new domains
    generalization_score: Optional[float] = None  # performance across different tasks

    # Temporal tracking with defaults
    timestamp: datetime = field(default_factory=datetime.now)
    measurement_duration: timedelta = field(
        default_factory=lambda: timedelta(seconds=0)
    )

    # Optional context information
    task_id: Optional[str] = None
    strategy_id: Optional[str] = None
    domain: Optional[Domain] = None
    algorithm_type: Optional[AlgorithmType] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary format."""
        return {
            "execution_time_seconds": self.execution_time_seconds,
            "convergence_iterations": self.convergence_iterations,
            "memory_usage_mb": self.memory_usage_mb,
            "cpu_utilization_percent": self.cpu_utilization_percent,
            "accuracy": self.accuracy,
            "precision": self.precision,
            "recall": self.recall,
            "f1_score": self.f1_score,
            "loss": self.loss,
            "convergence_speed": self.convergence_speed,
            "stability_score": self.stability_score,
            "final_convergence": self.final_convergence,
            "memory_efficiency": self.memory_efficiency,
            "cpu_efficiency": self.cpu_efficiency,
            "energy_efficiency": self.energy_efficiency,
            "transfer_effectiveness": self.transfer_effectiveness,
            "adaptation_speed": self.adaptation_speed,
            "generalization_score": self.generalization_score,
            "timestamp": self.timestamp.isoformat(),
            "measurement_duration": self.measurement_duration.total_seconds(),
            "task_id": self.task_id,
            "strategy_id": self.strategy_id,
            "domain": self.domain.value if self.domain else None,
            "algorithm_type": (
                self.algorithm_type.value if self.algorithm_type else None
            ),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PerformanceMetrics":
        """Create metrics from dictionary format."""
        # Convert string values back to enums
        domain = Domain(data["domain"]) if data.get("domain") else None
        algorithm_type = (
            AlgorithmType(data["algorithm_type"])
            if data.get("algorithm_type")
            else None
        )
        timestamp = (
            datetime.fromisoformat(data["timestamp"])
            if data.get("timestamp")
            else datetime.now()
        )
        measurement_duration = timedelta(seconds=data.get("measurement_duration", 0))

        return cls(
            execution_time_seconds=data["execution_time_seconds"],
            convergence_iterations=data["convergence_iterations"],
            memory_usage_mb=data["memory_usage_mb"],
            cpu_utilization_percent=data["cpu_utilization_percent"],
            accuracy=data["accuracy"],
            precision=data.get("precision"),
            recall=data.get("recall"),
            f1_score=data.get("f1_score"),
            loss=data.get("loss"),
            convergence_speed=data["convergence_speed"],
            stability_score=data["stability_score"],
            final_convergence=data["final_convergence"],
            memory_efficiency=data["memory_efficiency"],
            cpu_efficiency=data["cpu_efficiency"],
            energy_efficiency=data.get("energy_efficiency"),
            transfer_effectiveness=data.get("transfer_effectiveness"),
            adaptation_speed=data.get("adaptation_speed"),
            generalization_score=data.get("generalization_score"),
            timestamp=timestamp,
            measurement_duration=measurement_duration,
            task_id=data.get("task_id"),
            strategy_id=data.get("strategy_id"),
            domain=domain,
            algorithm_type=algorithm_type,
        )


class MetricCollector:
    """Collects comprehensive performance metrics during strategy execution."""

    def __init__(self):
        self.logger = logging.getLogger("meta_learning.metrics")
        self._active_measurements: Dict[str, Dict[str, Any]] = {}
        self._measurement_lock = Lock()

        # Resource monitoring
        self._process = psutil.Process()

        # Metric calculation functions
        self._metric_calculators: Dict[str, Callable] = {
            "memory_efficiency": self._calculate_memory_efficiency,
            "cpu_efficiency": self._calculate_cpu_efficiency,
            "convergence_speed": self._calculate_convergence_speed,
            "stability_score": self._calculate_stability_score,
        }

    def start_measurement(
        self, measurement_id: str, strategy_id: str, task_id: Optional[str] = None
    ) -> None:
        """Start collecting metrics for a strategy execution."""
        with self._measurement_lock:
            if measurement_id in self._active_measurements:
                self.logger.warning(
                    f"Measurement {measurement_id} already active, overwriting"
                )

            # Get initial resource usage
            memory_info = self._process.memory_info()
            cpu_percent = self._process.cpu_percent()

            self._active_measurements[measurement_id] = {
                "strategy_id": strategy_id,
                "task_id": task_id,
                "start_time": time.time(),
                "start_timestamp": datetime.now(),
                "initial_memory_mb": memory_info.rss / (1024 * 1024),
                "initial_cpu_percent": cpu_percent,
                "performance_samples": [],
                "convergence_history": [],
                "resource_samples": [],
            }

            self.logger.debug(
                f"Started measurement {measurement_id} for strategy {strategy_id}"
            )

    def record_performance_sample(
        self,
        measurement_id: str,
        accuracy: float,
        loss: Optional[float] = None,
        iteration: int = 0,
        additional_metrics: Optional[Dict[str, float]] = None,
    ) -> None:
        """Record a performance sample during execution."""
        with self._measurement_lock:
            if measurement_id not in self._active_measurements:
                self.logger.error(f"No active measurement {measurement_id}")
                return

            measurement = self._active_measurements[measurement_id]

            sample = {
                "timestamp": time.time(),
                "iteration": iteration,
                "accuracy": accuracy,
                "loss": loss,
                **(additional_metrics or {}),
            }

            measurement["performance_samples"].append(sample)
            measurement["convergence_history"].append((iteration, accuracy))

            # Record resource usage
            memory_info = self._process.memory_info()
            cpu_percent = self._process.cpu_percent()

            resource_sample = {
                "timestamp": time.time(),
                "memory_mb": memory_info.rss / (1024 * 1024),
                "cpu_percent": cpu_percent,
            }

            measurement["resource_samples"].append(resource_sample)

    def end_measurement(
        self,
        measurement_id: str,
        final_accuracy: float,
        convergence_iterations: int,
        converged: bool = True,
        additional_metrics: Optional[Dict[str, Any]] = None,
    ) -> PerformanceMetrics:
        """End measurement and calculate comprehensive metrics."""
        with self._measurement_lock:
            if measurement_id not in self._active_measurements:
                raise ValueError(f"No active measurement {measurement_id}")

            measurement = self._active_measurements[measurement_id]
            end_time = time.time()
            end_timestamp = datetime.now()

            # Calculate basic metrics
            execution_time = end_time - measurement["start_time"]
            if execution_time <= 0:
                execution_time = 0.001
            measurement_duration = end_timestamp - measurement["start_timestamp"]
            if measurement_duration.total_seconds() <= 0:
                measurement_duration = timedelta(milliseconds=1)

            # Calculate resource usage
            if measurement["resource_samples"]:
                avg_memory = np.mean(
                    [s["memory_mb"] for s in measurement["resource_samples"]]
                )
                max_memory = max(
                    [s["memory_mb"] for s in measurement["resource_samples"]]
                )
                avg_cpu = np.mean(
                    [s["cpu_percent"] for s in measurement["resource_samples"]]
                )
            else:
                avg_memory = measurement["initial_memory_mb"]
                max_memory = measurement["initial_memory_mb"]
                avg_cpu = measurement["initial_cpu_percent"]

            if max_memory <= 0:
                max_memory = max(avg_memory, 0.1)

            # Normalize CPU percent to a 0-100 scale.
            avg_cpu = max(0.0, min(float(avg_cpu), 100.0))

            # Calculate derived metrics
            convergence_speed = self._calculate_convergence_speed(
                measurement["convergence_history"], execution_time
            )

            stability_score = self._calculate_stability_score(
                measurement["performance_samples"]
            )

            memory_efficiency = self._calculate_memory_efficiency(
                final_accuracy, max_memory
            )

            cpu_efficiency = self._calculate_cpu_efficiency(
                final_accuracy, execution_time
            )

            # Extract additional metrics from samples
            precision = None
            recall = None
            f1_score = None
            loss = None

            if measurement["performance_samples"]:
                last_sample = measurement["performance_samples"][-1]
                precision = last_sample.get("precision")
                recall = last_sample.get("recall")
                f1_score = last_sample.get("f1_score")
                loss = last_sample.get("loss")

            # Create comprehensive metrics object
            metrics = PerformanceMetrics(
                execution_time_seconds=execution_time,
                convergence_iterations=convergence_iterations,
                memory_usage_mb=max_memory,
                cpu_utilization_percent=avg_cpu,
                accuracy=final_accuracy,
                precision=precision,
                recall=recall,
                f1_score=f1_score,
                loss=loss,
                convergence_speed=convergence_speed,
                stability_score=stability_score,
                final_convergence=converged,
                memory_efficiency=memory_efficiency,
                cpu_efficiency=cpu_efficiency,
                timestamp=end_timestamp,
                measurement_duration=measurement_duration,
                task_id=measurement["task_id"],
                strategy_id=measurement["strategy_id"],
            )

            # Add additional metrics if provided (store them separately if needed)
            if additional_metrics:
                # For now, we'll just log them since PerformanceMetrics doesn't support arbitrary fields
                self.logger.debug(
                    f"Additional metrics for {measurement_id}: {additional_metrics}"
                )

            # Clean up
            del self._active_measurements[measurement_id]

            self.logger.info(
                f"Completed measurement {measurement_id}: "
                f"accuracy={final_accuracy:.3f}, time={execution_time:.2f}s"
            )

            return metrics

    def _calculate_convergence_speed(
        self, convergence_history: List[tuple], total_time: float
    ) -> float:
        """Calculate convergence speed (improvement per second)."""
        if len(convergence_history) < 2:
            return 0.0

        # Calculate rate of accuracy improvement
        initial_accuracy = convergence_history[0][1]
        final_accuracy = convergence_history[-1][1]

        accuracy_improvement = final_accuracy - initial_accuracy
        return max(0.0, accuracy_improvement / total_time)

    def _calculate_stability_score(self, performance_samples: List[Dict]) -> float:
        """Calculate stability score (1 - coefficient of variation)."""
        if len(performance_samples) < 2:
            return 1.0

        accuracies = [sample["accuracy"] for sample in performance_samples]
        mean_accuracy = np.mean(accuracies)

        if mean_accuracy == 0:
            return 0.0

        std_accuracy = np.std(accuracies)
        coefficient_of_variation = std_accuracy / mean_accuracy

        # Return stability score (higher is more stable)
        return max(0.0, 1.0 - coefficient_of_variation)

    def _calculate_memory_efficiency(self, accuracy: float, memory_mb: float) -> float:
        """Calculate memory efficiency (accuracy per MB)."""
        if memory_mb == 0:
            return 0.0
        return accuracy / memory_mb

    def _calculate_cpu_efficiency(self, accuracy: float, cpu_time: float) -> float:
        """Calculate CPU efficiency (accuracy per CPU second)."""
        if cpu_time == 0:
            return 0.0
        return accuracy / cpu_time

    def get_active_measurements(self) -> List[str]:
        """Get list of currently active measurement IDs."""
        with self._measurement_lock:
            return list(self._active_measurements.keys())

    def cancel_measurement(self, measurement_id: str) -> None:
        """Cancel an active measurement."""
        with self._measurement_lock:
            if measurement_id in self._active_measurements:
                del self._active_measurements[measurement_id]
                self.logger.info(f"Cancelled measurement {measurement_id}")
