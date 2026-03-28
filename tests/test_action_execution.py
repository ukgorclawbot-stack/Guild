# Phase 4 Track 3: Action Execution & Durability Tests

import unittest
import time
from kernel.autonomy import Action, ActionState, ActionError, ExecutionError
from kernel.autonomy.action import ActionExecutor


class TestActionCreation(unittest.TestCase):
    """Test action creation"""

    def test_create_action_with_required_fields(self):
        """Create action with required fields"""
        action = Action(
            incident_id="incident-1", type="restart_service", params={"service": "api"}
        )
        self.assertIsNotNone(action.id)
        self.assertEqual(action.incident_id, "incident-1")
        self.assertEqual(action.type, "restart_service")

    def test_action_gets_unique_id(self):
        """Each action gets unique ID"""
        action1 = Action(type="type1")
        action2 = Action(type="type2")
        self.assertNotEqual(action1.id, action2.id)

    def test_initial_state_is_pending(self):
        """Action initial state is PENDING"""
        action = Action(type="test")
        self.assertEqual(action.state, ActionState.PENDING)


class TestActionStateTransitions(unittest.TestCase):
    """Test action state machine transitions"""

    def test_pending_to_executing(self):
        """Transition PENDING → EXECUTING"""
        action = Action(type="test")
        action.start()
        self.assertEqual(action.state, ActionState.EXECUTING)

    def test_executing_to_completed(self):
        """Transition EXECUTING → COMPLETED"""
        action = Action(type="test")
        action.start()
        action.complete({"result": "success"})
        self.assertEqual(action.state, ActionState.COMPLETED)

    def test_executing_to_failed(self):
        """Transition EXECUTING → FAILED"""
        action = Action(type="test")
        action.start()
        action.fail("timeout")
        self.assertEqual(action.state, ActionState.FAILED)

    def test_failed_to_pending_via_retry(self):
        """Transition FAILED → PENDING via retry"""
        action = Action(type="test")
        action.start()
        action.fail("error")
        action.retry()
        self.assertEqual(action.state, ActionState.PENDING)


class TestActionExecution(unittest.TestCase):
    """Test action execution"""

    def test_execute_action_calls_executor_function(self):
        """Execute action calls executor function"""
        executor = ActionExecutor()

        called = [False]

        def dummy_executor(**kwargs):
            called[0] = True
            return {"status": "done"}

        action = Action(type="test", executor_fn=dummy_executor)
        result = executor.execute_action(action)

        self.assertTrue(called[0])
        self.assertEqual(result["status"], "done")

    def test_action_result_captured_on_completion(self):
        """Action result is captured on completion"""
        executor = ActionExecutor()

        def dummy_executor(**kwargs):
            return {"status": "success", "count": 42}

        action = Action(type="test", executor_fn=dummy_executor)
        executor.execute_action(action)

        self.assertEqual(action.state, ActionState.COMPLETED)
        self.assertEqual(action.result["count"], 42)

    def test_action_error_captured_on_failure(self):
        """Action error is captured on failure"""
        executor = ActionExecutor()

        def failing_executor(**kwargs):
            raise ValueError("Something went wrong")

        action = Action(type="test", executor_fn=failing_executor)

        with self.assertRaises(ExecutionError):
            executor.execute_action(action)

        self.assertEqual(action.state, ActionState.FAILED)
        self.assertIn("Something went wrong", action.error)

    def test_execution_time_tracked(self):
        """Action tracks execution time"""
        executor = ActionExecutor()

        def slow_executor(**kwargs):
            time.sleep(0.01)
            return None

        action = Action(type="test", executor_fn=slow_executor)
        executor.execute_action(action)

        duration = action.get_duration_seconds()
        self.assertGreater(duration, 0)
        self.assertGreaterEqual(duration, 0.01)

    def test_cannot_execute_non_pending_action(self):
        """Cannot execute action not in PENDING state"""
        executor = ActionExecutor()
        action = Action(type="test", executor_fn=lambda: None)
        action.start()

        with self.assertRaises(ActionError):
            executor.execute_action(action)


