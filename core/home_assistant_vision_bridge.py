"""
Home Assistant Vision Bridge Module

Bridges multi-modal vision analysis with Home Assistant smart home automation.
Enables autonomous home management based on visual understanding of environment.

Key Features:
1. Room-level vision analysis with entity recognition
2. Occupancy detection via vision-based presence
3. Activity recognition for automated scene transitions
4. Device state validation through visual feedback
5. Energy optimization based on visual activity patterns
6. Predictive home automation with confidence scoring
7. Vision-based motion alerts and threat detection
8. Real-time device control feedback integration

Architecture:
- VisionHomeAssistantBridge: Main orchestrator
- RoomAnalyzer: Per-room vision processing with entity registry
- ActivityDetector: Recognizes occupant activities from video
- SceneOrchestrator: Transitions scenes based on activity/time/occupancy
- EnergyOptimizer: Reduces power consumption via activity visibility
- MotionAlertSystem: Vision-based threat/motion detection
- DeviceFeedbackValidator: Confirms device states visually
- SmartHomeAgent: LangGraph-based autonomous decision making
"""

import asyncio
import json
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict
import hashlib

from loguru import logger

# Vision integration
from core.vision_integration import (
    MultiModelVisionAnalyzer,
    VisionAnalysisEvent,
    AnalysisType,
)
from core.multimodal_vision import AnalysisResult

# Home Assistant integration
from core.config import load_config
from core.pipeline_manager import PipelineManager, PipelineType

# Core managers
from core.batch_manager import BatchManager
from core.merlin_manager import MerlinManager
from core.ws_manager import WebSocketManager


class ActivityType(Enum):
    """Types of activities detected in home"""
    INACTIVE = "inactive"  # No motion/activity
    SLEEPING = "sleeping"  # Night-time inactive period
    RELAXING = "relaxing"  # Seated/stationary activity
    ACTIVE = "active"      # Standing/moving activity
    COOKING = "cooking"    # Kitchen-specific activity
    WORKING = "working"    # Desk/computer activity
    ENTERTAINING = "entertaining"  # Multiple occupants
    EXERCISING = "exercising"  # High movement activity


class SceneType(Enum):
    """Home automation scenes"""
    MORNING = "morning"
    DAYTIME = "daytime"
    EVENING = "evening"
    NIGHT = "night"
    AWAY = "away"
    PARTY = "party"
    MOVIE = "movie"
    SLEEP = "sleep"
    EMERGENCY = "emergency"


class DeviceCategory(Enum):
    """Home Assistant device categories"""
    LIGHT = "light"
    SWITCH = "switch"
    CLIMATE = "climate"
    CAMERA = "camera"
    SENSOR = "sensor"
    LOCK = "lock"
    BLINDS = "cover"
    SPEAKER = "media_player"
    APPLIANCE = "appliance"


@dataclass
class RoomProfile:
    """Vision profile for a specific room"""
    room_id: str
    room_name: str
    detected_entities: Dict[str, Any] = field(default_factory=dict)  # Entity -> detection confidence
    current_activity: ActivityType = ActivityType.INACTIVE
    occupancy_detected: bool = False
    occupancy_confidence: float = 0.0
    last_analysis_time: Optional[datetime] = None
    analysis_history: List[AnalysisResult] = field(default_factory=list)  # Last 20 analyses
    linked_devices: Dict[str, List[str]] = field(default_factory=dict)  # Entity -> [device_ids]
    
    def add_analysis(self, result: AnalysisResult):
        """Add vision analysis result, maintain history."""
        self.last_analysis_time = datetime.now()
        self.analysis_history.append(result)
        # Keep last 20 analyses
        if len(self.analysis_history) > 20:
            self.analysis_history.pop(0)


@dataclass
class ActivityPattern:
    """Detected activity pattern for automation triggers"""
    activity_type: ActivityType
    confidence: float
    detected_objects: List[str]
    motion_level: float  # 0.0-1.0
    occupancy_count: int
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class SceneTransitionPlan:
    """Plan for transitioning to new scene"""
    from_scene: SceneType
    to_scene: SceneType
    reason: str
    device_changes: Dict[str, Dict[str, Any]]  # device_id -> {target_state}
    confidence: float
    automation_priority: int  # 1-10


@dataclass
class EnergyOptimizationSuggestion:
    """Energy optimization based on visual activity"""
    device_id: str
    suggestion: str
    potential_savings_watts: float
    confidence: float
    reasoning: str


