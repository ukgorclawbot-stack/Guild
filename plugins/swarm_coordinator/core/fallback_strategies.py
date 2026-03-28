"""
Swarm Coordinator Fallback Strategies - Error Recovery

Implements recovery strategies for Swarm Coordinator operations:
- No orchestrator status when mesh is unavailable
- Degraded mode status when orchestrator is missing
- Validation failed response on validation errors
- Workflow not found response on lookup failures
- Chain lookup failed response on attribute errors
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable, List
import logging

logger = logging.getLogger(__name__)


class SwarmCoordinatorFallbacks:
    """Fallback strategies for Swarm Coordinator operations."""

    # Fallback registry: error type -> fallback function
    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "mesh_unavailable": lambda ctx: get_no_orchestrator_status(),
        "orchestrator_missing": lambda ctx: get_degraded_mode_status(),
        "validation_error": lambda ctx: get_validation_failed_response(ctx),
        "lookup_failed": lambda ctx: get_workflow_not_found(ctx),
        "attribute_error": lambda ctx: get_chain_lookup_failed(),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return SwarmCoordinatorFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in SwarmCoordinatorFallbacks.FALLBACK_MAP


def get_no_orchestrator_status() -> Dict[str, Any]:
    """
    Return no orchestrator status when mesh is unavailable.

    Used when service mesh cannot be reached or is offline.
    Represents unavailable orchestrator state.
    """
    logger.error("Service mesh unavailable - no orchestrator available")
    return {
        "status": "no_orchestrator",
        "orchestrator_available": False,
        "orchestrator": None,
        "error": "mesh_unavailable",
        "message": "Service mesh unreachable",
        "degraded": False,
        "operational": False,
    }


def get_degraded_mode_status() -> Dict[str, Any]:
    """
    Return degraded mode status when orchestrator is missing.

    Used when orchestrator instance cannot be located or initialized.
    Represents degraded but partially operational state.
    """
    logger.warning("Orchestrator missing - operating in degraded mode")
    return {
        "status": "degraded",
        "orchestrator_available": False,
        "orchestrator": None,
        "error": "orchestrator_missing",
        "message": "Orchestrator not found - degraded mode",
        "degraded": True,
        "operational": True,
    }


def get_validation_failed_response(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return validation failed response on validation errors.

    Used when workflow or configuration validation fails.
    Returns details about validation error.
    """
    validation_errors = context.get("validation_errors", [])

    logger.warning(f"Validation error - {len(validation_errors)} validation issues")

    return {
        "success": False,
        "status": "validation_failed",
        "error": "validation_error",
        "validation_errors": validation_errors,
        "message": "Validation failed",
        "valid": False,
    }


def get_workflow_not_found(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return workflow not found response on lookup failures.

    Used when workflow cannot be found by name or ID.
    Represents not found state.
    """
    workflow_id = context.get("workflow_id", "unknown")

    logger.warning(f"Workflow not found - lookup failed for: {workflow_id}")

    return {
        "found": False,
        "workflow_id": workflow_id,
        "workflow": None,
        "error": "lookup_failed",
        "message": f"Workflow '{workflow_id}' not found",
    }


def get_chain_lookup_failed() -> Dict[str, Any]:
    """
    Return chain lookup failed response on attribute errors.

    Used when required chain attributes cannot be accessed.
    Represents attribute access failure.
    """
    logger.error("Chain lookup failed - attribute access error")

    return {
        "status": "chain_lookup_failed",
        "error": "attribute_error",
        "chain": None,
        "message": "Could not access required chain attributes",
    }


def safe_create_workflow_default(workflow_name: str) -> Dict[str, Any]:
    """
    Safe default for create_workflow operation.

    Used when workflow cannot be created.
    """
    return {
        "success": False,
        "workflow_name": workflow_name,
        "workflow_id": None,
        "error": "creation_failed",
    }


def safe_execute_workflow_default(workflow_id: str) -> Dict[str, Any]:
    """
    Safe default for execute_workflow operation.

    Used when workflow execution cannot be attempted.
    """
    return {
        "success": False,
        "workflow_id": workflow_id,
        "execution_id": None,
        "error": "execution_failed",
    }


def safe_list_workflows_default() -> Dict[str, Any]:
    """
    Safe default for list_workflows operation.

    Used when workflows cannot be listed.
    """
    return {
        "workflows": [],
        "count": 0,
        "error": "list_failed",
    }


def safe_health_check_default() -> Dict[str, Any]:
    """
    Safe default for health check operation.

    Used when coordinator health cannot be determined.
    """
    return {
        "healthy": False,
        "status": "unknown",
        "error": "health_check_failed",
    }


def safe_get_orchestrator_default() -> Dict[str, Any]:
    """
    Safe default for get_orchestrator operation.

    Used when orchestrator cannot be retrieved.
    """
    return {
        "orchestrator": None,
        "available": False,
        "error": "orchestrator_unavailable",
    }
