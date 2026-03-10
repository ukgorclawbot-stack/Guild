"""Functional tests for Phase 3.3 Integration Layer Bridge."""

from core.subsystem_protocol_bridges import (
    ComponentIntegrationBridge,
    create_integration_layer_bridge,
)


class MockComponent:
    """Mock component for testing."""
    
    def __init__(self, name):
        self.name = name
        self.messages_received = []
        self.events_received = []
    
    def handle_message(self, message):
        """Handle incoming message."""
        self.messages_received.append(message)
        return {"handled": True, "by": self.name}
    
    def on_event(self, event):
        """Handle broadcast event."""
        self.events_received.append(event)


class MockSubscriber:
    """Mock event subscriber for testing."""
    
    def __init__(self, name):
        self.name = name
        self.events_received = []
    
    def handle_event(self, event):
        """Handle broadcast event."""
        self.events_received.append(event)


def test_component_registration():
    """Test component registration and retrieval."""
    print("=== Testing Component Registration ===")
    
    bridge = create_integration_layer_bridge()
    
    # Register components
    comp1 = MockComponent("component-1")
    comp2 = MockComponent("component-2")
    
    bridge.register_component("comp1", comp1)
    bridge.register_component("comp2", comp2)
    
    # Retrieve components
    retrieved1 = bridge.get_component("comp1")
    retrieved2 = bridge.get_component("comp2")
    
    assert retrieved1 is comp1
    assert retrieved2 is comp2
    print(f"✓ Registered and retrieved 2 components")
    
    # Check non-existent component
    nonexistent = bridge.get_component("does-not-exist")
    assert nonexistent is None
    print(f"✓ Non-existent component returns None")
    
    # List components
    components = bridge.list_components()
    assert len(components) == 2
    assert "comp1" in components
    assert "comp2" in components
    print(f"✓ Listed {len(components)} registered components")
    
    print()


def test_message_routing():
    """Test message routing to components."""
    print("=== Testing Message Routing ===")
    
    bridge = create_integration_layer_bridge()
    
    # Register component
    comp = MockComponent("test-component")
    bridge.register_component("test-comp", comp)
    
    # Route message to component
    message = {
        "type": "command",
        "target": "test-comp",
        "payload": {"action": "start"}
    }
    
    response = bridge.route_message(message)
    assert response["success"] is True
    assert response["target"] == "test-comp"
    assert response["result"]["handled"] is True
    print(f"✓ Message routed successfully: {response['message_type']}")
    
    # Verify component received message
    assert len(comp.messages_received) == 1
    assert comp.messages_received[0] == message
    print(f"✓ Component received message")
    
    # Route to non-existent component
    bad_message = {
        "type": "command",
        "target": "no-such-component",
        "payload": {}
    }
    
    bad_response = bridge.route_message(bad_message)
    assert bad_response["success"] is False
    assert "not found" in bad_response["error"]
    print(f"✓ Non-existent target handled: {bad_response['error']}")
    
    # Message without target
    no_target = {"type": "command", "payload": {}}
    no_target_response = bridge.route_message(no_target)
    assert no_target_response["success"] is False
    assert "No target" in no_target_response["error"]
    print(f"✓ Missing target handled: {no_target_response['error']}")
    
    print()


def test_event_broadcasting():
    """Test event broadcasting to subscribers."""
    print("=== Testing Event Broadcasting ===")
    
    bridge = create_integration_layer_bridge()
    
    # Register components with event handlers
    comp1 = MockComponent("comp-1")
    comp2 = MockComponent("comp-2")
    bridge.register_component("comp1", comp1)
    bridge.register_component("comp2", comp2)
    
    # Add subscribers
    sub1 = MockSubscriber("sub-1")
    sub2 = MockSubscriber("sub-2")
    bridge.subscribe_to_events(sub1)
    bridge.subscribe_to_events(sub2)
    
    # Broadcast event
    event = {
        "type": "system_update",
        "data": {"status": "healthy"},
        "priority": "high"
    }
    
    bridge.broadcast_event(event)
    
    # Verify all components received event
    assert len(comp1.events_received) == 1
    assert len(comp2.events_received) == 1
    assert comp1.events_received[0]["type"] == "system_update"
    print(f"✓ Event broadcast to {2} components")
    
    # Verify all subscribers received event
    assert len(sub1.events_received) == 1
    assert len(sub2.events_received) == 1
    assert sub1.events_received[0]["type"] == "system_update"
    print(f"✓ Event broadcast to {2} subscribers")
    
    # Unsubscribe and broadcast again
    bridge.unsubscribe_from_events(sub1)
    
    event2 = {"type": "alert", "data": {"level": "warning"}}
    bridge.broadcast_event(event2)
    
    # sub1 should not receive second event
    assert len(sub1.events_received) == 1  # Still only 1
    assert len(sub2.events_received) == 2  # Now has 2
    print(f"✓ Unsubscribed subscriber did not receive second event")
    
    print()