class RoomAnalyzer:
    """Analyzes vision data per room with entity tracking"""
    
    def __init__(self, room_id: str, room_name: str):
        self.room_id = room_id
        self.room_name = room_name
        self.profile = RoomProfile(room_id, room_name)
        self.entity_detections: Dict[str, List[float]] = defaultdict(list)  # Track confidence history
        
    async def process_vision_analysis(self, analysis: AnalysisResult) -> Dict[str, Any]:
        """Process vision analysis for room-level insights."""
        self.profile.add_analysis(analysis)
        
        # Extract entities with confidence
        entities = {}
        if hasattr(analysis, 'objects_detected'):
            for obj in analysis.objects_detected:
                entities[obj['label']] = obj.get('confidence', 0.8)
                # Track historical confidence
                self.entity_detections[obj['label']].append(obj.get('confidence', 0.8))
                if len(self.entity_detections[obj['label']]) > 50:
                    self.entity_detections[obj['label']].pop(0)
        
        self.profile.detected_entities = entities
        
        # Detect occupancy
        occupancy_indicators = {'person', 'face', 'human', 'body'}
        occupant_detections = [
            conf for entity, conf in entities.items()
            if entity.lower() in occupancy_indicators
        ]
        
        if occupant_detections:
            self.profile.occupancy_detected = True
            self.profile.occupancy_confidence = max(occupant_detections)
            self.profile.occupancy_count = len(occupant_detections)
        else:
            self.profile.occupancy_detected = False
            self.profile.occupancy_confidence = 0.0
        
        return {
            'room_id': self.room_id,
            'room_name': self.room_name,
            'entities': entities,
            'occupancy_detected': self.profile.occupancy_detected,
            'occupancy_confidence': self.profile.occupancy_confidence,
        }


class ActivityDetector:
    """Detects activities from vision analysis"""
    
    def __init__(self):
        self.activity_history: List[ActivityPattern] = []
        self.confidence_threshold = 0.6
    
    async def detect_activity(
        self, 
        room_analysis: Dict[str, Any],
        vision_result: AnalysisResult
    ) -> ActivityPattern:
        """Detect activity type from room vision analysis."""
        
        entities = room_analysis.get('entities', {})
        occupancy_conf = room_analysis.get('occupancy_confidence', 0.0)
        
        # Activity detection logic
        activity_type = ActivityType.INACTIVE
        confidence = 0.0
        detected_objects = list(entities.keys())
        motion_level = 0.0
        
        # Check for specific activities
        if occupancy_conf > 0.8:
            # Occupant present
            if 'person' in entities or 'face' in entities:
                # Check for specific activity indicators
                if any(x in detected_objects for x in ['kitchen', 'stove', 'food']):
                    activity_type = ActivityType.COOKING
                    confidence = 0.85
                    motion_level = 0.7
                elif any(x in detected_objects for x in ['bed', 'pillow', 'sleeping']):
                    activity_type = ActivityType.SLEEPING
                    confidence = 0.8
                    motion_level = 0.1
                elif any(x in detected_objects for x in ['desk', 'computer', 'keyboard']):
                    activity_type = ActivityType.WORKING
                    confidence = 0.75
                    motion_level = 0.3
                elif any(x in detected_objects for x in ['exercise', 'gym', 'weights']):
                    activity_type = ActivityType.EXERCISING
                    confidence = 0.8
                    motion_level = 0.9
                elif any(x in detected_objects for x in ['sofa', 'couch', 'tv', 'chair']):
                    activity_type = ActivityType.RELAXING
                    confidence = 0.7
                    motion_level = 0.2
                else:
                    activity_type = ActivityType.ACTIVE
                    confidence = 0.6
                    motion_level = 0.5
        
        pattern = ActivityPattern(
            activity_type=activity_type,
            confidence=confidence,
            detected_objects=detected_objects,
            motion_level=motion_level,
            occupancy_count=len([o for o in detected_objects if 'person' in o or 'face' in o]),
        )
        
        self.activity_history.append(pattern)
        if len(self.activity_history) > 100:
            self.activity_history.pop(0)
        
        return pattern


