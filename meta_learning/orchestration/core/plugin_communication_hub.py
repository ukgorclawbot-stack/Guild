"""
Plugin Communication Hub - Revolutionary Multi-Plugin Coordination

This module implements the PluginCommunicationHub that provides:
- Multi-plugin task coordination with intelligent routing
- Mystical enhancement sharing across plugins via Guild integration
- Capability fusion for 1+1=3 effects between plugins
- Real-time communication and event management
- Performance optimization through intelligent load balancing

The hub orchestrates communication between plugins to create emergent capabilities
that exceed the sum of individual plugin capabilities.
"""

from typing import Dict, List, Any, Optional, Callable, Set
import asyncio
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger

from ..models.plugin_candidate import PluginCandidate
from ..models.ecosystem_context import EcosystemContext, PluginInfo, CapabilityInfo
from ...core.engine import MetaLearningEngine
from plugins.enhanced_plugin_system import EnhancedPluginBase, EnhancedPluginConfig


class MessageType(Enum):
    """Types of messages in the communication hub"""

    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    CAPABILITY_SHARE = "capability_share"
    MYSTICAL_ENHANCEMENT = "mystical_enhancement"
    PERFORMANCE_UPDATE = "performance_update"
    COORDINATION_REQUEST = "coordination_request"
    FUSION_OPPORTUNITY = "fusion_opportunity"
    SYSTEM_EVENT = "system_event"


class MessagePriority(Enum):
    """Message priority levels"""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class CommunicationMessage:
    """Message in the communication hub"""

    message_id: str
    message_type: MessageType
    priority: MessagePriority
    sender_plugin: str
    target_plugins: List[str]
    payload: Dict[str, Any]
    timestamp: float
    expires_at: Optional[float] = None
    response_required: bool = False
    correlation_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_expired(self) -> bool:
        """Check if message has expired"""
        return self.expires_at is not None and time.time() > self.expires_at


@dataclass
class TaskCoordinationRequest:
    """Request for multi-plugin task coordination"""

    task_id: str
    task_description: str
    required_capabilities: List[str]
    preferred_plugins: List[str]
    performance_requirements: Dict[str, Any]
    deadline: Optional[float] = None
    fusion_enabled: bool = True
    mystical_enhancement_level: float = 1.0


@dataclass
class CapabilityFusionOpportunity:
    """Opportunity for capability fusion between plugins"""

    fusion_id: str
    participating_plugins: List[str]
    fusion_type: str  # "sequential", "parallel", "hybrid"
    expected_enhancement: float
    fusion_strategy: Dict[str, Any]
    estimated_performance_gain: float
    resource_requirements: Dict[str, Any]


@dataclass
class MysticalEnhancement:
    """Mystical enhancement shared between plugins"""

    enhancement_id: str
    source_plugin: str
    enhancement_type: str
    enhancement_data: Dict[str, Any]
    mystical_energy_cost: float
    effectiveness_score: float
    applicable_capabilities: List[str]


