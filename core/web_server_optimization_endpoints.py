"""
Optimization-specific API endpoints for the AAS Dashboard.

This module provides REST API endpoints for accessing optimization infrastructure
data including performance metrics, configuration management, and diagnostic information.
"""

from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import json
from pathlib import Path

# Import optimization infrastructure
from core.optimization import performance_monitor, config_manager, diagnostic_logger

router = APIRouter(prefix="/api/optimization", tags=["Optimization"])


@router.get("/metrics/current")
async def get_current_metrics():
    """Get current performance metrics for all monitored components."""
    try:
        metrics_data = {}

        # Get metrics for all registered components
        for component_id in performance_monitor.components.keys():
            latest_metrics = performance_monitor.get_latest_metrics(component_id)
            if latest_metrics:
                metrics_data[component_id] = {
                    "timestamp": latest_metrics.timestamp.isoformat(),
                    "cpu_usage": latest_metrics.cpu_usage,
                    "memory_usage": latest_metrics.memory_usage,
                    "network_latency": latest_metrics.network_latency,
                    "throughput": latest_metrics.throughput,
                    "error_rate": latest_metrics.error_rate,
                    "cache_hit_rate": latest_metrics.cache_hit_rate,
                    "custom_metrics": latest_metrics.custom_metrics,
                }

        return {
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metrics": metrics_data,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get current metrics: {str(e)}"
        )


@router.get("/metrics/history/{component_id}")
async def get_metrics_history(component_id: str, hours: int = 1):
    """Get historical metrics for a specific component."""
    try:
        history = performance_monitor.get_metrics_history(component_id, hours=hours)

        return {
            "success": True,
            "component_id": component_id,
            "hours": hours,
            "metrics": [
                {
                    "timestamp": m.timestamp.isoformat(),
                    "cpu_usage": m.cpu_usage,
                    "memory_usage": m.memory_usage,
                    "network_latency": m.network_latency,
                    "throughput": m.throughput,
                    "error_rate": m.error_rate,
                    "cache_hit_rate": m.cache_hit_rate,
                    "custom_metrics": m.custom_metrics,
                }
                for m in history
            ],
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get metrics history: {str(e)}"
        )


@router.get("/status")
async def get_optimization_status():
    """Get overall optimization system status and health."""
    try:
        # Get system status
        is_monitoring = performance_monitor.is_monitoring
        registered_components = list(performance_monitor.components.keys())

        # Get configuration status
        config = config_manager.get_current_config()

        # Get recent diagnostic events
        recent_events = diagnostic_logger.get_recent_events(limit=10)

        return {
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "monitoring": {
                "active": is_monitoring,
                "components": registered_components,
                "collection_interval": performance_monitor.collection_interval,
            },
            "configuration": {
                "loaded": config is not None,
                "communication_protocol": (
                    config.communication_protocols[0].protocol_type
                    if config and config.communication_protocols
                    else None
                ),
                "cache_enabled": (
                    len(config.cache_configurations) > 0 if config else False
                ),
                "batch_processing_enabled": (
                    config.batch_processing_config.enabled if config else False
                ),
            },
            "recent_events": [
                {
                    "timestamp": event.timestamp.isoformat(),
                    "level": event.level,
                    "component": event.component,
                    "message": event.message,
                    "metadata": event.context,
                }
                for event in recent_events
            ],
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get optimization status: {str(e)}"
        )


@router.get("/improvements")
async def get_optimization_improvements():
    """Get performance improvements achieved through optimization."""
    try:
        improvements = {}

        # Get baseline comparisons for each component
        for component_id in performance_monitor.components.keys():
            baseline = performance_monitor.baselines.get(component_id)
            latest = performance_monitor.get_latest_metrics(component_id)

            if baseline and latest:
                improvements[component_id] = {
                    "baseline_established": baseline.get("established_at"),
                    "sample_count": baseline.get("sample_count", 0),
                    "improvements": {
                        "cpu_usage": {
                            "baseline": baseline.get("cpu_usage", 0),
                            "current": latest.cpu_usage,
                            "improvement_percent": (
                                (baseline.get("cpu_usage", 0) - latest.cpu_usage)
                                / baseline.get("cpu_usage", 1)
                            )
                            * 100,
                        },
                        "memory_usage": {
                            "baseline": baseline.get("memory_usage", 0),
                            "current": latest.memory_usage,
                            "improvement_percent": (
                                (baseline.get("memory_usage", 0) - latest.memory_usage)
                                / baseline.get("memory_usage", 1)
                            )
                            * 100,
                        },
                        "network_latency": {
                            "baseline": baseline.get("network_latency", 0),
                            "current": latest.network_latency,
                            "improvement_percent": (
                                (
                                    baseline.get("network_latency", 0)
                                    - latest.network_latency
                                )
                                / baseline.get("network_latency", 1)
                            )
                            * 100,
                        },
                        "throughput": {
                            "baseline": baseline.get("throughput", 0),
                            "current": latest.throughput,
                            "improvement_percent": (
                                (latest.throughput - baseline.get("throughput", 0))
                                / baseline.get("throughput", 1)
                            )
                            * 100,
                        },
                    },
                }

        return {
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "improvements": improvements,
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get optimization improvements: {str(e)}"
        )