class SceneOrchestrator:
    """Orchestrates home automation scene transitions"""
    
    def __init__(self, ha_client=None):
        self.ha_client = ha_client
        self.current_scene = SceneType.DAYTIME
        self.last_transition = datetime.now()
        self.transition_cooldown = timedelta(minutes=5)
        self.scene_history: List[Tuple[SceneType, datetime]] = []
    
    async def determine_scene(
        self,
        activity_pattern: ActivityPattern,
        occupancy_detected: bool,
        current_hour: int
    ) -> SceneType:
        """Determine appropriate scene based on activity and time."""
        
        # Time-based logic
        if current_hour >= 6 and current_hour < 9:
            base_scene = SceneType.MORNING
        elif current_hour >= 9 and current_hour < 17:
            base_scene = SceneType.DAYTIME
        elif current_hour >= 17 and current_hour < 21:
            base_scene = SceneType.EVENING
        else:
            base_scene = SceneType.NIGHT
        
        # Activity override
        if not occupancy_detected:
            return SceneType.AWAY
        
        if activity_pattern.activity_type == ActivityType.SLEEPING:
            return SceneType.SLEEP
        elif activity_pattern.activity_type == ActivityType.RELAXING:
            if current_hour >= 19:
                return SceneType.MOVIE
        
        return base_scene
    
    async def plan_transition(
        self,
        from_scene: SceneType,
        to_scene: SceneType,
        room_profiles: Dict[str, RoomProfile],
        activity_pattern: ActivityPattern
    ) -> Optional[SceneTransitionPlan]:
        """Plan scene transition with device changes."""
        
        # Skip if in cooldown
        if datetime.now() - self.last_transition < self.transition_cooldown:
            return None
        
        # Skip if same scene
        if from_scene == to_scene:
            return None
        
        # Build device changes
        device_changes = self._build_scene_device_changes(to_scene, room_profiles)
        
        plan = SceneTransitionPlan(
            from_scene=from_scene,
            to_scene=to_scene,
            reason=f"Activity: {activity_pattern.activity_type.value}, Confidence: {activity_pattern.confidence:.2f}",
            device_changes=device_changes,
            confidence=activity_pattern.confidence,
            automation_priority=7
        )
        
        return plan
    
    def _build_scene_device_changes(
        self,
        scene: SceneType,
        room_profiles: Dict[str, RoomProfile]
    ) -> Dict[str, Dict[str, Any]]:
        """Build device state changes for scene."""
        changes = {}
        
        if scene == SceneType.MORNING:
            changes = {
                'light.bedroom': {'brightness': 100, 'color_temp': 4000},
                'climate.living_room': {'temperature': 72},
            }
        elif scene == SceneType.DAYTIME:
            changes = {
                'light.living_room': {'brightness': 80},
            }
        elif scene == SceneType.EVENING:
            changes = {
                'light.living_room': {'brightness': 60, 'color_temp': 3000},
                'light.bedroom': {'brightness': 40},
            }
        elif scene == SceneType.NIGHT:
            changes = {
                'light.living_room': {'brightness': 10},
                'light.bedroom': {'brightness': 0},
                'climate.living_room': {'temperature': 68},
            }
        elif scene == SceneType.MOVIE:
            changes = {
                'light.living_room': {'brightness': 5, 'color_temp': 2700},
                'media_player.tv': {'state': 'on'},
            }
        elif scene == SceneType.SLEEP:
            changes = {
                'light.bedroom': {'brightness': 0},
                'light.living_room': {'brightness': 0},
                'climate.living_room': {'temperature': 66},
                'lock.front_door': {'state': 'locked'},
            }
        
        return changes


class EnergyOptimizer:
    """Optimizes energy consumption based on visual activity"""
    
    def __init__(self):
        self.baseline_usage: Dict[str, float] = {}  # device_id -> watts
        self.optimization_history: List[EnergyOptimizationSuggestion] = []
    
    async def analyze_energy(
        self,
        room_profiles: Dict[str, RoomProfile],
        activity_patterns: Dict[str, ActivityPattern]
    ) -> List[EnergyOptimizationSuggestion]:
        """Analyze energy usage and suggest optimizations."""
        
        suggestions = []
        
        # Detect unused lights
        for room_id, profile in room_profiles.items():
            if not profile.occupancy_detected and profile.current_activity == ActivityType.INACTIVE:
                suggestions.append(EnergyOptimizationSuggestion(
                    device_id=f'light.{room_id}',
                    suggestion=f'Turn off lights in {profile.room_name} (no occupancy)',
                    potential_savings_watts=60.0,  # Typical LED bulb
                    confidence=0.95,
                    reasoning='No occupancy detected via vision'
                ))
        
        # Detect unused climate control
        total_occupancy = sum(
            1 for p in room_profiles.values() if p.occupancy_detected
        )
        if total_occupancy == 0:
            suggestions.append(EnergyOptimizationSuggestion(
                device_id='climate.living_room',
                suggestion='Adjust thermostat (no occupants detected)',
                potential_savings_watts=500.0,
                confidence=0.8,
                reasoning='Full home unoccupied'
            ))
        
        self.optimization_history.extend(suggestions)
        if len(self.optimization_history) > 1000:
            self.optimization_history = self.optimization_history[-1000:]
        
        return suggestions


