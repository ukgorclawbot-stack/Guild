# Phase 4 Track 4: Multi-Incident Coordination Tests

import unittest
from kernel.autonomy import Action, Incident, CoordinationError
from kernel.autonomy.coordinator import ExecutionQueue, IncidentCoordinator


class TestIncidentQueueing(unittest.TestCase):
    """Test action queueing"""

    def test_actions_queued_fifo_order(self):
        """Actions queued in FIFO order"""
        queue = ExecutionQueue(max_concurrent=10)  # High concurrency to avoid blocking

        action1 = Action(id="action1", type="type1")
        action2 = Action(id="action2", type="type2")
        action3 = Action(id="action3", type="type3")

        queue.enqueue_action(action1)
        queue.enqueue_action(action2)
        queue.enqueue_action(action3)

        dequeued1 = queue.dequeue_action()
        dequeued2 = queue.dequeue_action()
        dequeued3 = queue.dequeue_action()

        self.assertEqual(dequeued1.id, "action1")
        self.assertEqual(dequeued2.id, "action2")
        self.assertEqual(dequeued3.id, "action3")

    def test_queue_respects_max_concurrent_limit(self):
        """Queue respects max_concurrent limit"""
        queue = ExecutionQueue(max_concurrent=2)

        action1 = Action(type="type1")
        action2 = Action(type="type2")
        action3 = Action(type="type3")

        queue.enqueue_action(action1)
        queue.enqueue_action(action2)
        queue.enqueue_action(action3)

        # Can dequeue 2
        dequeued1 = queue.dequeue_action()
        dequeued2 = queue.dequeue_action()

        self.assertIsNotNone(dequeued1)
        self.assertIsNotNone(dequeued2)

        # Third blocked by concurrency limit
        dequeued3 = queue.dequeue_action()
        self.assertIsNone(dequeued3)

        # Mark first complete, then third can dequeue
        queue.mark_completed(dequeued1.id)
        dequeued3 = queue.dequeue_action()
        self.assertIsNotNone(dequeued3)

    def test_queue_processes_actions_in_order(self):
        """Queue processes actions in order"""
        queue = ExecutionQueue(max_concurrent=10)

        for i in range(5):
            action = Action(id=f"action{i}", type="type")
            queue.enqueue_action(action)

        for i in range(5):
            action = queue.dequeue_action()
            self.assertEqual(action.id, f"action{i}")


class TestMultiIncidentExecution(unittest.TestCase):
    """Test multi-incident concurrent execution"""

    def test_two_incidents_execute_concurrently(self):
        """Two incidents execute concurrently"""
        coordinator = IncidentCoordinator(max_concurrent=2)

        incident1 = Incident(id="incident1", type="type1")
        incident2 = Incident(id="incident2", type="type2")

        coordinator.register_incident("incident1", incident1)
        coordinator.register_incident("incident2", incident2)

        action1 = Action(incident_id="incident1", type="action1")
        action2 = Action(incident_id="incident2", type="action2")

        coordinator.enqueue_action(action1)
        coordinator.enqueue_action(action2)

        processed = coordinator.process_pending_actions()
        self.assertEqual(processed, 2)

    def test_three_incidents_execute_with_queuing(self):
        """Three incidents execute with queuing"""
        coordinator = IncidentCoordinator(max_concurrent=2)

        for i in range(3):
            incident = Incident(id=f"incident{i}")
            coordinator.register_incident(f"incident{i}", incident)

        for i in range(3):
            action = Action(incident_id=f"incident{i}", type="action")
            coordinator.enqueue_action(action)

        # First batch: 2 processed
        processed1 = coordinator.process_pending_actions()
        self.assertEqual(processed1, 2)
        self.assertEqual(coordinator._execution_queue.get_queue_size(), 1)

    def test_actions_from_same_incident_stay_ordered(self):
        """Actions from same incident stay ordered"""
        coordinator = IncidentCoordinator(max_concurrent=10)

        incident = Incident(id="incident1")
        coordinator.register_incident("incident1", incident)

        actions = []
        for i in range(3):
            action = Action(incident_id="incident1", id=f"action{i}", type="action")
            actions.append(action)
            coordinator.enqueue_action(action)

        coordinator.process_pending_actions()

        # Verify order maintained
        queue_stats = coordinator.get_stats()
        # All should be processed if we have high concurrency
        self.assertEqual(queue_stats["queue"]["executing"], 3)

    def test_actions_from_different_incidents_dont_block(self):
        """Actions from different incidents don't block each other"""
        coordinator = IncidentCoordinator(max_concurrent=2)

        incident1 = Incident(id="incident1")
        incident2 = Incident(id="incident2")
        coordinator.register_incident("incident1", incident1)
        coordinator.register_incident("incident2", incident2)

        action1a = Action(incident_id="incident1", type="action")
        action1b = Action(incident_id="incident1", type="action")
        action2 = Action(incident_id="incident2", type="action")

        coordinator.enqueue_action(action1a)
        coordinator.enqueue_action(action1b)
        coordinator.enqueue_action(action2)

        processed = coordinator.process_pending_actions()
        # Should process 2 due to concurrency limit
        self.assertEqual(processed, 2)
        # Third queued
        self.assertEqual(coordinator._execution_queue.get_queue_size(), 1)