@router.get("/config")
async def get_optimization_config():
    """Get current optimization configuration."""
    try:
        config = config_manager.get_current_config()

        if not config:
            return {"success": False, "message": "No optimization configuration loaded"}

        return {
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "config": {
                "communication": {
                    "protocols": [
                        {
                            "protocol_type": proto.protocol_type,
                            "endpoint": proto.endpoint,
                            "serialization": proto.serialization,
                            "compression": proto.compression,
                            "encryption": proto.encryption,
                            "connection_pool_size": proto.connection_pool_size,
                        }
                        for proto in config.communication_protocols
                    ]
                },
                "cache": {
                    "configurations": [
                        {
                            "cache_type": cache.cache_type,
                            "ttl_seconds": cache.ttl_seconds,
                            "max_size_mb": cache.max_size_mb,
                            "eviction_policy": cache.eviction_policy,
                            "compression_enabled": cache.compression_enabled,
                            "predictive_loading": cache.predictive_loading,
                        }
                        for cache in config.cache_configurations
                    ]
                },
                "batch_processing": {
                    "enabled": config.batch_processing_config.enabled,
                    "max_batch_size": config.batch_processing_config.max_batch_size,
                    "timeout_seconds": config.batch_processing_config.timeout_seconds,
                    "similarity_threshold": config.batch_processing_config.similarity_threshold,
                },
                "scaling": {
                    "policies": [
                        {
                            "metric_name": policy.metric_name,
                            "scale_up_threshold": policy.scale_up_threshold,
                            "scale_down_threshold": policy.scale_down_threshold,
                            "min_instances": policy.min_instances,
                            "max_instances": policy.max_instances,
                            "cooldown_seconds": policy.cooldown_seconds,
                        }
                        for policy in config.scaling_policies
                    ]
                },
                "monitoring": {
                    "collection_interval_seconds": config.monitoring_config.collection_interval_seconds,
                    "retention_days": config.monitoring_config.retention_days,
                    "alert_thresholds": config.monitoring_config.alert_thresholds,
                    "enabled_metrics": config.monitoring_config.enabled_metrics,
                },
            },
        }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get optimization config: {str(e)}"
        )


@router.post("/config/update")
async def update_optimization_config(config_updates: Dict[str, Any]):
    """Update optimization configuration with hot reloading."""
    try:
        # Update configuration
        success = config_manager.update_config(config_updates)

        if success:
            # Log the configuration change
            diagnostic_logger.log_event(
                level="INFO",
                component="dashboard",
                message=f"Configuration updated via dashboard",
                metadata={"updates": config_updates},
            )

            return {
                "success": True,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message": "Configuration updated successfully",
            }
        else:
            return {"success": False, "message": "Failed to update configuration"}
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to update config: {str(e)}"
        )


@router.get("/diagnostics")
async def get_optimization_diagnostics():
    """Get comprehensive optimization system diagnostics."""
    try:
        # Get system diagnostics
        diagnostics = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "performance_monitor": {
                "status": "active" if performance_monitor.is_monitoring else "inactive",
                "components_registered": len(performance_monitor.components),
                "metrics_collected": sum(
                    len(history)
                    for history in performance_monitor.metrics_history.values()
                ),
                "collection_interval": performance_monitor.collection_interval,
                "storage_path": str(performance_monitor.storage_path),
            },
            "config_manager": {
                "config_loaded": config_manager.get_current_config() is not None,
                "config_file": str(config_manager.config_file),
                "last_reload": (
                    config_manager.last_reload_time.isoformat()
                    if config_manager.last_reload_time
                    else None
                ),
                "hot_reload_enabled": config_manager.hot_reload_enabled,
            },
            "diagnostic_logger": {
                "events_logged": len(diagnostic_logger.events),
                "log_directory": str(diagnostic_logger.log_dir),
                "log_level": diagnostic_logger.log_level,
            },
        }

        return {"success": True, "diagnostics": diagnostics}
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get diagnostics: {str(e)}"
        )


@router.post("/monitoring/start")
async def start_monitoring():
    """Start performance monitoring."""
    try:
        if not performance_monitor.is_monitoring:
            performance_monitor.start_monitoring()

            diagnostic_logger.log_event(
                level="INFO",
                component="dashboard",
                message="Performance monitoring started via dashboard",
            )

            return {"success": True, "message": "Performance monitoring started"}
        else:
            return {"success": True, "message": "Performance monitoring already active"}
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to start monitoring: {str(e)}"
        )


@router.post("/monitoring/stop")
async def stop_monitoring():
    """Stop performance monitoring."""
    try:
        if performance_monitor.is_monitoring:
            performance_monitor.stop_monitoring()

            diagnostic_logger.log_event(
                level="INFO",
                component="dashboard",
                message="Performance monitoring stopped via dashboard",
            )

            return {"success": True, "message": "Performance monitoring stopped"}
        else:
            return {
                "success": True,
                "message": "Performance monitoring already inactive",
            }
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to stop monitoring: {str(e)}"
        )