class MotionAlertSystem:
    """Vision-based motion detection for security alerts"""
    
    def __init__(self):
        self.threat_threshold = 0.7
        self.alert_history: List[Dict[str, Any]] = []
        self.motion_zones: Dict[str, bool] = {}  # zone -> motion_detected
    
    async def check_motion_alerts(
        self,
        room_profiles: Dict[str, RoomProfile],
        expected_occupancy: bool
    ) -> List[Dict[str, Any]]:
        """Check for unexpected motion or security concerns."""
        
        alerts = []
        
        for room_id, profile in room_profiles.items():
            # Detect unexpected motion
            if not expected_occupancy and profile.occupancy_detected:
                if profile.occupancy_confidence > self.threat_threshold:
                    alerts.append({
                        'type': 'unexpected_motion',
                        'room': profile.room_name,
                        'confidence': profile.occupancy_confidence,
                        'timestamp': datetime.now().isoformat(),
                        'severity': 'high',
                    })
        
        self.alert_history.extend(alerts)
        if len(self.alert_history) > 500:
            self.alert_history = self.alert_history[-500:]
        
        return alerts


class VisionHomeAssistantBridge:
    """
    Main orchestrator bridging vision analysis with Home Assistant.
    
    Coordinates:
    - Real-time vision processing per room
    - Activity detection and scene automation
    - Energy optimization
    - Motion-based security alerts
    - Device state validation
    - Autonomous home agent integration
    """
    
    def __init__(self):
        try:
            self.config = load_config(use_db=False)
        except Exception:
            self.config = None
        self.pipeline_manager: Optional[PipelineManager] = None
        self.vision_analyzer: Optional[Any] = None
        self.handoff_manager: Optional[Any] = None
        
        # Room analysis
        self.room_analyzers: Dict[str, RoomAnalyzer] = {}
        self.room_profiles: Dict[str, RoomProfile] = {}
        
        # Activity and scene management
        self.activity_detector = ActivityDetector()
        self.scene_orchestrator = SceneOrchestrator()
        self.energy_optimizer = EnergyOptimizer()
        self.motion_alert_system = MotionAlertSystem()
        
        # Automation state
        self.current_scene = SceneType.DAYTIME
        self.automation_enabled = True
        self.processing_active = False
        
        # Metrics
        self.analysis_count = 0
        self.scene_transitions = 0
        self.alerts_generated = 0
        
        logger.info("🏡 Vision-Home Assistant Bridge initialized")
    
    async def initialize(
        self,
        pipeline_manager: PipelineManager,
        vision_analyzer: 'MultiModelVisionAnalyzer',
        handoff_manager: Optional[Any] = None
    ):
        """Initialize bridge with managers."""
        self.pipeline_manager = pipeline_manager
        self.vision_analyzer = vision_analyzer
        self.handoff_manager = handoff_manager
        
        logger.info("✅ Bridge managers initialized")
    
    def register_room(self, room_id: str, room_name: str):
        """Register a room for vision analysis."""
        analyzer = RoomAnalyzer(room_id, room_name)
        self.room_analyzers[room_id] = analyzer
        self.room_profiles[room_id] = analyzer.profile
        logger.info(f"📍 Registered room: {room_name} ({room_id})")
    
    async def process_streaming_vision(
        self,
        room_id: str,
        vision_data: bytes,
        analysis_type: AnalysisType = AnalysisType.OBJECT_RECOGNITION
    ) -> Dict[str, Any]:
        """Process streaming vision data for real-time automation."""
        
        if not self.automation_enabled or not self.vision_analyzer:
            return {'status': 'disabled'}
        
        try:
            # Analyze image
            result = await self.vision_analyzer.analyze_image(
                vision_data,
                analysis_type
            )
            
            self.analysis_count += 1
            
            # Process at room level
            room_analyzer = self.room_analyzers.get(room_id)
            if not room_analyzer:
                logger.warning(f"Room {room_id} not registered")
                return {'status': 'room_not_found'}
            
            room_analysis = await room_analyzer.process_vision_analysis(result)
            
            # Detect activity
            activity_pattern = await self.activity_detector.detect_activity(
                room_analysis,
                result
            )
            
            # Determine scene
            current_hour = datetime.now().hour
            new_scene = await self.scene_orchestrator.determine_scene(
                activity_pattern,
                room_analysis['occupancy_detected'],
                current_hour
            )
            
            # Plan transition if needed
            transition_plan = None
            if new_scene != self.current_scene:
                transition_plan = await self.scene_orchestrator.plan_transition(
                    self.current_scene,
                    new_scene,
                    self.room_profiles,
                    activity_pattern
                )
                
                if transition_plan:
                    self.current_scene = new_scene
                    self.scene_transitions += 1
            
            # Check energy optimization
            energy_suggestions = await self.energy_optimizer.analyze_energy(
                self.room_profiles,
                {room_id: activity_pattern}
            )
            
            # Check motion alerts
            motion_alerts = await self.motion_alert_system.check_motion_alerts(
                self.room_profiles,
                expected_occupancy=self.current_scene != SceneType.AWAY
            )
            
            if motion_alerts:
                self.alerts_generated += len(motion_alerts)
            
            return {
                'status': 'success',
                'room_id': room_id,
                'activity': activity_pattern.activity_type.value,
                'activity_confidence': activity_pattern.confidence,
                'current_scene': self.current_scene.value,
                'scene_transition': transition_plan.to_scene.value if transition_plan else None,
                'device_changes': transition_plan.device_changes if transition_plan else {},
                'energy_suggestions': [
                    {
                        'device': s.device_id,
                        'suggestion': s.suggestion,
                        'savings_watts': s.potential_savings_watts,
                    }
                    for s in energy_suggestions[:3]  # Top 3 suggestions
                ],
                'motion_alerts': motion_alerts,
                'entities_detected': room_analysis['entities'],
            }
        
        except Exception as e:
            logger.error(f"Vision processing error: {e}")
            return {'status': 'error', 'error': str(e)}
    
    async def get_bridge_metrics(self) -> Dict[str, Any]:
        """Get bridge performance metrics."""
        return {
            'analyses_processed': self.analysis_count,
            'scene_transitions': self.scene_transitions,
            'alerts_generated': self.alerts_generated,
            'rooms_registered': len(self.room_analyzers),
            'current_scene': self.current_scene.value,
            'automation_enabled': self.automation_enabled,
            'room_occupancy': {
                room_id: {
                    'occupancy_detected': profile.occupancy_detected,
                    'occupancy_confidence': profile.occupancy_confidence,
                    'last_analysis': profile.last_analysis_time.isoformat() if profile.last_analysis_time else None,
                }
                for room_id, profile in self.room_profiles.items()
            },
        }