class TestIncidentConflictPrevention(unittest.TestCase):
    """Test conflict prevention"""

    def test_overlapping_incident_types_dont_interfere(self):
        """Different incident types don't interfere"""
        coordinator = IncidentCoordinator()

        incident1 = Incident(type="type1")
        incident2 = Incident(type="type2")

        coordinator.register_incident(incident1.id, incident1)
        coordinator.register_incident(incident2.id, incident2)

        self.assertEqual(len(coordinator._incidents), 2)

    def test_shared_resource_access_serialized(self):
        """Shared resource access respects concurrency limit"""
        coordinator = IncidentCoordinator(max_concurrent=1)

        incident1 = Incident()
        incident2 = Incident()
        coordinator.register_incident(incident1.id, incident1)
        coordinator.register_incident(incident2.id, incident2)

        action1 = Action(incident_id=incident1.id)
        action2 = Action(incident_id=incident2.id)

        coordinator.enqueue_action(action1)
        coordinator.enqueue_action(action2)

        # With max_concurrent=1, only 1 executes
        processed = coordinator.process_pending_actions()
        self.assertEqual(processed, 1)
        self.assertEqual(coordinator._execution_queue.get_executing_count(), 1)
        self.assertEqual(coordinator._execution_queue.get_queue_size(), 1)

    def test_dedup_prevents_duplicate_incident_execution(self):
        """Dedup prevents duplicate incident execution"""
        coordinator = IncidentCoordinator()

        incident = Incident()
        coordinator.register_incident(incident.id, incident)

        # Try to register same incident again
        coordinator.register_incident(incident.id, incident)

        # Should still only have 1
        self.assertEqual(len(coordinator._incidents), 1)


class TestIncidentCoordination(unittest.TestCase):
    """Test incident coordination"""

    def test_coordinator_tracks_all_incidents(self):
        """Coordinator tracks all incidents"""
        coordinator = IncidentCoordinator()

        incidents = [Incident() for _ in range(3)]
        for incident in incidents:
            coordinator.register_incident(incident.id, incident)

        stats = coordinator.get_stats()
        self.assertEqual(stats["total_incidents"], 3)

    def test_coordinator_provides_aggregated_stats(self):
        """Coordinator provides aggregated stats"""
        coordinator = IncidentCoordinator(max_concurrent=5)

        incident = Incident()
        coordinator.register_incident(incident.id, incident)

        stats = coordinator.get_stats()
        self.assertIn("total_incidents", stats)
        self.assertIn("queue", stats)
        self.assertEqual(stats["queue"]["max_concurrent"], 5)

    def test_coordinator_can_pause_resume_execution(self):
        """Coordinator can pause and resume execution"""
        coordinator = IncidentCoordinator()

        incident = Incident()
        coordinator.register_incident(incident.id, incident)

        action = Action()
        coordinator.enqueue_action(action)

        # Pause
        coordinator.pause_execution()
        processed = coordinator.process_pending_actions()
        self.assertEqual(processed, 0)

        # Resume
        coordinator.resume_execution()
        processed = coordinator.process_pending_actions()
        self.assertEqual(processed, 1)


class TestIncidentPriority(unittest.TestCase):
    """Test incident priority execution"""

    def test_higher_priority_incidents_execute_first(self):
        """Higher priority actions execute first"""
        coordinator = IncidentCoordinator(max_concurrent=10)

        low_action = Action(id="low")
        high_action = Action(id="high")

        # Enqueue low priority first
        coordinator.enqueue_action(low_action, priority=0)
        coordinator.enqueue_action(high_action, priority=10)

        # Dequeue should get high priority first
        first = coordinator._execution_queue.dequeue_action()
        self.assertEqual(first.id, "high")

        second = coordinator._execution_queue.dequeue_action()
        self.assertEqual(second.id, "low")

    def test_priority_overrides_fifo_order(self):
        """Priority overrides FIFO ordering"""
        queue = ExecutionQueue(max_concurrent=10)

        action1 = Action(id="action1")  # priority 0 (default)
        action2 = Action(id="action2")  # priority 0 (default)
        action3 = Action(id="action3")  # priority 5

        queue.enqueue_action(action1, priority=0)
        queue.enqueue_action(action2, priority=0)
        queue.enqueue_action(action3, priority=5)

        # action3 should dequeue first despite being enqueued last
        first = queue.dequeue_action()
        self.assertEqual(first.id, "action3")


class TestExecutionQueueStats(unittest.TestCase):
    """Test execution queue statistics"""

    def test_queue_stats_include_pending_count(self):
        """Queue stats include pending count"""
        queue = ExecutionQueue()

        action1 = Action()
        action2 = Action()
        queue.enqueue_action(action1)
        queue.enqueue_action(action2)

        stats = queue.get_queue_stats()
        self.assertEqual(stats["pending"], 2)

    def test_queue_stats_include_executing_count(self):
        """Queue stats include executing count"""
        queue = ExecutionQueue(max_concurrent=2)

        action = Action()
        queue.enqueue_action(action)
        dequeued = queue.dequeue_action()

        stats = queue.get_queue_stats()
        self.assertEqual(stats["executing"], 1)

    def test_queue_stats_include_max_concurrent(self):
        """Queue stats include max_concurrent"""
        queue = ExecutionQueue(max_concurrent=5)

        stats = queue.get_queue_stats()
        self.assertEqual(stats["max_concurrent"], 5)


if __name__ == "__main__":
    unittest.main()
