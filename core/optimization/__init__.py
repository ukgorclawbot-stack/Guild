"""
AAS Optimization Infrastructure Package.

This package provides the foundational infrastructure for the AAS system
efficiency optimization initiative, including performance monitoring,
configuration management, and diagnostic logging.
"""

from .performance_monitor import (
    PerformanceMonitor,
    PerformanceMetrics,
    performance_monitor,
)
from .config_manager import (
    OptimizationConfigManager,
    OptimizationConfiguration,
    CacheConfiguration,
    CommunicationProtocol,
    BatchProcessingConfig,
    ScalingPolicy,
    MonitoringConfiguration,
    config_manager,
)
from .diagnostic_logger import (
    OptimizationDiagnosticLogger,
    DiagnosticEvent,
    diagnostic_logger,
)
from .intelligence_cache import (
    UnifiedIntelligenceCache,
    CacheEntry,
    CacheStats,
    AdaptiveTTLManager,
    PredictiveCacheManager,
    MemoryManager,
    intelligence_cache,
)
from .plugin_consolidation import (
    PluginConsolidationManager,
    PluginMetadata,
    PluginCapability,
    ConsolidationRecommendation,
    PluginAnalyzer,
    ConsolidationEngine,
    plugin_consolidation_manager,
)
from .llm_backend_manager import (
    DynamicLLMBackendManager,
    BackendConfiguration,
    BackendInstance,
    BackendState,
    BackendMetrics,
    MemoryMonitor,
    BackendLoader,
    UsagePredictor,
    llm_backend_manager,
)
from .async_orchestrator import (
    AsyncTaskOrchestrator,
    TaskDefinition,
    TaskExecution,
    TaskResult,
    TaskState,
    TaskPriority,
    DependencyAnalyzer,
    RetryManager,
    ProgressTracker,
    async_orchestrator,
)
from .batch_processor import (
    BatchProcessingEngine,
    BatchOperation,
    BatchResult,
    BatchConfiguration,
    BatchExecution,
    BatchState,
    OperationType,
    SimilarityDetector,
    BatchScheduler,
    ResultDistributor,
    batch_processor,
)
from .load_balancer import LoadBalancer, LoadBalancerNode
from .auto_scaler import AutoScaler
from .alert_manager import AlertManager, AlertRule
from .migration_manager import OptimizationMigrationManager, MigrationResult
from .security_manager import OptimizationSecurityManager, SecurityReport
from .optimization_integrator import OptimizationIntegrator

__all__ = [
    # Performance monitoring
    "PerformanceMonitor",
    "PerformanceMetrics",
    "performance_monitor",
    # Configuration management
    "OptimizationConfigManager",
    "OptimizationConfiguration",
    "CacheConfiguration",
    "CommunicationProtocol",
    "BatchProcessingConfig",
    "ScalingPolicy",
    "MonitoringConfiguration",
    "config_manager",
    # Diagnostic logging
    "OptimizationDiagnosticLogger",
    "DiagnosticEvent",
    "diagnostic_logger",
    # Intelligence cache
    "UnifiedIntelligenceCache",
    "CacheEntry",
    "CacheStats",
    "AdaptiveTTLManager",
    "PredictiveCacheManager",
    "MemoryManager",
    "intelligence_cache",
    # Plugin consolidation
    "PluginConsolidationManager",
    "PluginMetadata",
    "PluginCapability",
    "ConsolidationRecommendation",
    "PluginAnalyzer",
    "ConsolidationEngine",
    "plugin_consolidation_manager",
    # LLM backend management
    "DynamicLLMBackendManager",
    "BackendConfiguration",
    "BackendInstance",
    "BackendState",
    "BackendMetrics",
    "MemoryMonitor",
    "BackendLoader",
    "UsagePredictor",
    "llm_backend_manager",
    # Async task orchestration
    "AsyncTaskOrchestrator",
    "TaskDefinition",
    "TaskExecution",
    "TaskResult",
    "TaskState",
    "TaskPriority",
    "DependencyAnalyzer",
    "RetryManager",
    "ProgressTracker",
    "async_orchestrator",
    # Batch processing
    "BatchProcessingEngine",
    "BatchOperation",
    "BatchResult",
    "BatchConfiguration",
    "BatchExecution",
    "BatchState",
    "OperationType",
    "SimilarityDetector",
    "BatchScheduler",
    "ResultDistributor",
    "batch_processor",
    # Scalability components
    "LoadBalancer",
    "LoadBalancerNode",
    "AutoScaler",
    # Monitoring + alerting
    "AlertManager",
    "AlertRule",
    # Migration + security
    "OptimizationMigrationManager",
    "MigrationResult",
    "OptimizationSecurityManager",
    "SecurityReport",
    # Integration
    "OptimizationIntegrator",
]

# Package version
__version__ = "1.0.0"