class PluginCommunicationHub(EnhancedPluginBase):
    """Revolutionary multi-plugin communication and coordination hub"""

    def __init__(self, config: EnhancedPluginConfig):
        super().__init__("plugin_communication_hub", config)

        # Core communication infrastructure
        self.message_queue: asyncio.Queue = asyncio.Queue()
        self.active_plugins: Dict[str, PluginInfo] = {}
        self.message_handlers: Dict[MessageType, List[Callable]] = {}
        self.subscription_registry: Dict[str, Set[MessageType]] = {}

        # Task coordination
        self.active_tasks: Dict[str, TaskCoordinationRequest] = {}
        self.task_assignments: Dict[str, List[str]] = {}  # task_id -> plugin_ids
        self.task_results: Dict[str, Dict[str, Any]] = {}

        # Capability fusion
        self.fusion_opportunities: Dict[str, CapabilityFusionOpportunity] = {}
        self.active_fusions: Dict[str, Dict[str, Any]] = {}
        self.fusion_history: List[Dict[str, Any]] = []

        # Mystical enhancement sharing
        self.available_enhancements: Dict[str, MysticalEnhancement] = {}
        self.enhancement_usage_stats: Dict[str, Dict[str, Any]] = {}

        # Performance optimization
        self.plugin_performance_metrics: Dict[str, Dict[str, float]] = {}
        self.load_balancing_weights: Dict[str, float] = {}
        self.routing_intelligence: Optional[MetaLearningEngine] = None

        # Configuration
        self.max_message_queue_size = config.get("max_message_queue_size", 10000)
        self.message_ttl_seconds = config.get("message_ttl_seconds", 300)
        self.enable_capability_fusion = config.get("enable_capability_fusion", True)
        self.enable_mystical_sharing = config.get("enable_mystical_sharing", True)
        self.enable_intelligent_routing = config.get("enable_intelligent_routing", True)
        self.fusion_threshold = config.get("fusion_threshold", 0.7)

        # Statistics
        self.messages_processed = 0
        self.tasks_coordinated = 0
        self.fusions_created = 0
        self.enhancements_shared = 0

        # Event loop for message processing
        self._message_processor_task: Optional[asyncio.Task] = None
        self._running = False

    async def _plugin_initialize(self):
        """Initialize communication hub"""
        logger.info("🌐 Initializing Plugin Communication Hub...")

        # Initialize Meta-Learning for intelligent routing
        if self.enable_intelligent_routing:
            self.routing_intelligence = MetaLearningEngine.get_instance()

        # Register default message handlers
        await self._register_default_handlers()

        # Start message processing loop
        await self._start_message_processor()

        logger.info("✅ Plugin Communication Hub initialized successfully")
        logger.info(
            f"📊 Configuration: fusion={self.enable_capability_fusion}, "
            f"mystical={self.enable_mystical_sharing}, "
            f"intelligent_routing={self.enable_intelligent_routing}"
        )

    async def _register_default_handlers(self):
        """Register default message handlers"""

        # Task coordination handlers
        self.register_message_handler(
            MessageType.TASK_REQUEST, self._handle_task_request
        )
        self.register_message_handler(
            MessageType.TASK_RESPONSE, self._handle_task_response
        )

        # Capability sharing handlers
        self.register_message_handler(
            MessageType.CAPABILITY_SHARE, self._handle_capability_share
        )
        self.register_message_handler(
            MessageType.MYSTICAL_ENHANCEMENT, self._handle_mystical_enhancement
        )

        # Coordination handlers
        self.register_message_handler(
            MessageType.COORDINATION_REQUEST, self._handle_coordination_request
        )
        self.register_message_handler(
            MessageType.FUSION_OPPORTUNITY, self._handle_fusion_opportunity
        )

        # Performance handlers
        self.register_message_handler(
            MessageType.PERFORMANCE_UPDATE, self._handle_performance_update
        )
        self.register_message_handler(
            MessageType.SYSTEM_EVENT, self._handle_system_event
        )

    async def _start_message_processor(self):
        """Start the message processing loop"""

        self._running = True
        self._message_processor_task = asyncio.create_task(
            self._message_processing_loop()
        )
        logger.info("🔄 Message processor started")

    async def _message_processing_loop(self):
        """Main message processing loop"""

        logger.info("🔄 Starting message processing loop")

        while self._running:
            try:
                # Process messages with timeout to allow graceful shutdown
                try:
                    message = await asyncio.wait_for(
                        self.message_queue.get(), timeout=1.0
                    )
                    await self._process_message(message)
                    self.messages_processed += 1
                except asyncio.TimeoutError:
                    continue  # Normal timeout, continue loop

                # Periodic maintenance tasks
                if self.messages_processed % 100 == 0:
                    await self._perform_maintenance()

            except Exception as e:
                logger.error(f"❌ Error in message processing loop: {e}")
                await asyncio.sleep(1)  # Brief pause before retrying

        logger.info("🛑 Message processing loop stopped")

    async def _process_message(self, message: CommunicationMessage):
        """Process a single message"""

        # Check if message has expired
        if message.is_expired():
            logger.debug(f"⏰ Message {message.message_id} expired, discarding")
            return

        logger.debug(
            f"📨 Processing message {message.message_id} from {message.sender_plugin}"
        )

        # Get handlers for message type
        handlers = self.message_handlers.get(message.message_type, [])

        if not handlers:
            logger.warning(
                f"⚠️ No handlers registered for message type {message.message_type}"
            )
            return

        # Execute handlers
        for handler in handlers:
            try:
                await handler(message)
            except Exception as e:
                logger.error(f"❌ Handler failed for message {message.message_id}: {e}")

    async def register_plugin(self, plugin_info: PluginInfo):
        """Register a plugin with the communication hub"""

        self.active_plugins[plugin_info.plugin_id] = plugin_info

        # Initialize performance tracking
        self.plugin_performance_metrics[plugin_info.plugin_id] = {
            "response_time_ms": 0.0,
            "success_rate": 1.0,
            "load_factor": 0.0,
            "mystical_energy": plugin_info.mystical_energy,
        }

        # Initialize load balancing weight
        self.load_balancing_weights[plugin_info.plugin_id] = 1.0

        logger.info(
            f"🔌 Registered plugin: {plugin_info.plugin_name} ({plugin_info.plugin_id})"
        )

        # Broadcast plugin registration
        await self._broadcast_system_event(
            "plugin_registered",
            {
                "plugin_id": plugin_info.plugin_id,
                "plugin_name": plugin_info.plugin_name,
                "capabilities": [cap.value for cap in plugin_info.capabilities],
            },
        )

    async def unregister_plugin(self, plugin_id: str):
        """Unregister a plugin from the communication hub"""

        if plugin_id in self.active_plugins:
            plugin_info = self.active_plugins[plugin_id]
            del self.active_plugins[plugin_id]

            # Clean up tracking data
            self.plugin_performance_metrics.pop(plugin_id, None)
            self.load_balancing_weights.pop(plugin_id, None)

            logger.info(
                f"🔌 Unregistered plugin: {plugin_info.plugin_name} ({plugin_id})"
            )

            # Broadcast plugin unregistration
            await self._broadcast_system_event(
                "plugin_unregistered",
                {"plugin_id": plugin_id, "plugin_name": plugin_info.plugin_name},
            )

    def register_message_handler(self, message_type: MessageType, handler: Callable):
        """Register a message handler for a specific message type"""

        if message_type not in self.message_handlers:
            self.message_handlers[message_type] = []

        self.message_handlers[message_type].append(handler)
        logger.debug(f"📝 Registered handler for {message_type}")

    async def subscribe_plugin(self, plugin_id: str, message_types: List[MessageType]):
        """Subscribe a plugin to specific message types"""

        if plugin_id not in self.subscription_registry:
            self.subscription_registry[plugin_id] = set()

        for message_type in message_types:
            self.subscription_registry[plugin_id].add(message_type)

        logger.info(
            f"📡 Plugin {plugin_id} subscribed to {len(message_types)} message types"
        )

    async def send_message(self, message: CommunicationMessage) -> str:
        """Send a message through the communication hub"""

        # Set expiration if not set
        if message.expires_at is None:
            message.expires_at = time.time() + self.message_ttl_seconds

        # Add to queue
        try:
            await self.message_queue.put(message)
            logger.debug(
                f"📤 Queued message {message.message_id} from {message.sender_plugin}"
            )
            return message.message_id
        except asyncio.QueueFull:
            logger.error("❌ Message queue is full, dropping message")
            raise RuntimeError("Message queue is full")

    async def coordinate_multi_plugin_task(
        self, request: TaskCoordinationRequest
    ) -> str:
        """Coordinate a task across multiple plugins"""

        logger.info(f"🎯 Coordinating multi-plugin task: {request.task_description}")

        # Store task request
        self.active_tasks[request.task_id] = request
        self.tasks_coordinated += 1

        # Find suitable plugins for the task
        suitable_plugins = await self._find_suitable_plugins(request)

        if not suitable_plugins:
            logger.warning(f"⚠️ No suitable plugins found for task {request.task_id}")
            return request.task_id

        # Apply intelligent routing if enabled
        if self.enable_intelligent_routing and self.routing_intelligence:
            suitable_plugins = await self._optimize_plugin_selection(
                request, suitable_plugins
            )

        # Check for capability fusion opportunities
        if self.enable_capability_fusion and len(suitable_plugins) > 1:
            fusion_opportunity = await self._identify_fusion_opportunity(
                request, suitable_plugins
            )
            if fusion_opportunity:
                await self._create_capability_fusion(fusion_opportunity)

        # Assign task to plugins
        self.task_assignments[request.task_id] = suitable_plugins

        # Send task requests to assigned plugins
        for plugin_id in suitable_plugins:
            await self._send_task_request(request, plugin_id)

        logger.info(
            f"✅ Task {request.task_id} coordinated across {len(suitable_plugins)} plugins"
        )
        return request.task_id

    async def share_mystical_enhancement(self, enhancement: MysticalEnhancement):
        """Share a mystical enhancement across plugins"""

        if not self.enable_mystical_sharing:
            logger.debug("🔮 Mystical sharing disabled, ignoring enhancement")
            return

        logger.info(f"✨ Sharing mystical enhancement: {enhancement.enhancement_type}")

        # Store enhancement
        self.available_enhancements[enhancement.enhancement_id] = enhancement
        self.enhancements_shared += 1

        # Find plugins that can benefit from this enhancement
        applicable_plugins = []
        for plugin_id, plugin_info in self.active_plugins.items():
            if plugin_id != enhancement.source_plugin:
                # Check if plugin has applicable capabilities
                plugin_capabilities = [cap.value for cap in plugin_info.capabilities]
                if any(
                    cap in enhancement.applicable_capabilities
                    for cap in plugin_capabilities
                ):
                    applicable_plugins.append(plugin_id)

        # Broadcast enhancement to applicable plugins
        if applicable_plugins:
            message = CommunicationMessage(
                message_id=str(uuid.uuid4()),
                message_type=MessageType.MYSTICAL_ENHANCEMENT,
                priority=MessagePriority.NORMAL,
                sender_plugin="communication_hub",
                target_plugins=applicable_plugins,
                payload={
                    "enhancement": enhancement.__dict__,
                    "usage_instructions": "Apply enhancement to boost capabilities",
                    "energy_cost": enhancement.mystical_energy_cost,
                },
                timestamp=time.time(),
            )

            await self.send_message(message)
            logger.info(
                f"🌟 Mystical enhancement broadcast to {len(applicable_plugins)} plugins"
            )

    async def _find_suitable_plugins(
        self, request: TaskCoordinationRequest
    ) -> List[str]:
        """Find plugins suitable for a task"""

        suitable_plugins = []

        # Check preferred plugins first
        for plugin_id in request.preferred_plugins:
            if plugin_id in self.active_plugins:
                plugin_info = self.active_plugins[plugin_id]
                plugin_capabilities = [cap.value for cap in plugin_info.capabilities]

                # Check if plugin has required capabilities
                if all(
                    req_cap in plugin_capabilities
                    for req_cap in request.required_capabilities
                ):
                    suitable_plugins.append(plugin_id)

        # If no preferred plugins are suitable, search all plugins
        if not suitable_plugins:
            for plugin_id, plugin_info in self.active_plugins.items():
                plugin_capabilities = [cap.value for cap in plugin_info.capabilities]

                # Check capability match
                capability_match = sum(
                    1
                    for req_cap in request.required_capabilities
                    if req_cap in plugin_capabilities
                ) / len(request.required_capabilities)

                # Include plugins with at least 50% capability match
                if capability_match >= 0.5:
                    suitable_plugins.append(plugin_id)

        # Sort by performance and load
        suitable_plugins.sort(
            key=lambda pid: (
                self.plugin_performance_metrics.get(pid, {}).get("success_rate", 0),
                -self.plugin_performance_metrics.get(pid, {}).get("load_factor", 1),
            ),
            reverse=True,
        )

        return suitable_plugins[:5]  # Limit to top 5 plugins

    async def _optimize_plugin_selection(
        self, request: TaskCoordinationRequest, candidates: List[str]
    ) -> List[str]:
        """Optimize plugin selection using Meta-Learning"""

        try:
            # Prepare historical task data
            historical_data = []
            for task_id, results in self.task_results.items():
                if results.get("completed", False):
                    historical_data.append(
                        {
                            "task_type": results.get("task_type", "unknown"),
                            "plugins_used": self.task_assignments.get(task_id, []),
                            "performance_score": results.get("performance_score", 0.5),
                            "completion_time": results.get("completion_time", 0),
                            "success": results.get("success", False),
                        }
                    )

            if len(historical_data) < 3:
                return candidates  # Not enough data for optimization

            # Use Meta-Learning to optimize selection
            optimized_selection = (
                await self.routing_intelligence.optimize_plugin_selection(
                    task_requirements=request.__dict__,
                    candidate_plugins=[
                        {
                            "plugin_id": pid,
                            "capabilities": [
                                cap.value
                                for cap in self.active_plugins[pid].capabilities
                            ],
                            "performance_metrics": self.plugin_performance_metrics.get(
                                pid, {}
                            ),
                        }
                        for pid in candidates
                    ],
                    historical_performance=historical_data,
                )
            )

            return optimized_selection[:3]  # Return top 3 optimized selections

        except Exception as e:
            logger.warning(f"⚠️ Plugin selection optimization failed: {e}")
            return candidates

    async def _identify_fusion_opportunity(
        self, request: TaskCoordinationRequest, plugins: List[str]
    ) -> Optional[CapabilityFusionOpportunity]:
        """Identify capability fusion opportunities"""

        if len(plugins) < 2:
            return None

        # Analyze plugin capabilities for fusion potential
        plugin_capabilities = {}
        for plugin_id in plugins:
            plugin_info = self.active_plugins[plugin_id]
            plugin_capabilities[plugin_id] = [
                cap.value for cap in plugin_info.capabilities
            ]

        # Look for complementary capabilities
        fusion_score = 0.0
        fusion_type = "parallel"

        # Calculate fusion potential
        all_capabilities = set()
        for caps in plugin_capabilities.values():
            all_capabilities.update(caps)

        # Check for capability complementarity
        complementary_pairs = 0
        for i, plugin1 in enumerate(plugins):
            for plugin2 in plugins[i + 1 :]:
                caps1 = set(plugin_capabilities[plugin1])
                caps2 = set(plugin_capabilities[plugin2])

                # Check for complementary capabilities
                if caps1 & caps2:  # Some overlap
                    if (
                        len(caps1 - caps2) > 0 and len(caps2 - caps1) > 0
                    ):  # But also differences
                        complementary_pairs += 1
                        fusion_score += 0.3

        # Check for sequential processing potential
        processing_capabilities = ["data_processing", "api_integration", "automation"]
        sequential_potential = sum(
            1
            for cap in processing_capabilities
            if any(cap in plugin_capabilities[pid] for pid in plugins)
        )

        if sequential_potential >= 2:
            fusion_type = "sequential"
            fusion_score += 0.4

        # Only create fusion if score exceeds threshold
        if fusion_score >= self.fusion_threshold:
            fusion_opportunity = CapabilityFusionOpportunity(
                fusion_id=str(uuid.uuid4()),
                participating_plugins=plugins,
                fusion_type=fusion_type,
                expected_enhancement=fusion_score,
                fusion_strategy={
                    "coordination_method": fusion_type,
                    "data_flow": (
                        "bidirectional" if fusion_type == "parallel" else "sequential"
                    ),
                    "synchronization": "event_driven",
                    "error_handling": "graceful_degradation",
                },
                estimated_performance_gain=fusion_score * 0.5,
                resource_requirements={
                    "coordination_overhead": 0.1,
                    "memory_overhead": 0.05,
                    "network_bandwidth": "low",
                },
            )

            return fusion_opportunity

        return None

    async def _create_capability_fusion(self, opportunity: CapabilityFusionOpportunity):
        """Create and activate a capability fusion"""

        logger.info(
            f"🔗 Creating capability fusion: {opportunity.fusion_type} "
            f"with {len(opportunity.participating_plugins)} plugins"
        )

        # Store fusion opportunity
        self.fusion_opportunities[opportunity.fusion_id] = opportunity
        self.fusions_created += 1

        # Create fusion coordination structure
        fusion_data = {
            "fusion_id": opportunity.fusion_id,
            "status": "active",
            "created_at": time.time(),
            "coordination_state": {},
            "performance_metrics": {
                "tasks_processed": 0,
                "average_enhancement": 0.0,
                "success_rate": 0.0,
            },
        }

        self.active_fusions[opportunity.fusion_id] = fusion_data

        # Notify participating plugins about fusion
        for plugin_id in opportunity.participating_plugins:
            message = CommunicationMessage(
                message_id=str(uuid.uuid4()),
                message_type=MessageType.FUSION_OPPORTUNITY,
                priority=MessagePriority.HIGH,
                sender_plugin="communication_hub",
                target_plugins=[plugin_id],
                payload={
                    "fusion_opportunity": opportunity.__dict__,
                    "role": "participant",
                    "coordination_instructions": opportunity.fusion_strategy,
                },
                timestamp=time.time(),
            )

            await self.send_message(message)

        logger.info(f"✨ Capability fusion {opportunity.fusion_id} activated")

    # Message Handlers

    async def _handle_task_request(self, message: CommunicationMessage):
        """Handle task request messages"""

        payload = message.payload
        task_data = payload.get("task_data", {})

        logger.debug(f"🎯 Handling task request from {message.sender_plugin}")

        # Create coordination request
        request = TaskCoordinationRequest(
            task_id=task_data.get("task_id", str(uuid.uuid4())),
            task_description=task_data.get("description", ""),
            required_capabilities=task_data.get("required_capabilities", []),
            preferred_plugins=task_data.get("preferred_plugins", []),
            performance_requirements=task_data.get("performance_requirements", {}),
            deadline=task_data.get("deadline"),
            fusion_enabled=task_data.get("fusion_enabled", True),
            mystical_enhancement_level=task_data.get("mystical_enhancement_level", 1.0),
        )

        # Coordinate the task
        await self.coordinate_multi_plugin_task(request)

    async def _handle_task_response(self, message: CommunicationMessage):
        """Handle task response messages"""

        payload = message.payload
        task_id = payload.get("task_id")

        if task_id not in self.task_results:
            self.task_results[task_id] = {}

        # Store response data
        self.task_results[task_id][message.sender_plugin] = {
            "response_data": payload.get("response_data", {}),
            "success": payload.get("success", False),
            "completion_time": payload.get("completion_time", 0),
            "performance_metrics": payload.get("performance_metrics", {}),
            "timestamp": time.time(),
        }

        logger.debug(
            f"📥 Received task response for {task_id} from {message.sender_plugin}"
        )

        # Check if all assigned plugins have responded
        assigned_plugins = self.task_assignments.get(task_id, [])
        responses_received = len(self.task_results[task_id])

        if responses_received >= len(assigned_plugins):
            await self._finalize_task_coordination(task_id)

    async def _handle_capability_share(self, message: CommunicationMessage):
        """Handle capability sharing messages"""

        payload = message.payload
        capability_data = payload.get("capability_data", {})

        logger.debug(f"🔄 Handling capability share from {message.sender_plugin}")

        # Broadcast capability to interested plugins
        for plugin_id in message.target_plugins:
            if plugin_id in self.active_plugins and plugin_id != message.sender_plugin:
                # Forward capability data
                forward_message = CommunicationMessage(
                    message_id=str(uuid.uuid4()),
                    message_type=MessageType.CAPABILITY_SHARE,
                    priority=message.priority,
                    sender_plugin="communication_hub",
                    target_plugins=[plugin_id],
                    payload={
                        "source_plugin": message.sender_plugin,
                        "capability_data": capability_data,
                        "sharing_timestamp": time.time(),
                    },
                    timestamp=time.time(),
                )

                await self.send_message(forward_message)

    async def _handle_mystical_enhancement(self, message: CommunicationMessage):
        """Handle mystical enhancement messages"""

        payload = message.payload
        enhancement_data = payload.get("enhancement", {})

        logger.debug(f"✨ Handling mystical enhancement from {message.sender_plugin}")

        # Track enhancement usage
        enhancement_id = enhancement_data.get("enhancement_id")
        if enhancement_id:
            if enhancement_id not in self.enhancement_usage_stats:
                self.enhancement_usage_stats[enhancement_id] = {
                    "usage_count": 0,
                    "success_count": 0,
                    "total_effectiveness": 0.0,
                }

            self.enhancement_usage_stats[enhancement_id]["usage_count"] += 1

    async def _handle_coordination_request(self, message: CommunicationMessage):
        """Handle coordination request messages"""

        payload = message.payload
        coordination_type = payload.get("coordination_type", "")

        logger.debug(f"🤝 Handling coordination request: {coordination_type}")

        if coordination_type == "load_balancing":
            await self._handle_load_balancing_request(message)
        elif coordination_type == "resource_sharing":
            await self._handle_resource_sharing_request(message)
        elif coordination_type == "capability_discovery":
            await self._handle_capability_discovery_request(message)

    async def _handle_fusion_opportunity(self, message: CommunicationMessage):
        """Handle fusion opportunity messages"""

        payload = message.payload
        fusion_response = payload.get("fusion_response", {})
        fusion_id = fusion_response.get("fusion_id")

        logger.debug(f"🔗 Handling fusion opportunity response for {fusion_id}")

        if fusion_id in self.active_fusions:
            fusion_data = self.active_fusions[fusion_id]

            # Update fusion coordination state
            plugin_id = message.sender_plugin
            fusion_data["coordination_state"][plugin_id] = {
                "status": fusion_response.get("status", "unknown"),
                "readiness": fusion_response.get("readiness", False),
                "capabilities_offered": fusion_response.get("capabilities_offered", []),
                "timestamp": time.time(),
            }

    async def _handle_performance_update(self, message: CommunicationMessage):
        """Handle performance update messages"""

        payload = message.payload
        performance_data = payload.get("performance_data", {})

        plugin_id = message.sender_plugin
        if plugin_id in self.plugin_performance_metrics:
            # Update performance metrics
            metrics = self.plugin_performance_metrics[plugin_id]

            # Update with exponential moving average
            alpha = 0.3  # Learning rate
            for metric_name, new_value in performance_data.items():
                if metric_name in metrics:
                    metrics[metric_name] = (1 - alpha) * metrics[
                        metric_name
                    ] + alpha * new_value
                else:
                    metrics[metric_name] = new_value

            # Update load balancing weights based on performance
            success_rate = metrics.get("success_rate", 1.0)
            response_time = metrics.get("response_time_ms", 100)
            load_factor = metrics.get("load_factor", 0.0)

            # Calculate weight (higher is better)
            weight = success_rate * (1000 / max(response_time, 1)) * (1 - load_factor)
            self.load_balancing_weights[plugin_id] = max(0.1, min(2.0, weight))

            logger.debug(f"📊 Updated performance metrics for {plugin_id}")

    async def _handle_system_event(self, message: CommunicationMessage):
        """Handle system event messages"""

        payload = message.payload
        event_type = payload.get("event_type", "")

        logger.debug(f"🔔 Handling system event: {event_type}")

        # Broadcast system events to subscribed plugins
        for plugin_id, subscriptions in self.subscription_registry.items():
            if MessageType.SYSTEM_EVENT in subscriptions:
                forward_message = CommunicationMessage(
                    message_id=str(uuid.uuid4()),
                    message_type=MessageType.SYSTEM_EVENT,
                    priority=MessagePriority.NORMAL,
                    sender_plugin="communication_hub",
                    target_plugins=[plugin_id],
                    payload=payload,
                    timestamp=time.time(),
                )

                await self.send_message(forward_message)

    # Utility Methods

    async def _send_task_request(
        self, request: TaskCoordinationRequest, plugin_id: str
    ):
        """Send task request to a specific plugin"""

        message = CommunicationMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.TASK_REQUEST,
            priority=MessagePriority.HIGH,
            sender_plugin="communication_hub",
            target_plugins=[plugin_id],
            payload={
                "task_data": request.__dict__,
                "coordination_context": {
                    "total_plugins": len(
                        self.task_assignments.get(request.task_id, [])
                    ),
                    "fusion_enabled": request.fusion_enabled,
                    "mystical_enhancement_level": request.mystical_enhancement_level,
                },
            },
            timestamp=time.time(),
            response_required=True,
            expires_at=request.deadline,
        )

        await self.send_message(message)

    async def _finalize_task_coordination(self, task_id: str):
        """Finalize task coordination when all responses received"""

        logger.info(f"🏁 Finalizing task coordination for {task_id}")

        task_results = self.task_results[task_id]

        # Aggregate results
        all_successful = all(
            result.get("success", False) for result in task_results.values()
        )
        total_completion_time = sum(
            result.get("completion_time", 0) for result in task_results.values()
        )

        # Update task results with aggregated data
        self.task_results[task_id]["completed"] = True
        self.task_results[task_id]["success"] = all_successful
        self.task_results[task_id]["total_completion_time"] = total_completion_time
        self.task_results[task_id]["performance_score"] = 1.0 if all_successful else 0.5

        # Clean up active task
        if task_id in self.active_tasks:
            del self.active_tasks[task_id]

        logger.info(
            f"✅ Task {task_id} coordination completed (success: {all_successful})"
        )

    async def _broadcast_system_event(
        self, event_type: str, event_data: Dict[str, Any]
    ):
        """Broadcast a system event to all plugins"""

        message = CommunicationMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.SYSTEM_EVENT,
            priority=MessagePriority.NORMAL,
            sender_plugin="communication_hub",
            target_plugins=list(self.active_plugins.keys()),
            payload={
                "event_type": event_type,
                "event_data": event_data,
                "timestamp": time.time(),
            },
            timestamp=time.time(),
        )

        await self.send_message(message)

    async def _perform_maintenance(self):
        """Perform periodic maintenance tasks"""

        # Clean up expired messages (if any are stuck in processing)
        # Clean up old task results
        current_time = time.time()
        old_tasks = [
            task_id
            for task_id, results in self.task_results.items()
            if results.get("completed", False)
            and current_time - results.get("timestamp", 0) > 3600  # 1 hour old
        ]

        for task_id in old_tasks:
            del self.task_results[task_id]

        # Clean up old fusion data
        old_fusions = [
            fusion_id
            for fusion_id, fusion_data in self.active_fusions.items()
            if current_time - fusion_data.get("created_at", 0) > 7200  # 2 hours old
        ]

        for fusion_id in old_fusions:
            # Move to history before deletion
            fusion_data = self.active_fusions[fusion_id]
            self.fusion_history.append(
                {
                    "fusion_id": fusion_id,
                    "fusion_data": fusion_data,
                    "archived_at": current_time,
                }
            )
            del self.active_fusions[fusion_id]

        # Keep fusion history manageable
        if len(self.fusion_history) > 1000:
            self.fusion_history = self.fusion_history[-1000:]

        logger.debug(
            f"🧹 Maintenance completed: cleaned {len(old_tasks)} tasks, {len(old_fusions)} fusions"
        )

    async def _handle_load_balancing_request(self, message: CommunicationMessage):
        """Handle load balancing coordination request"""

        payload = message.payload
        requested_capability = payload.get("capability", "")

        # Find plugins with the requested capability and good performance
        suitable_plugins = []
        for plugin_id, plugin_info in self.active_plugins.items():
            plugin_capabilities = [cap.value for cap in plugin_info.capabilities]
            if requested_capability in plugin_capabilities:
                weight = self.load_balancing_weights.get(plugin_id, 1.0)
                suitable_plugins.append((plugin_id, weight))

        # Sort by weight (higher is better)
        suitable_plugins.sort(key=lambda x: x[1], reverse=True)

        # Respond with recommendation
        response_message = CommunicationMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.COORDINATION_REQUEST,
            priority=MessagePriority.NORMAL,
            sender_plugin="communication_hub",
            target_plugins=[message.sender_plugin],
            payload={
                "coordination_type": "load_balancing_response",
                "recommended_plugins": [pid for pid, weight in suitable_plugins[:3]],
                "load_balancing_weights": dict(suitable_plugins[:3]),
            },
            timestamp=time.time(),
            correlation_id=message.message_id,
        )

        await self.send_message(response_message)

    async def _handle_resource_sharing_request(self, message: CommunicationMessage):
        """Handle resource sharing coordination request"""

        payload = message.payload
        resource_type = payload.get("resource_type", "")
        resource_amount = payload.get("resource_amount", 0)

        # Find plugins that can share the requested resource
        sharing_plugins = []
        for plugin_id, plugin_info in self.active_plugins.items():
            if plugin_id != message.sender_plugin:
                # Check if plugin has available resources (simplified logic)
                available_resources = plugin_info.resource_usage.get(resource_type, 0)
                if available_resources < 0.7:  # Plugin is not heavily loaded
                    sharing_plugins.append(plugin_id)

        # Respond with available sharing partners
        response_message = CommunicationMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.COORDINATION_REQUEST,
            priority=MessagePriority.NORMAL,
            sender_plugin="communication_hub",
            target_plugins=[message.sender_plugin],
            payload={
                "coordination_type": "resource_sharing_response",
                "available_partners": sharing_plugins,
                "sharing_recommendations": {
                    "distribute_load": len(sharing_plugins) > 1,
                    "preferred_partner": (
                        sharing_plugins[0] if sharing_plugins else None
                    ),
                },
            },
            timestamp=time.time(),
            correlation_id=message.message_id,
        )

        await self.send_message(response_message)

    async def _handle_capability_discovery_request(self, message: CommunicationMessage):
        """Handle capability discovery coordination request"""

        payload = message.payload
        desired_capabilities = payload.get("desired_capabilities", [])

        # Find plugins with desired capabilities
        capability_providers = {}
        for capability in desired_capabilities:
            providers = []
            for plugin_id, plugin_info in self.active_plugins.items():
                plugin_capabilities = [cap.value for cap in plugin_info.capabilities]
                if capability in plugin_capabilities:
                    providers.append(
                        {
                            "plugin_id": plugin_id,
                            "plugin_name": plugin_info.plugin_name,
                            "performance_score": self.plugin_performance_metrics.get(
                                plugin_id, {}
                            ).get("success_rate", 0.5),
                        }
                    )

            # Sort by performance
            providers.sort(key=lambda x: x["performance_score"], reverse=True)
            capability_providers[capability] = providers

        # Respond with capability mapping
        response_message = CommunicationMessage(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.COORDINATION_REQUEST,
            priority=MessagePriority.NORMAL,
            sender_plugin="communication_hub",
            target_plugins=[message.sender_plugin],
            payload={
                "coordination_type": "capability_discovery_response",
                "capability_providers": capability_providers,
                "fusion_opportunities": len(
                    [
                        fusion
                        for fusion in self.fusion_opportunities.values()
                        if any(
                            cap
                            in fusion.fusion_strategy.get("enhanced_capabilities", [])
                            for cap in desired_capabilities
                        )
                    ]
                ),
            },
            timestamp=time.time(),
            correlation_id=message.message_id,
        )

        await self.send_message(response_message)

    def get_communication_stats(self) -> Dict[str, Any]:
        """Get comprehensive communication hub statistics"""

        return {
            "message_statistics": {
                "messages_processed": self.messages_processed,
                "active_message_queue_size": self.message_queue.qsize(),
                "max_queue_size": self.max_message_queue_size,
            },
            "plugin_statistics": {
                "active_plugins": len(self.active_plugins),
                "registered_plugins": list(self.active_plugins.keys()),
                "subscription_count": sum(
                    len(subs) for subs in self.subscription_registry.values()
                ),
            },
            "coordination_statistics": {
                "tasks_coordinated": self.tasks_coordinated,
                "active_tasks": len(self.active_tasks),
                "completed_tasks": len(
                    [r for r in self.task_results.values() if r.get("completed", False)]
                ),
            },
            "fusion_statistics": {
                "fusions_created": self.fusions_created,
                "active_fusions": len(self.active_fusions),
                "fusion_history_count": len(self.fusion_history),
            },
            "mystical_statistics": {
                "enhancements_shared": self.enhancements_shared,
                "available_enhancements": len(self.available_enhancements),
                "enhancement_usage_stats": len(self.enhancement_usage_stats),
            },
            "performance_metrics": {
                "plugin_performance_metrics": self.plugin_performance_metrics,
                "load_balancing_weights": self.load_balancing_weights,
            },
            "configuration": {
                "capability_fusion_enabled": self.enable_capability_fusion,
                "mystical_sharing_enabled": self.enable_mystical_sharing,
                "intelligent_routing_enabled": self.enable_intelligent_routing,
                "fusion_threshold": self.fusion_threshold,
                "message_ttl_seconds": self.message_ttl_seconds,
            },
        }

    async def shutdown(self):
        """Gracefully shutdown the communication hub"""

        logger.info("🛑 Shutting down Plugin Communication Hub...")

        # Stop message processing
        self._running = False

        # Wait for message processor to finish
        if self._message_processor_task:
            try:
                await asyncio.wait_for(self._message_processor_task, timeout=5.0)
            except asyncio.TimeoutError:
                logger.warning("⏰ Message processor shutdown timeout")
                self._message_processor_task.cancel()

        # Notify all plugins of shutdown
        await self._broadcast_system_event(
            "hub_shutdown",
            {
                "shutdown_timestamp": time.time(),
                "final_stats": self.get_communication_stats(),
            },
        )

        logger.info("✅ Plugin Communication Hub shutdown complete")
