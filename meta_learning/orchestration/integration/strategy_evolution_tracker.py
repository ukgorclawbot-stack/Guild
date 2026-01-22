"""
Strategy Evolution Tracker

Tracks the evolution of plugin strategies over time and maintains performance history.
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from loguru import logger

from .integration_utils import PerformanceMetrics


@dataclass
class EvolutionMetrics:
    """Metrics for a strategy evolution"""
    evolution_id: str
    plugin_id: str
    generation: int
    performance_before: PerformanceMetrics
    performance_after: PerformanceMetrics
    improvement_percentage: float
    evolution_time: float
    success: bool
    timestamp: datetime
    strategy_changes: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class StrategyEvolutionTracker:
    """Tracks and analyzes strategy evolution over time"""
    
    def __init__(self):
        self.evolution_history: List[EvolutionMetrics] = []
        self.plugin_generations: Dict[str, int] = {}
        self.best_strategies: Dict[str, Dict[str, Any]] = {}
        
        logger.info("📊 StrategyEvolutionTracker initialized")
    
    def record_evolution(
        self,
        plugin_id: str,
        performance_before: PerformanceMetrics,
        performance_after: PerformanceMetrics,
        evolution_time: float,
        success: bool,
        strategy_changes: List[str],
        metadata: Optional[Dict[str, Any]] = None
    ) -> EvolutionMetrics:
        """Record a strategy evolution event"""
        # Increment generation
        generation = self.plugin_generations.get(plugin_id, 0) + 1
        self.plugin_generations[plugin_id] = generation
        
        # Calculate improvement
        from .integration_utils import calculate_improvement
        improvement = calculate_improvement(performance_before, performance_after)
        
        # Create metrics record
        metrics = EvolutionMetrics(
            evolution_id=f"{plugin_id}_gen{generation}",
            plugin_id=plugin_id,
            generation=generation,
            performance_before=performance_before,
            performance_after=performance_after,
            improvement_percentage=improvement * 100,
            evolution_time=evolution_time,
            success=success,
            timestamp=datetime.now(),
            strategy_changes=strategy_changes,
            metadata=metadata or {}
        )
        
        self.evolution_history.append(metrics)
        
        # Update best strategy if this is better
        if success and (
            plugin_id not in self.best_strategies or
            improvement > 0
        ):
            self.best_strategies[plugin_id] = {
                "generation": generation,
                "performance": performance_after,
                "improvement": improvement,
                "strategy_changes": strategy_changes,
                "timestamp": datetime.now()
            }
        
        logger.info(
            f"📝 Recorded evolution for {plugin_id}: "
            f"gen{generation}, {improvement*100:.1f}% improvement"
        )
        
        return metrics
    
    def get_plugin_history(self, plugin_id: str) -> List[EvolutionMetrics]:
        """Get evolution history for a specific plugin"""
        return [
            metrics for metrics in self.evolution_history
            if metrics.plugin_id == plugin_id
        ]
    
    def get_best_strategy(self, plugin_id: str) -> Optional[Dict[str, Any]]:
        """Get the best strategy for a plugin"""
        return self.best_strategies.get(plugin_id)
    
    def get_current_generation(self, plugin_id: str) -> int:
        """Get current generation number for a plugin"""
        return self.plugin_generations.get(plugin_id, 0)
    
    def get_evolution_summary(self, plugin_id: Optional[str] = None) -> Dict[str, Any]:
        """Get summary of evolution statistics"""
        if plugin_id:
            history = self.get_plugin_history(plugin_id)
        else:
            history = self.evolution_history
        
        if not history:
            return {
                "total_evolutions": 0,
                "successful_evolutions": 0,
                "average_improvement": 0.0
            }
        
        successful = [m for m in history if m.success]
        
        return {
            "total_evolutions": len(history),
            "successful_evolutions": len(successful),
            "success_rate": len(successful) / len(history) if history else 0.0,
            "average_improvement": (
                sum(m.improvement_percentage for m in successful) / len(successful)
                if successful else 0.0
            ),
            "total_improvement": sum(m.improvement_percentage for m in successful),
            "average_evolution_time": (
                sum(m.evolution_time for m in history) / len(history)
            ),
            "current_generation": self.plugin_generations.get(plugin_id, 0) if plugin_id else max(
                self.plugin_generations.values(), default=0
            ),
            "best_improvement": max(
                (m.improvement_percentage for m in successful),
                default=0.0
            )
        }
    
    def get_performance_trends(
        self,
        plugin_id: str,
        metric: str = "overall_score"
    ) -> List[float]:
        """Get performance trends for a plugin over time"""
        history = self.get_plugin_history(plugin_id)
        
        if metric == "overall_score":
            return [
                m.performance_after.get_overall_score()
                for m in history
            ]
        elif metric == "success_rate":
            return [
                m.performance_after.success_rate
                for m in history
            ]
        elif metric == "response_time":
            return [
                m.performance_after.avg_response_time
                for m in history
            ]
        else:
            return []
    
    def should_evolve(
        self,
        plugin_id: str,
        threshold_generations: int = 5,
        min_improvement: float = 0.05
    ) -> bool:
        """Determine if a plugin should evolve"""
        history = self.get_plugin_history(plugin_id)
        
        # Always evolve if no history
        if not history:
            return True
        
        # Check if enough generations have passed
        current_gen = self.plugin_generations.get(plugin_id, 0)
        last_evolution = max((m.generation for m in history), default=0)
        
        if current_gen - last_evolution < threshold_generations:
            return False
        
        # Check if recent performance is stagnating
        recent_history = history[-5:]  # Last 5 evolutions
        if len(recent_history) >= 2:
            recent_improvements = [
                m.improvement_percentage
                for m in recent_history
                if m.success
            ]
            
            if recent_improvements:
                avg_recent_improvement = sum(recent_improvements) / len(recent_improvements)
                if avg_recent_improvement < min_improvement * 100:
                    return True
        
        return False
    
    def clear_history(self, plugin_id: Optional[str] = None):
        """Clear evolution history"""
        if plugin_id:
            self.evolution_history = [
                m for m in self.evolution_history
                if m.plugin_id != plugin_id
            ]
            if plugin_id in self.plugin_generations:
                del self.plugin_generations[plugin_id]
            if plugin_id in self.best_strategies:
                del self.best_strategies[plugin_id]
            logger.info(f"🗑️ Cleared evolution history for {plugin_id}")
        else:
            self.evolution_history.clear()
            self.plugin_generations.clear()
            self.best_strategies.clear()
            logger.info("🗑️ Cleared all evolution history")