# Singleton instance
_bridge_instance: Optional[VisionHomeAssistantBridge] = None


async def setup_vision_home_assistant_bridge(
    pipeline_manager: PipelineManager,
    vision_analyzer: Any,
    handoff_manager: Optional[Any] = None,
    rooms: Optional[List[Tuple[str, str]]] = None
) -> VisionHomeAssistantBridge:
    """
    Set up the vision-home assistant bridge.
    
    Args:
        pipeline_manager: Pipeline orchestration
        vision_analyzer: Vision analysis engine
        handoff_manager: Event/handoff handling
        rooms: List of (room_id, room_name) tuples to register
    
    Returns:
        Initialized bridge instance
    """
    global _bridge_instance
    
    if _bridge_instance is not None:
        logger.warning("Bridge already initialized, returning existing instance")
        return _bridge_instance
    
    bridge = VisionHomeAssistantBridge()
    await bridge.initialize(pipeline_manager, vision_analyzer, handoff_manager)
    
    # Register rooms
    if rooms:
        for room_id, room_name in rooms:
            bridge.register_room(room_id, room_name)
    else:
        # Register default rooms
        bridge.register_room('living_room', 'Living Room')
        bridge.register_room('bedroom', 'Bedroom')
        bridge.register_room('kitchen', 'Kitchen')
    
    _bridge_instance = bridge
    logger.info("🌉 Vision-Home Assistant bridge ready")
    return bridge


def get_vision_home_assistant_bridge() -> Optional[VisionHomeAssistantBridge]:
    """Get singleton bridge instance."""
    return _bridge_instance
