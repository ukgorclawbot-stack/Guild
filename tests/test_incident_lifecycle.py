# Phase 4 Track 2: Incident Lifecycle Management Tests

import unittest
from kernel.autonomy import Incident, IncidentState, IncidentError
from kernel.autonomy.incident import IncidentManager


class TestIncidentCreation(unittest.TestCase):
    """Test incident creation"""

    def test_create_incident_with_required_fields(self):
        """Create incident with required fields"""
        incident = Incident(type="service_down", context={"service": "api"})
        self.assertIsNotNone(incident.id)
        self.assertEqual(incident.type, "service_down")
        self.assertEqual(incident.context["service"], "api")

    def test_incident_gets_unique_id(self):
        """Each incident gets unique ID"""
        incident1 = Incident(type="type1")
        incident2 = Incident(type="type2")
        self.assertNotEqual(incident1.id, incident2.id)

    def test_initial_state_is_created(self):
        """Incident initial state is CREATED"""
        incident = Incident(type="test")
        self.assertEqual(incident.state, IncidentState.CREATED)


class TestIncidentStateTransitions(unittest.TestCase):
    """Test incident state machine transitions"""

    def test_created_to_investigating(self):
        """Transition CREATED → INVESTIGATING"""
        incident = Incident(type="test")
        incident.investigate()
        self.assertEqual(incident.state, IncidentState.INVESTIGATING)

    def test_investigating_to_executing(self):
        """Transition INVESTIGATING → EXECUTING"""
        incident = Incident(type="test")
        incident.investigate()
        incident.execute()
        self.assertEqual(incident.state, IncidentState.EXECUTING)

    def test_executing_to_resolved(self):
        """Transition EXECUTING → RESOLVED"""
        incident = Incident(type="test")
        incident.investigate()
        incident.execute()
        incident.resolve({"status": "fixed"})
        self.assertEqual(incident.state, IncidentState.RESOLVED)

    def test_executing_to_failed(self):
        """Transition EXECUTING → FAILED"""
        incident = Incident(type="test")
        incident.investigate()
        incident.execute()
        incident.fail("timeout")
        self.assertEqual(incident.state, IncidentState.FAILED)

    def test_failed_to_investigating_via_retry(self):
        """Transition FAILED → INVESTIGATING via retry"""
        incident = Incident(type="test")
        incident.investigate()
        incident.execute()
        incident.fail("timeout")
        incident.retry()
        self.assertEqual(incident.state, IncidentState.INVESTIGATING)


class TestIncidentDataTracking(unittest.TestCase):
    """Test incident data tracking"""

    def test_incident_stores_context_data(self):
        """Incident stores context data"""
        context = {"service": "api", "severity": "high"}
        incident = Incident(type="outage", context=context)
        self.assertEqual(incident.context["service"], "api")
        self.assertEqual(incident.context["severity"], "high")

    def test_incident_stores_resolution_data(self):
        """Incident stores resolution data"""
        incident = Incident(type="test")
        incident.investigate()
        incident.execute()
        resolution = {"action": "restart", "result": "success"}
        incident.resolve(resolution)
        self.assertEqual(incident.resolution["action"], "restart")
        self.assertEqual(incident.resolution["result"], "success")

    def test_incident_tracks_timestamps(self):
        """Incident tracks created and updated timestamps"""
        incident = Incident(type="test")
        created = incident.created_at
        incident.investigate()
        updated = incident.updated_at
        self.assertGreaterEqual(updated, created)

    def test_incident_computes_duration(self):
        """Incident computes duration correctly"""
        incident = Incident(type="test")
        incident.investigate()
        incident.execute()
        duration = incident.get_duration_seconds()
        self.assertGreaterEqual(duration, 0)


class TestIncidentManager(unittest.TestCase):
    """Test IncidentManager"""

    def test_manager_creates_incidents(self):
        """Manager can create incidents"""
        manager = IncidentManager()
        incident = manager.create_incident("service_down", {"service": "api"})
        self.assertEqual(incident.type, "service_down")
        self.assertEqual(incident.context["service"], "api")

    def test_manager_tracks_incident_by_id(self):
        """Manager tracks incidents by ID"""
        manager = IncidentManager()
        incident1 = manager.create_incident("type1")
        incident2 = manager.create_incident("type2")

        retrieved1 = manager.get_incident(incident1.id)
        retrieved2 = manager.get_incident(incident2.id)

        self.assertEqual(retrieved1.id, incident1.id)
        self.assertEqual(retrieved2.id, incident2.id)

    def test_manager_provides_incident_stats(self):
        """Manager provides statistics"""
        manager = IncidentManager()
        incident1 = manager.create_incident("type1")
        incident2 = manager.create_incident("type2")
        incident2.investigate()

        stats = manager.get_stats()
        self.assertEqual(stats["total_tracked"], 2)
        self.assertEqual(stats["created"], 1)
        self.assertEqual(stats["investigating"], 1)

    def test_manager_list_all_incidents(self):
        """Manager can list all incidents"""
        manager = IncidentManager()
        incident1 = manager.create_incident("type1")
        incident2 = manager.create_incident("type2")

        all_incidents = manager.list_incidents()
        self.assertEqual(len(all_incidents), 2)

    def test_manager_list_by_state(self):
        """Manager can filter incidents by state"""
        manager = IncidentManager()
        incident1 = manager.create_incident("type1")
        incident2 = manager.create_incident("type2")
        incident2.investigate()

        created = manager.list_incidents(IncidentState.CREATED)
        investigating = manager.list_incidents(IncidentState.INVESTIGATING)

        self.assertEqual(len(created), 1)
        self.assertEqual(len(investigating), 1)

    def test_manager_get_nonexistent_raises_error(self):
        """Manager raises error for missing incident"""
        manager = IncidentManager()
        with self.assertRaises(IncidentError):
            manager.get_incident("nonexistent")


class TestIncidentStateTransitionValidation(unittest.TestCase):
    """Test state transition validation"""

    def test_cannot_investigate_if_not_created(self):
        """Cannot investigate if not in CREATED state"""
        incident = Incident(type="test")
        incident.investigate()
        with self.assertRaises(ValueError):
            incident.investigate()

    def test_cannot_execute_if_not_investigating(self):
        """Cannot execute if not in INVESTIGATING state"""
        incident = Incident(type="test")
        with self.assertRaises(ValueError):
            incident.execute()

    def test_cannot_resolve_if_not_executing(self):
        """Cannot resolve if not in EXECUTING state"""
        incident = Incident(type="test")
        with self.assertRaises(ValueError):
            incident.resolve({})

    def test_cannot_fail_if_not_executing(self):
        """Cannot fail if not in correct state"""
        incident = Incident(type="test")
        with self.assertRaises(ValueError):
            incident.fail("error")

    def test_cannot_retry_if_not_failed(self):
        """Cannot retry if not in FAILED state"""
        incident = Incident(type="test")
        with self.assertRaises(ValueError):
            incident.retry()


if __name__ == "__main__":
    unittest.main()