class TestDurabilityIntegration(unittest.TestCase):
    """Test durability integration"""

    def test_action_logged_before_execution(self):
        """Action logged to execution log before execution"""
        executor = ActionExecutor()

        def dummy_executor(**kwargs):
            # Check log exists during execution
            log = executor.get_execution_log()
            # Should have start entry
            return len(log) > 0

        action = Action(type="test", executor_fn=dummy_executor)
        result = executor.execute_action(action)
        self.assertTrue(result)

    def test_action_completion_logged(self):
        """Action completion logged"""
        executor = ActionExecutor()

        def dummy_executor(**kwargs):
            return {"status": "done"}

        action = Action(type="test", executor_fn=dummy_executor)
        executor.execute_action(action)

        log = executor.get_execution_log()
        self.assertIn(f"{action.id}:complete", log)

    def test_action_failure_logged_with_error(self):
        """Action failure logged with error"""
        executor = ActionExecutor()

        def failing_executor(**kwargs):
            raise ValueError("Test error")

        action = Action(type="test", executor_fn=failing_executor)

        try:
            executor.execute_action(action)
        except ExecutionError:
            pass

        log = executor.get_execution_log()
        self.assertIn(f"{action.id}:fail", log)

    def test_action_can_be_retried_from_log(self):
        """Action can be retried from log"""
        executor = ActionExecutor()

        call_count = [0]

        def counting_executor(**kwargs):
            call_count[0] += 1
            if call_count[0] < 2:
                raise ValueError("Fail once")
            return {"success": True}

        action = Action(type="test", executor_fn=counting_executor)

        # First execution fails
        try:
            executor.execute_action(action)
        except ExecutionError:
            pass

        self.assertEqual(action.state, ActionState.FAILED)

        # Retry succeeds
        executor.retry_action(action)
        result = executor.execute_action(action)

        self.assertEqual(action.state, ActionState.COMPLETED)
        self.assertTrue(result["success"])


class TestActionRecovery(unittest.TestCase):
    """Test action recovery and retry"""

    def test_failed_action_can_be_retried(self):
        """Failed action can be retried"""
        executor = ActionExecutor()
        action = Action(type="test", executor_fn=lambda: None)
        action.start()
        action.fail("error")

        executor.retry_action(action)
        self.assertEqual(action.state, ActionState.PENDING)
        self.assertEqual(action.retry_count, 1)

    def test_retry_respects_max_retries(self):
        """Retry respects max_retries configuration"""
        executor = ActionExecutor(max_retries=2)
        action = Action(type="test", executor_fn=lambda: None)

        # Use up retries
        action.start()
        action.fail("error")
        executor.retry_action(action)  # retry_count = 1

        action.start()
        action.fail("error")
        executor.retry_action(action)  # retry_count = 2

        action.start()
        action.fail("error")

        # Third retry should fail
        with self.assertRaises(ActionError):
            executor.retry_action(action)

    def test_exhausted_retries_prevents_further_retry(self):
        """Exhausted retries prevents further retry"""
        executor = ActionExecutor(max_retries=1)
        action = Action(type="test", executor_fn=lambda: None)

        action.start()
        action.fail("error")
        executor.retry_action(action)

        action.start()
        action.fail("error")

        with self.assertRaises(ActionError):
            executor.retry_action(action)


class TestActionExecutorStats(unittest.TestCase):
    """Test action executor statistics"""

    def test_get_stats_includes_configuration(self):
        """Stats include executor configuration"""
        executor = ActionExecutor(timeout_seconds=120, max_retries=5)
        stats = executor.get_stats()

        self.assertEqual(stats["timeout_seconds"], 120)
        self.assertEqual(stats["max_retries"], 5)

    def test_stats_track_execution_log(self):
        """Stats track execution log size"""
        executor = ActionExecutor()

        def dummy(**kwargs):
            return None

        action = Action(type="test1", executor_fn=dummy)
        executor.execute_action(action)

        stats = executor.get_stats()
        # Should have logged the action
        self.assertGreater(stats["total_executed"], 0)


if __name__ == "__main__":
    unittest.main()
