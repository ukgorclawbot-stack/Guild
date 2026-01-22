"""
Test Suite for Home Assistant Integration (AAS-009)

Tests cover:
1. Vision-Home Assistant bridge initialization
2. Room analysis and entity detection
3. Activity detection from vision data
4. Scene automation triggers
5. Energy optimization
6. Motion alerts
7. WebSocket connection management
8. Entity state tracking
9. Plugin capability execution
10. Full integration workflow
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from core.home_assistant_vision_bridge import (
    VisionHomeAssistantBridge,
    RoomAnalyzer,
    ActivityDetector,
    SceneOrchestrator,
    EnergyOptimizer,
    MotionAlertSystem,
    ActivityType,
    SceneType,
    RoomProfile,
    setup_vision_home_assistant_bridge,
    get_vision_home_assistant_bridge,
)

from core.home_assistant_websocket import (
    HomeAssistantWebSocketManager,
    EntityState,
    StateChangeEvent,
    EntityChangeType,
    HAEventType,
)

from core.multimodal_vision import AnalysisResult, AnalysisType


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_vision_analyzer():
    """Mock vision analyzer."""
    analyzer = AsyncMock()
    analyzer.analyze_image = AsyncMock()
    return analyzer


@pytest.fixture
def mock_pipeline_manager():
    """Mock pipeline manager."""
    return MagicMock()


@pytest.fixture
def mock_handoff_manager():
    """Mock handoff manager."""
    return None


@pytest.fixture
def mock_analysis_result():
    """Mock vision analysis result."""
    result = Mock(spec=AnalysisResult)
    result.analysis_type = AnalysisType.OBJECT_RECOGNITION
    result.objects_detected = [
        {'label': 'person', 'confidence': 0.95},
        {'label': 'chair', 'confidence': 0.87},
        {'label': 'laptop', 'confidence': 0.76},
    ]
    result.raw_data = b'fake_image_data'
    return result


@pytest.fixture
async def bridge():
    """Create test bridge instance."""
    bridge = VisionHomeAssistantBridge()
    return bridge


# ============================================================================
# Room Analyzer Tests
# ============================================================================

@pytest.mark.asyncio
async def test_room_analyzer_initialization():
    """Test room analyzer initialization."""
    analyzer = RoomAnalyzer('living_room', 'Living Room')
    
    assert analyzer.room_id == 'living_room'
    assert analyzer.room_name == 'Living Room'
    assert analyzer.profile.room_id == 'living_room'
    assert analyzer.profile.occupancy_detected == False


@pytest.mark.asyncio
async def test_room_analyzer_process_vision(mock_analysis_result):
    """Test vision analysis processing."""
    analyzer = RoomAnalyzer('living_room', 'Living Room')
    
    result = await analyzer.process_vision_analysis(mock_analysis_result)
    
    assert result['room_id'] == 'living_room'
    assert 'person' in result['entities']
    assert result['occupancy_detected'] == True
    assert result['occupancy_confidence'] > 0


@pytest.mark.asyncio
async def test_room_analyzer_detects_occupancy():
    """Test occupancy detection."""
    analyzer = RoomAnalyzer('bedroom', 'Bedroom')
    
    # Empty room
    empty_result = Mock(spec=AnalysisResult)
    empty_result.objects_detected = [
        {'label': 'bed', 'confidence': 0.9},
        {'label': 'lamp', 'confidence': 0.8},
    ]
    
    await analyzer.process_vision_analysis(empty_result)
    assert analyzer.profile.occupancy_detected == False
    
    # Occupied room
    occupied_result = Mock(spec=AnalysisResult)
    occupied_result.objects_detected = [
        {'label': 'person', 'confidence': 0.92},
        {'label': 'bed', 'confidence': 0.88},
    ]
    
    await analyzer.process_vision_analysis(occupied_result)
    assert analyzer.profile.occupancy_detected == True
    assert analyzer.profile.occupancy_confidence == 0.92


# ============================================================================
# Activity Detector Tests
# ============================================================================

@pytest.mark.asyncio
async def test_activity_detector_initialization():
    """Test activity detector setup."""
    detector = ActivityDetector()
    assert detector.confidence_threshold == 0.6
    assert len(detector.activity_history) == 0


@pytest.mark.asyncio
async def test_activity_detector_cooking():
    """Test cooking activity detection."""
    detector = ActivityDetector()
    
    room_analysis = {
        'occupancy_detected': True,
        'occupancy_confidence': 0.9,
        'entities': {
            'person': 0.95,
            'kitchen': 0.85,
            'stove': 0.88,
        }
    }
    
    mock_result = Mock(spec=AnalysisResult)
    pattern = await detector.detect_activity(room_analysis, mock_result)
    
    assert pattern.activity_type == ActivityType.COOKING
    assert pattern.confidence >= 0.8


@pytest.mark.asyncio
async def test_activity_detector_working():
    """Test working/desk activity detection."""
    detector = ActivityDetector()
    
    room_analysis = {
        'occupancy_detected': True,
        'occupancy_confidence': 0.88,
        'entities': {
            'person': 0.92,
            'desk': 0.87,
            'computer': 0.89,
            'keyboard': 0.8,
        }
    }
    
    mock_result = Mock(spec=AnalysisResult)
    pattern = await detector.detect_activity(room_analysis, mock_result)
    
    assert pattern.activity_type == ActivityType.WORKING
    assert pattern.confidence >= 0.7


@pytest.mark.asyncio
async def test_activity_detector_sleeping():
    """Test sleeping activity detection."""
    detector = ActivityDetector()
    
    room_analysis = {
        'occupancy_detected': True,
        'occupancy_confidence': 0.85,
        'entities': {
            'person': 0.88,
            'bed': 0.92,
            'pillow': 0.89,
            'sleeping': 0.8,
        }
    }
    
    mock_result = Mock(spec=AnalysisResult)
    pattern = await detector.detect_activity(room_analysis, mock_result)
    
    assert pattern.activity_type == ActivityType.SLEEPING
    assert pattern.motion_level == 0.1


# ============================================================================
# Scene Orchestrator Tests
# ============================================================================

@pytest.mark.asyncio
async def test_scene_orchestrator_morning():
    """Test morning scene determination."""
    orchestrator = SceneOrchestrator()
    
    activity = Mock()
    activity.activity_type = ActivityType.ACTIVE
    activity.confidence = 0.8
    
    # 7 AM (morning)
    scene = await orchestrator.determine_scene(activity, True, 7)
    assert scene == SceneType.MORNING


@pytest.mark.asyncio
async def test_scene_orchestrator_sleep():
    """Test sleep scene override."""
    orchestrator = SceneOrchestrator()
    
    activity = Mock()
    activity.activity_type = ActivityType.SLEEPING
    activity.confidence = 0.95
    
    scene = await orchestrator.determine_scene(activity, True, 23)
    assert scene == SceneType.SLEEP


@pytest.mark.asyncio
async def test_scene_orchestrator_movie():
    """Test movie scene."""
    orchestrator = SceneOrchestrator()
    
    activity = Mock()
    activity.activity_type = ActivityType.RELAXING
    activity.confidence = 0.85
    
    # 8 PM (evening)
    scene = await orchestrator.determine_scene(activity, True, 20)
    assert scene == SceneType.MOVIE


@pytest.mark.asyncio
async def test_scene_orchestrator_transition_planning():
    """Test scene transition planning."""
    orchestrator = SceneOrchestrator()
    # Reset last transition so not in cooldown
    orchestrator.last_transition = datetime.now() - timedelta(minutes=10)
    
    activity = Mock()
    activity.activity_type = ActivityType.COOKING
    activity.confidence = 0.88
    
    room_profiles = {}
    
    plan = await orchestrator.plan_transition(
        SceneType.DAYTIME,
        SceneType.EVENING,
        room_profiles,
        activity
    )
    
    assert plan is not None
    assert plan.from_scene == SceneType.DAYTIME
    assert plan.to_scene == SceneType.EVENING
    assert plan.confidence == 0.88


# ============================================================================
# Energy Optimizer Tests
# ============================================================================

@pytest.mark.asyncio
async def test_energy_optimizer_unused_lights():
    """Test energy optimization for unused lights."""
    optimizer = EnergyOptimizer()
    
    profiles = {
        'living_room': Mock(
            room_id='living_room',
            room_name='Living Room',
            occupancy_detected=False,
            current_activity=ActivityType.INACTIVE
        ),
        'bedroom': Mock(
            room_id='bedroom',
            room_name='Bedroom',
            occupancy_detected=True,
            current_activity=ActivityType.SLEEPING
        ),
    }
    
    suggestions = await optimizer.analyze_energy(profiles, {})
    
    assert len(suggestions) > 0
    # Should suggest turning off living room lights
    light_suggestions = [s for s in suggestions if 'light' in s.device_id]
    assert len(light_suggestions) > 0


# ============================================================================
# Motion Alert System Tests
# ============================================================================

@pytest.mark.asyncio
async def test_motion_alert_unexpected():
    """Test unexpected motion alert."""
    alert_system = MotionAlertSystem()
    
    profiles = {
        'living_room': Mock(
            room_id='living_room',
            room_name='Living Room',
            occupancy_detected=True,
            occupancy_confidence=0.92
        )
    }
    
    alerts = await alert_system.check_motion_alerts(profiles, expected_occupancy=False)
    
    assert len(alerts) > 0
    assert alerts[0]['type'] == 'unexpected_motion'
    assert alerts[0]['severity'] == 'high'


# ============================================================================
# Bridge Integration Tests
# ============================================================================

@pytest.mark.asyncio
async def test_bridge_initialization(mock_vision_analyzer, mock_pipeline_manager, mock_handoff_manager):
    """Test bridge initialization."""
    bridge = VisionHomeAssistantBridge()
    await bridge.initialize(mock_pipeline_manager, mock_vision_analyzer, mock_handoff_manager)
    
    assert bridge.pipeline_manager is mock_pipeline_manager
    assert bridge.vision_analyzer is mock_vision_analyzer


@pytest.mark.asyncio
async def test_bridge_register_room():
    """Test room registration."""
    bridge = VisionHomeAssistantBridge()
    
    bridge.register_room('living_room', 'Living Room')
    bridge.register_room('bedroom', 'Bedroom')
    
    assert 'living_room' in bridge.room_analyzers
    assert 'bedroom' in bridge.room_analyzers
    assert len(bridge.room_analyzers) == 2


@pytest.mark.asyncio
async def test_bridge_streaming_vision(mock_vision_analyzer, mock_pipeline_manager, mock_handoff_manager, mock_analysis_result):
    """Test streaming vision processing."""
    bridge = VisionHomeAssistantBridge()
    bridge.register_room('living_room', 'Living Room')
    
    await bridge.initialize(mock_pipeline_manager, mock_vision_analyzer, mock_handoff_manager)
    
    # Mock analyzer
    mock_vision_analyzer.analyze_image.return_value = mock_analysis_result
    
    result = await bridge.process_streaming_vision(
        'living_room',
        b'fake_image_data'
    )
    
    assert result['status'] == 'success'
    assert result['room_id'] == 'living_room'
    assert 'activity' in result
    assert bridge.analysis_count == 1


@pytest.mark.asyncio
async def test_bridge_metrics():
    """Test bridge metrics."""
    bridge = VisionHomeAssistantBridge()
    bridge.register_room('living_room', 'Living Room')
    
    metrics = await bridge.get_bridge_metrics()
    
    assert metrics['analyses_processed'] == 0
    assert metrics['scene_transitions'] == 0
    assert metrics['rooms_registered'] == 1


# ============================================================================
# WebSocket Manager Tests
# ============================================================================

@pytest.mark.asyncio
async def test_websocket_manager_initialization():
    """Test WebSocket manager setup."""
    with patch.dict('os.environ', {
        'HOME_ASSISTANT_URL': 'http://localhost:8123',
        'HOME_ASSISTANT_TOKEN': 'test_token'
    }):
        manager = HomeAssistantWebSocketManager()
        
        assert manager.connected == False
        assert manager.authenticated == False
        assert len(manager.entity_states) == 0


def test_entity_state_creation():
    """Test entity state creation."""
    state = EntityState(
        entity_id='light.living_room',
        state='on',
        attributes={'brightness': 200}
    )
    
    assert state.entity_id == 'light.living_room'
    assert state.state == 'on'
    assert state.attributes['brightness'] == 200
    assert state.last_updated is not None


def test_state_change_event_creation():
    """Test state change event."""
    old_state = EntityState(
        entity_id='light.bedroom',
        state='off'
    )
    
    new_state = EntityState(
        entity_id='light.bedroom',
        state='on'
    )
    
    event = StateChangeEvent(
        entity_id='light.bedroom',
        old_state=old_state,
        new_state=new_state,
        change_type=EntityChangeType.STATE_CHANGE
    )
    
    assert event.entity_id == 'light.bedroom'
    assert event.change_type == EntityChangeType.STATE_CHANGE


# ============================================================================
# Plugin Capability Tests
# ============================================================================

@pytest.mark.asyncio
async def test_plugin_vision_capability():
    """Test plugin vision capability execution."""
    from plugins.home_assistant.plugin import Plugin
    from core.unified_plugin_system import PluginManifest, PluginType
    
    manifest = PluginManifest(
        name='home_assistant',
        version='1.0.0',
        description='Test',
        plugin_type=PluginType.AUTOMATION,
        capabilities=['Test'],
    )
    
    plugin = Plugin(manifest)
    
    # Mock bridge
    plugin.bridge = MagicMock()
    plugin.bridge.get_bridge_metrics = AsyncMock(return_value={'test': 'metrics'})
    
    result = await plugin._execute_capability_impl(
        'Get Metrics',
        {},
        {},
        None
    )
    
    assert result['status'] == 'success'


# ============================================================================
# Full Integration Tests
# ============================================================================

@pytest.mark.asyncio
async def test_full_vision_home_automation_workflow(
    mock_vision_analyzer,
    mock_pipeline_manager,
    mock_handoff_manager,
    mock_analysis_result
):
    """Test complete vision-home automation workflow."""
    
    # Setup bridge
    bridge = VisionHomeAssistantBridge()
    bridge.register_room('living_room', 'Living Room')
    bridge.register_room('bedroom', 'Bedroom')
    
    await bridge.initialize(
        mock_pipeline_manager,
        mock_vision_analyzer,
        mock_handoff_manager
    )
    
    # Mock analyzer
    mock_vision_analyzer.analyze_image.return_value = mock_analysis_result
    
    # Process vision
    result1 = await bridge.process_streaming_vision('living_room', b'image1')
    assert result1['status'] == 'success'
    assert bridge.analysis_count == 1
    
    # Process another room
    result2 = await bridge.process_streaming_vision('bedroom', b'image2')
    assert result2['status'] == 'success'
    assert bridge.analysis_count == 2
    
    # Get metrics
    metrics = await bridge.get_bridge_metrics()
    assert metrics['analyses_processed'] == 2
    assert metrics['rooms_registered'] == 2


@pytest.mark.asyncio
async def test_setup_bridge_function(
    mock_vision_analyzer,
    mock_pipeline_manager,
    mock_handoff_manager
):
    """Test setup_vision_home_assistant_bridge function."""
    
    bridge = await setup_vision_home_assistant_bridge(
        mock_pipeline_manager,
        mock_vision_analyzer,
        mock_handoff_manager,
        rooms=[('living_room', 'Living Room')]
    )
    
    assert bridge is not None
    assert 'living_room' in bridge.room_analyzers
    
    # Should return same instance on second call
    bridge2 = get_vision_home_assistant_bridge()
    assert bridge2 is bridge


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
