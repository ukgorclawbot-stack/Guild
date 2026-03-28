# Phase 4 Incident Lifecycle Management

from typing import Dict, Optional, List
from kernel.autonomy.models import Incident
from kernel.autonomy.constants import IncidentState
from kernel.autonomy.exceptions import IncidentError


class IncidentManager:
    """Manages incident lifecycle and state tracking"""

    def __init__(self):
        """Initialize incident manager"""
        self._incidents: Dict[str, Incident] = {}
        self._total_created = 0

    def create_incident(
        self, incident_type: str, context: Optional[Dict] = None
    ) -> Incident:
        """Create new incident

        Args:
            incident_type: Type of incident
            context: Optional context data

        Returns:
            Created Incident instance
        """
        incident = Incident(type=incident_type, context=context or {})
        self._incidents[incident.id] = incident
        self._total_created += 1
        return incident

    def get_incident(self, incident_id: str) -> Incident:
        """Get incident by ID

        Args:
            incident_id: Incident ID

        Returns:
            Incident instance

        Raises:
            IncidentError: If incident not found
        """
        if incident_id not in self._incidents:
            raise IncidentError(f"Incident {incident_id} not found")
        return self._incidents[incident_id]

    def list_incidents(self, state: Optional[IncidentState] = None) -> List[Incident]:
        """List incidents, optionally filtered by state

        Args:
            state: Optional state filter

        Returns:
            List of Incidents
        """
        if state is None:
            return list(self._incidents.values())
        return [i for i in self._incidents.values() if i.state == state]

    def get_stats(self) -> Dict:
        """Get incident manager statistics

        Returns:
            Dictionary of statistics
        """
        return {
            "total_created": self._total_created,
            "total_tracked": len(self._incidents),
            "created": len(self.list_incidents(IncidentState.CREATED)),
            "investigating": len(self.list_incidents(IncidentState.INVESTIGATING)),
            "executing": len(self.list_incidents(IncidentState.EXECUTING)),
            "resolved": len(self.list_incidents(IncidentState.RESOLVED)),
            "failed": len(self.list_incidents(IncidentState.FAILED)),
        }
