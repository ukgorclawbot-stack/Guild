# Phase 4 Autonomy Exceptions


class AutonomyError(Exception):
    """Base exception for autonomy system"""

    pass


class EngineError(AutonomyError):
    """Engine-related errors"""

    pass


class IncidentError(AutonomyError):
    """Incident-related errors"""

    pass


class ActionError(AutonomyError):
    """Action-related errors"""

    pass


class CoordinationError(AutonomyError):
    """Coordination-related errors"""

    pass


class StateError(AutonomyError):
    """Invalid state transition"""

    pass


class ExecutionError(AutonomyError):
    """Action execution error"""

    pass