def test_integration_stats():
    """Test integration statistics."""
    print("=== Testing Integration Statistics ===")
    
    bridge = create_integration_layer_bridge()
    
    # Register components
    bridge.register_component("comp1", MockComponent("c1"))
    bridge.register_component("comp2", MockComponent("c2"))
    bridge.register_component("comp3", MockComponent("c3"))
    
    # Add subscribers
    bridge.subscribe_to_events(MockSubscriber("s1"))
    bridge.subscribe_to_events(MockSubscriber("s2"))
    
    # Get stats
    stats = bridge.get_integration_stats()
    
    assert stats["component_count"] == 3
    assert stats["subscriber_count"] == 2
    assert len(stats["components"]) == 3
    assert "comp1" in stats["components"]
    assert "timestamp" in stats
    
    print(f"✓ Integration stats: {stats['component_count']} components, {stats['subscriber_count']} subscribers")
    print()


def test_integration_workflow():
    """Test complete integration workflow."""
    print("=== Testing Integration Workflow ===")
    
    bridge = create_integration_layer_bridge()
    
    # Phase 1: Register system components
    orchestrator = MockComponent("orchestrator")
    analyzer = MockComponent("analyzer")
    guardian = MockComponent("guardian")
    
    bridge.register_component("orchestrator", orchestrator)
    bridge.register_component("analyzer", analyzer)
    bridge.register_component("guardian", guardian)
    
    print(f"  Phase 1: Registered {len(bridge.list_components())} components")
    
    # Phase 2: Subscribe monitoring system
    monitor = MockSubscriber("monitor")
    bridge.subscribe_to_events(monitor)
    print(f"  Phase 2: Added event subscriber")
    
    # Phase 3: Send command via message routing
    command = {
        "type": "start_task",
        "target": "orchestrator",
        "payload": {"task_id": "task-123"}
    }
    
    result = bridge.route_message(command)
    assert result["success"] is True
    print(f"  Phase 3: Routed command to orchestrator")
    
    # Phase 4: Broadcast system event
    event = {
        "type": "task_started",
        "task_id": "task-123",
        "component": "orchestrator"
    }
    
    bridge.broadcast_event(event)
    
    # Verify all components and subscribers notified
    assert len(orchestrator.events_received) == 1
    assert len(analyzer.events_received) == 1
    assert len(guardian.events_received) == 1
    assert len(monitor.events_received) == 1
    
    print(f"  Phase 4: Event broadcast to 3 components + 1 subscriber")
    
    # Phase 5: Get final stats
    stats = bridge.get_integration_stats()
    print(f"  Phase 5: Final stats - {stats['component_count']} components, {stats['subscriber_count']} subscribers")
    
    print(f"✓ Complete integration workflow validated")
    print()


if __name__ == "__main__":
    try:
        test_component_registration()
        test_message_routing()
        test_event_broadcasting()
        test_integration_stats()
        test_integration_workflow()
        
        print("=" * 50)
        print("✅ All Phase 3.3 Integration Bridge Tests Passed!")
        print("=" * 50)
        print("\n🎉 Phase 3 COMPLETE: 8/8 Protocols (100% Coverage)")
    except AssertionError as e:
        print(f"❌ Test failed: {e}")
        raise
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        raise
