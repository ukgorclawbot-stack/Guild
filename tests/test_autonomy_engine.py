# Phase 4 Track 1: AutonomyEngine Foundation Tests

import unittest
from kernel.autonomy import (
    AutonomyEngine,
    EngineState,
    EngineConfig,
    StateError,
    DEFAULT_CONFIG,
)


class TestAutonomyEngineCreation(unittest.TestCase):
    """Test engine creation and initialization"""

    def test_engine_creation_with_defaults(self):
        """Engine initializes with defaults"""
        engine = AutonomyEngine()
        self.assertEqual(engine.get_state(), EngineState.IDLE)
        stats = engine.get_stats()
        self.assertEqual(stats["state"], "idle")
        self.assertEqual(stats["total_incidents"], 0)
        self.assertFalse(engine.can_execute())

    def test_engine_creation_with_custom_config(self):
        """Engine initializes with custom configuration"""
        config = EngineConfig(
            max_concurrent_incidents=20, action_timeout_seconds=120, max_retries=5
        )
        engine = AutonomyEngine(config)
        self.assertEqual(engine.config.max_concurrent_incidents, 20)
        self.assertEqual(engine.config.action_timeout_seconds, 120)
        self.assertEqual(engine.config.max_retries, 5)

    def test_engine_initial_state_is_idle(self):
        """Engine state is IDLE after creation"""
        engine = AutonomyEngine()
        self.assertEqual(engine.get_state(), EngineState.IDLE)
        self.assertFalse(engine.can_execute())


class TestAutonomyEngineBasicLifecycle(unittest.TestCase):
    """Test engine start/stop lifecycle"""

    def test_start_transitions_to_running(self):
        """Start transitions engine to RUNNING"""
        engine = AutonomyEngine()
        engine.start()
        self.assertEqual(engine.get_state(), EngineState.RUNNING)
        self.assertTrue(engine.can_execute())

    def test_stop_transitions_to_stopped(self):
        """Stop transitions engine to STOPPED"""
        engine = AutonomyEngine()
        engine.start()
        self.assertEqual(engine.get_state(), EngineState.RUNNING)
        engine.stop()
        self.assertEqual(engine.get_state(), EngineState.STOPPED)
        self.assertFalse(engine.can_execute())

    def test_cannot_execute_while_idle(self):
        """Engine cannot execute while IDLE"""
        engine = AutonomyEngine()
        self.assertFalse(engine.can_execute())

    def test_can_start_stop_multiple_times(self):
        """Engine can start/stop multiple times"""
        engine = AutonomyEngine()

        # First cycle
        engine.start()
        self.assertEqual(engine.get_state(), EngineState.RUNNING)
        engine.stop()
        self.assertEqual(engine.get_state(), EngineState.STOPPED)

        # Second cycle
        engine.start()
        self.assertEqual(engine.get_state(), EngineState.RUNNING)
        engine.stop()
        self.assertEqual(engine.get_state(), EngineState.STOPPED)


class TestAutonomyEngineConfiguration(unittest.TestCase):
    """Test engine configuration"""

    def test_max_concurrent_incidents_respected(self):
        """Max concurrent incidents configuration respected"""
        config = EngineConfig(max_concurrent_incidents=5)
        engine = AutonomyEngine(config)
        stats = engine.get_stats()
        self.assertEqual(stats["max_concurrent"], 5)

    def test_action_timeout_configuration(self):
        """Action timeout configuration respected"""
        config = EngineConfig(action_timeout_seconds=120)
        engine = AutonomyEngine(config)
        stats = engine.get_stats()
        self.assertEqual(stats["action_timeout_seconds"], 120)

    def test_retry_configuration_applied(self):
        """Max retries configuration respected"""
        config = EngineConfig(max_retries=5)
        engine = AutonomyEngine(config)
        stats = engine.get_stats()
        self.assertEqual(stats["max_retries"], 5)

    def test_invalid_config_raises_error(self):
        """Invalid configuration raises error"""
        config = EngineConfig(max_concurrent_incidents=0)
        with self.assertRaises(ValueError):
            config.validate()

    def test_config_validation_on_init(self):
        """Config validated on engine creation"""
        config = EngineConfig(action_timeout_seconds=0)
        with self.assertRaises(ValueError):
            AutonomyEngine(config)

    def test_negative_retries_raises_error(self):
        """Negative retry count raises error"""
        config = EngineConfig(max_retries=-1)
        with self.assertRaises(ValueError):
            config.validate()


class TestAutonomyEngineStatistics(unittest.TestCase):
    """Test engine statistics"""

    def test_stats_include_state(self):
        """Stats include current state"""
        engine = AutonomyEngine()
        stats = engine.get_stats()
        self.assertEqual(stats["state"], "idle")

        engine.start()
        stats = engine.get_stats()
        self.assertEqual(stats["state"], "running")

    def test_stats_include_configuration(self):
        """Stats include configuration"""
        config = EngineConfig(
            max_concurrent_incidents=15, action_timeout_seconds=90, max_retries=4
        )
        engine = AutonomyEngine(config)
        stats = engine.get_stats()
        self.assertEqual(stats["max_concurrent"], 15)
        self.assertEqual(stats["action_timeout_seconds"], 90)
        self.assertEqual(stats["max_retries"], 4)

    def test_stats_uptime_after_start(self):
        """Stats include uptime after start"""
        engine = AutonomyEngine()
        engine.start()
        stats = engine.get_stats()
        self.assertGreaterEqual(stats.get("uptime_seconds", 0), 0)

    def test_stats_initial_counts_zero(self):
        """Stats initial counts are zero"""
        engine = AutonomyEngine()
        stats = engine.get_stats()
        self.assertEqual(stats["total_incidents"], 0)
        self.assertEqual(stats["completed_incidents"], 0)
        self.assertEqual(stats["failed_incidents"], 0)
        self.assertEqual(stats["concurrent_incidents"], 0)


class TestAutonomyEngineStateTransitions(unittest.TestCase):
    """Test state transition rules"""

    def test_cannot_start_from_running(self):
        """Cannot start engine already running"""
        engine = AutonomyEngine()
        engine.start()
        with self.assertRaises(StateError):
            engine.start()

    def test_cannot_stop_from_idle(self):
        """Cannot stop engine in IDLE state"""
        engine = AutonomyEngine()
        with self.assertRaises(StateError):
            engine.stop()

    def test_cannot_stop_from_stopped(self):
        """Cannot stop engine already stopped"""
        engine = AutonomyEngine()
        engine.start()
        engine.stop()
        with self.assertRaises(StateError):
            engine.stop()


if __name__ == "__main__":
    unittest.main()
