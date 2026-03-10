from __future__ import annotations

import asyncio
import importlib
import json
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Set, cast

from loguru import logger

from core.comm.normalize import normalize_comm_envelope
from core.comm.validate import validate_inbound_or_log, validate_outbound_or_log
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)
from kernel.reliability import (
    DurableOutbox,
    OutboxTransport,
    get_outbox,
    ReceiverDedupLog,
    get_dedup_log,
    AckSender,
    create_ack_sender,
    AckListener,
    create_ack_listener,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_now() -> str:
    return _utc_now().isoformat()


@dataclass
class AgentEnvelope:
    message_id: str
    timestamp: str
    source: str
    target: Optional[str]
    transport: str
    message_type: str
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Universal comm fields (top-level) for easier downstream consumption.
    schema_name: str = "AgentEnvelope"
    schema_version: str = "1.0.0"
    kind: str = "agent"
    topic: Optional[str] = None
    emitted_utc: Optional[str] = None
    trace_id: Optional[str] = None
    correlation_id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.topic is None:
            safe_type = str(self.message_type or "message").strip().lower()
            safe_type = safe_type.replace(" ", "_")
            self.topic = f"agent.{safe_type}" if safe_type else "agent.message"
        if self.emitted_utc is None:
            self.emitted_utc = str(self.timestamp)

        meta = self.metadata if isinstance(self.metadata, dict) else {}
        self.metadata = meta

        # Prefer explicit trace/correlation in metadata, then inner payload.
        trace = meta.get("trace_id") or meta.get("traceId")
        corr = meta.get("correlation_id") or meta.get("correlationId")
        if not trace and isinstance(self.payload, dict):
            trace = self.payload.get("trace_id") or self.payload.get("traceId")
            if not corr:
                corr = self.payload.get("correlation_id") or self.payload.get(
                    "correlationId"
                )
        if self.trace_id is None:
            self.trace_id = str(trace) if trace else str(self.message_id)
        if self.correlation_id is None:
            self.correlation_id = str(corr) if corr else None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schemaName": self.schema_name,
            "schemaVersion": self.schema_version,
            "kind": self.kind,
            "topic": self.topic,
            "message_id": self.message_id,
            "messageId": self.message_id,
            "timestamp": self.timestamp,
            "emitted_utc": self.emitted_utc,
            "emittedUtc": self.emitted_utc,
            "source": self.source,
            "target": self.target,
            "transport": self.transport,
            "message_type": self.message_type,
            "trace_id": self.trace_id,
            "traceId": self.trace_id,
            "correlation_id": self.correlation_id,
            "correlationId": self.correlation_id,
            "payload": self.payload,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(
        cls,
        data: Dict[str, Any],
        *,
        transport: str,
        default_source: Optional[str] = None,
        default_target: Optional[str] = None,
    ) -> "AgentEnvelope":
        source = (
            data.get("source")
            or data.get("from")
            or data.get("agent_id")
            or default_source
            or "unknown"
        )
        target = (
            data.get("target")
            or data.get("to")
            or data.get("target_agent")
            or default_target
        )
        message_id = data.get("message_id") or data.get("messageId") or data.get("id")
        timestamp = (
            data.get("timestamp") or data.get("emitted_utc") or data.get("emittedUtc")
        )
        message_type = data.get("message_type") or data.get("type") or "message"
        payload = data.get("payload") or data.get("data") or {}
        metadata = data.get("metadata") or {}
        topic = data.get("topic")
        emitted_utc = data.get("emitted_utc") or data.get("emittedUtc")
        trace_id = data.get("trace_id") or data.get("traceId")
        correlation_id = data.get("correlation_id") or data.get("correlationId")
        return cls(
            message_id=str(message_id or _new_message_id()),
            timestamp=str(timestamp or _iso_now()),
            source=str(source),
            target=str(target) if target is not None else None,
            transport=transport,
            message_type=str(message_type),
            payload=payload if isinstance(payload, dict) else {"raw": payload},
            metadata=metadata if isinstance(metadata, dict) else {},
            # AgentEnvelope always carries kind=agent.
            kind="agent",
            topic=str(topic) if topic else None,
            emitted_utc=str(emitted_utc) if emitted_utc else None,
            trace_id=str(trace_id) if trace_id else None,
            correlation_id=str(correlation_id) if correlation_id else None,
        )


@dataclass
class AgentState:
    agent_id: str
    mailbox_id: str
    session_id: Optional[str] = None
    transports: Set[str] = field(default_factory=set)
    last_seen: Optional[str] = None
    outbox: Deque[AgentEnvelope] = field(default_factory=deque)
    ws: Optional[Any] = None


class AgentGateway(LifecycleStateMixin):  # type: ignore[misc]
    def __init__(self, hub: Any, config: Any) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self.config = config
        self._agents: Dict[str, AgentState] = {}
        self._inbound: Deque[AgentEnvelope] = deque()
        self._tasks: Dict[str, asyncio.Task] = {}
        self._shutdown = asyncio.Event()
        self._bus_client = None
        self._bus_available = True
        self._bus_subscription = None
        
        # Phase 3.0: Durable outbox for reliability
        self.outbox: Optional[DurableOutbox] = None
        self._outbox_root = Path.cwd() / ".aas" / "reliability"
        self._outbox_initialized = False
        
        # Phase 3.1: Receiver deduplication log for duplicate prevention
        self.dedup_log: Optional[ReceiverDedupLog] = None
        self._dedup_initialized = False
        
        # Phase 3.1: ACK sender for acknowledging processed messages
        self.ack_sender: Optional[AckSender] = None
        
        # Phase 3.1: ACK listener for handling incoming ACKs
        self.ack_listener: Optional[AckListener] = None
        
        self._transition_state(LifecycleState.RUNNING)

    async def initialize_outbox(self) -> None:
        """Initialize the durable outbox and replay pending messages.
        
        This should be called during application startup before message processing begins.
        """
        if self._outbox_initialized:
            return
        
        try:
            self.outbox = await get_outbox(root_dir=str(self._outbox_root))
            await self._replay_pending_messages()
            self._outbox_initialized = True
            logger.info(f"Durable outbox initialized at {self._outbox_root}")
        except Exception as exc:
            logger.error(f"Failed to initialize durable outbox: {exc}")
            # Continue without outbox (degraded mode)
            self.outbox = None
    
    async def _replay_pending_messages(self) -> None:
        """Replay messages that were written but not confirmed sent."""
        if not self.outbox:
            return
        
        try:
            pending = await self.outbox.list_pending()
            if not pending:
                return
            
            logger.info(f"Replaying {len(pending)} pending messages from outbox")
            
            for entry in pending:
                try:
                    # Reconstruct envelope from stored data
                    envelope = AgentEnvelope.from_dict(
                        entry.envelope_data,
                        transport=entry.target_transport,
                        default_source=entry.envelope_data.get("source")
                    )
                    
                    # Determine which transports need retry
                    transports_to_retry = []
                    if entry.target_transport == "fanout":
                        # Original was fanout - retry all configured transports
                        transports_to_retry = self._resolve_transports(
                            envelope.target or "unknown", None
                        )
                    else:
                        # Single transport
                        transports_to_retry = [entry.target_transport]
                    
                    # Attempt redelivery
                    agent_id = envelope.target or entry.envelope_data.get("target") or "unknown"
                    await self._deliver_to_transports(agent_id, envelope, transports_to_retry)
                    
                    # Mark as sent after successful replay
                    await self.outbox.mark_sent(entry.entry_id, entry.target_transport)
                    logger.debug(f"Replayed message {entry.message_id} to {agent_id}")
                    
                except Exception as replay_exc:
                    logger.warning(
                        f"Failed to replay message {entry.message_id}: {replay_exc}"
                    )
                    # Continue with next message
                    continue
                    
        except Exception as exc:
            logger.error(f"Outbox replay failed: {exc}")

    async def initialize_dedup_log(self) -> None:
        """Initialize the receiver deduplication log.
        
        This should be called during application startup to enable duplicate detection.
        """
        if self._dedup_initialized:
            return
        
        try:
            dedup_root = Path.cwd() / ".aas" / "reliability"
            self.dedup_log = await get_dedup_log(
                storage_path=dedup_root,
                ttl_hours=168  # 7 days default retention
            )
            self._dedup_initialized = True
            logger.info(f"Receiver dedup log initialized at {dedup_root}")
        except Exception as exc:
            logger.error(f"Failed to initialize receiver dedup log: {exc}")
            # Continue without dedup (degraded mode - may process duplicates)
            self.dedup_log = None

    def _initialize_ack_sender(self) -> None:
        """Initialize the ACK sender and listener for the hive.
        
        The ACK sender is used to acknowledge processed messages back to the sender.
        The ACK listener monitors incoming ACKs and updates the outbox state.
        """
        try:
            # For now, get hive_id from config or use default
            # This would be better integrated with actual hive identity
            hive_id = getattr(self.config, "hive_id", "hive-0")
            
            # Create an ACK sender for the hive
            self.ack_sender = AckSender(
                agent_id="gateway",  # Gateway acts as sender of ACKs
                hive_id=hive_id,
            )
            
            logger.debug("ACK sender initialized")
            
            # Create ACK listener if we have an outbox to update
            if self.outbox:
                import asyncio
                try:
                    loop = asyncio.get_event_loop()
                    self.ack_listener = loop.run_until_complete(
                        create_ack_listener(self.outbox.mark_acked)
                    )
                    logger.debug("ACK listener initialized")
                except RuntimeError:
                    # No event loop yet - will initialize in async context
                    # Schedule initialization for later
                    self.ack_listener = None
                    logger.debug("ACK listener deferred (will initialize in async context)")
            
        except Exception as exc:
            logger.warning(f"Failed to initialize ACK sender/listener: {exc}")
            self.ack_sender = None
            self.ack_listener = None

    async def start(self) -> Dict[str, asyncio.Task]:
        if self._tasks:
            return self._tasks
        if not getattr(self.config, "agent_gateway_enabled", False):
            return {}
        
        # Initialize outbox before starting message processing
        await self.initialize_outbox()
        
        # Initialize dedup log for duplicate prevention
        await self.initialize_dedup_log()
        
        # Initialize ACK sender for acknowledging processed messages
        self._initialize_ack_sender()
        
        self._shutdown.clear()
        tasks: Dict[str, asyncio.Task] = {}
        if getattr(self.config, "agent_file_enabled", False):
            tasks["agent-file"] = asyncio.create_task(
                self._poll_mailbox_root(
                    Path(self.config.agent_mailbox_root), transport="file"
                )
            )
        if getattr(self.config, "agent_git_enabled", False):
            tasks["agent-git"] = asyncio.create_task(
                self._poll_mailbox_root(
                    Path(self.config.agent_git_mailbox_root), transport="git"
                )
            )
        if getattr(self.config, "agent_bus_enabled", False):
            tasks["agent-bus"] = asyncio.create_task(self._bus_listener_loop())
        
        # Add periodic cleanup task for outbox
        if self.outbox:
            tasks["outbox-cleanup"] = asyncio.create_task(self._outbox_cleanup_loop())
        
        self._tasks = tasks
        return tasks

    async def shutdown(self) -> None:
        if self._shutdown.is_set():
            return
        self._shutdown.set()
        tasks = list(self._tasks.values())
        self._tasks = {}
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await self._close_bus()

    def get_status(self) -> Dict[str, Any]:
        """Return AgentGateway status with health protocol integration."""
        enabled = bool(getattr(self.config, "agent_gateway_enabled", False))
        agent_count = len(self._agents)
        inbound_depth = len(self._inbound)
        
        # Determine health status
        if not enabled:
            health_status = HealthStatus.UNHEALTHY
        elif agent_count == 0:
            health_status = HealthStatus.DEGRADED
        else:
            health_status = HealthStatus.HEALTHY
        
        # Build core status payload
        builder = (
            StatusPayloadBuilder("AgentGateway")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("agent_count", agent_count)
            .with_metric("inbound_depth", inbound_depth)
            .with_config("enabled", enabled)
        )
        
        # Add transport configs
        transports = {
            "http": bool(getattr(self.config, "agent_http_enabled", False)),
            "ws": bool(getattr(self.config, "agent_ws_enabled", False)),
            "file": bool(getattr(self.config, "agent_file_enabled", False)),
            "git": bool(getattr(self.config, "agent_git_enabled", False)),
            "bus": bool(getattr(self.config, "agent_bus_enabled", False)),
            "plugin": bool(getattr(self.config, "agent_plugin_enabled", False)),
        }
        for transport, enabled in transports.items():
            builder.with_config(f"transport_{transport}", enabled)
        
        status = builder.build()
        
        # Preserve legacy format for backward compatibility
        status.update({
            "enabled": enabled,
            "transports": transports,
            "agents": {
                agent_id: {
                    "session_id": state.session_id,
                    "mailbox_id": state.mailbox_id,
                    "transports": sorted(state.transports),
                    "last_seen": state.last_seen,
                    "outbox_depth": len(state.outbox),
                    "ws_connected": bool(state.ws),
                }
                for agent_id, state in self._agents.items()
            },
            "inbound_depth": inbound_depth,
        })
        
        # Phase 3.0: Add outbox health metrics
        if self.outbox and self._outbox_initialized:
            try:
                # Get async health check synchronously (safe for status query)
                import asyncio
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If called from async context, schedule for next loop
                    status["outbox"] = {
                        "enabled": True,
                        "initialized": True,
                        "metrics": "async_check_required"
                    }
                else:
                    # Sync context - can run the check
                    health = loop.run_until_complete(self.outbox.health_check())
                    status["outbox"] = {
                        "enabled": True,
                        "initialized": True,
                        "total_messages": health["total_messages"],
                        "pending_messages": health["pending_messages"],
                        "sent_messages": health["sent_messages"],
                        "acked_messages": health["acked_messages"],
                        "oldest_pending_age": health.get("oldest_pending_age"),
                    }
            except Exception as exc:
                logger.debug(f"Failed to get outbox metrics: {exc}")
                status["outbox"] = {
                    "enabled": True,
                    "initialized": True,
                    "error": str(exc)
                }
        else:
            status["outbox"] = {
                "enabled": bool(self.outbox),
                "initialized": self._outbox_initialized
            }
        
        # Phase 3.1: Add dedup log health metrics
        if self.dedup_log and self._dedup_initialized:
            try:
                import asyncio
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    status["dedup"] = {
                        "enabled": True,
                        "initialized": True,
                        "metrics": "async_check_required"
                    }
                else:
                    stats = loop.run_until_complete(self.dedup_log.get_stats())
                    status["dedup"] = {
                        "enabled": True,
                        "initialized": True,
                        "total_messages": stats["total_messages"],
                        "processed_messages": stats["processed_messages"],
                        "pending_messages": stats["pending_messages"],
                    }
            except Exception as exc:
                logger.debug(f"Failed to get dedup log metrics: {exc}")
                status["dedup"] = {
                    "enabled": True,
                    "initialized": True,
                    "error": str(exc)
                }
        else:
            status["dedup"] = {
                "enabled": bool(self.dedup_log),
                "initialized": self._dedup_initialized
            }
        
        return status
    
    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for AgentGateway."""
        enabled = bool(getattr(self.config, "agent_gateway_enabled", False))
        has_agents = len(self._agents) > 0
        is_healthy = enabled and has_agents
        
        return (
            HealthCheckResult(
                status=HealthStatus.HEALTHY if is_healthy else HealthStatus.DEGRADED,
                is_healthy=is_healthy,
                message="AgentGateway operational" if is_healthy else "AgentGateway degraded"
            )
            .add_check("gateway_enabled", enabled)
            .add_check("agents_connected", has_agents)
            .add_check("outbox_initialized", self._outbox_initialized)
            .add_check("dedup_initialized", self._dedup_initialized)
        )

    def check_in(
        self,
        agent_name: str,
        capabilities: Optional[Dict[str, Any]] = None,
        agent_version: Optional[str] = None,
    ) -> str:
        session_id = self.hub.collaboration.check_in(
            agent_name, capabilities=capabilities, agent_version=agent_version
        )
        state = self._get_state(agent_name)
        state.session_id = session_id
        state.last_seen = _iso_now()
        return session_id

    def heartbeat(self, session_id: str) -> None:
        self.hub.collaboration.heartbeat(session_id)

    async def receive_from_agent(
        self,
        data: Dict[str, Any],
        *,
        transport: str,
        agent_id: Optional[str] = None,
    ) -> AgentEnvelope:
        if agent_id:
            data = dict(data)
            # Do not overwrite `source` for comm envelopes (they may have a structured
            # source object). For true agent envelopes, `source` is expected.
            if not (
                isinstance(data, dict)
                and any(
                    key in data
                    for key in (
                        "schemaName",
                        "schemaVersion",
                        "eventType",
                        "event_type",
                        "topic",
                        "traceId",
                        "trace_id",
                        "emittedUtc",
                        "emitted_utc",
                    )
                )
            ):
                data["source"] = agent_id
            data["agent_id"] = agent_id

        data = self._normalize_inbound_agent_data(
            data,
            transport=transport,
            default_source=agent_id,
            default_target=None,
        )
        envelope = AgentEnvelope.from_dict(
            data, transport=transport, default_source=agent_id
        )
        
        # Phase 3.1: Check for duplicate messages using receiver dedup log
        if self.dedup_log:
            is_dup = await self.dedup_log.is_duplicate(envelope.message_id)
            if is_dup:
                logger.debug(
                    f"Duplicate message detected: {envelope.message_id} from {envelope.source} "
                    f"on {transport} - skipping processing"
                )
                return envelope  # Return envelope but don't queue it
            
            # Record as newly received
            try:
                await self.dedup_log.record_received(
                    envelope.message_id,
                    source_topic=envelope.topic or transport,
                    received_utc=envelope.emitted_utc or _iso_now()
                )
            except Exception as dedup_exc:
                logger.warning(f"Failed to record message in dedup log: {dedup_exc}")
                # Continue processing despite dedup logging failure (degraded mode)
        
        state = self._get_state(envelope.source)
        state.transports.add(transport)
        state.last_seen = _iso_now()
        metadata = data.get("metadata") if isinstance(data, dict) else None
        if not isinstance(metadata, dict):
            metadata = {}
        session_id = data.get("session_id") or metadata.get("session_id")
        session_id = session_id or state.session_id
        if session_id:
            state.session_id = session_id
            with _suppress_errors("agent heartbeat"):
                self.hub.collaboration.heartbeat(session_id)
        else:
            self._auto_check_in(envelope.source, data, state)
        self._queue_inbound(envelope)
        self._emit_event(envelope)
        return envelope

    def _normalize_inbound_agent_data(
        self,
        data: Dict[str, Any],
        *,
        transport: str,
        default_source: Optional[str],
        default_target: Optional[str],
    ) -> Dict[str, Any]:
        """Normalize inbound agent payloads before building an AgentEnvelope.

        Supports:
        - agent envelopes (message_id/timestamp/source/message_type/payload)
        - comm envelopes (EventEnvelope/HiveCommEnvelope dicts)

        For comm envelopes, we wrap them into an AgentEnvelope-shaped dict so
        message_id and timestamp are preserved across file/git/bus ingress.
        """

        if not isinstance(data, dict):
            return {"payload": {"raw": str(data)}, "transport": transport}

        # If it already looks like an agent envelope, normalize the inner payload if it
        # looks like a comm envelope.
        if (
            ("message_type" in data or "type" in data)
            and ("payload" in data or "data" in data)
            and ("timestamp" in data or "message_id" in data or "id" in data)
        ):
            payload = data.get("payload")
            if isinstance(payload, dict) and any(
                key in payload
                for key in (
                    "schemaName",
                    "schemaVersion",
                    "eventType",
                    "event_type",
                    "topic",
                    "traceId",
                    "trace_id",
                    "emittedUtc",
                    "emitted_utc",
                    "correlationId",
                    "correlation_id",
                )
            ):
                normalized = normalize_comm_envelope(payload)
                data = dict(data)
                data["payload"] = normalized
                # Adopt comm envelope timestamp/id if missing.
                data.setdefault("message_id", normalized.get("message_id"))
                data.setdefault("timestamp", normalized.get("emitted_utc"))
                meta = data.get("metadata")
                if not isinstance(meta, dict):
                    meta = {}
                meta.setdefault("trace_id", normalized.get("trace_id"))
                if normalized.get("correlation_id") is not None:
                    meta.setdefault("correlation_id", normalized.get("correlation_id"))
                data["metadata"] = meta
            return data

        # If it looks like a comm envelope, wrap it.
        if any(
            key in data
            for key in (
                "schemaName",
                "schemaVersion",
                "eventType",
                "event_type",
                "topic",
                "traceId",
                "trace_id",
                "emittedUtc",
                "emitted_utc",
            )
        ):
            normalized = normalize_comm_envelope(data)
            validate_inbound_or_log(normalized, context=f"agent-gateway:{transport}")
            src_obj = normalized.get("source")
            src_dict = src_obj if isinstance(src_obj, dict) else {}
            source = (
                normalized.get("module_id")
                or src_dict.get("plugin")
                or src_dict.get("component")
                or default_source
                or "unknown"
            )
            message_type = normalized.get("kind") or "event"
            return {
                "message_id": normalized.get("message_id"),
                "timestamp": normalized.get("emitted_utc"),
                "source": source,
                "target": default_target,
                "transport": transport,
                "message_type": message_type,
                "payload": normalized,
                "metadata": {
                    "trace_id": normalized.get("trace_id"),
                    "correlation_id": normalized.get("correlation_id"),
                    "ingress_transport": transport,
                },
            }

        return data

    async def send_to_agent(
        self,
        agent_id: str,
        payload: Dict[str, Any],
        *,
        message_type: str = "message",
        transports: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentEnvelope:
        if transports and isinstance(transports, str):
            transports = [transports]
        envelope = AgentEnvelope(
            message_id=_new_message_id(),
            timestamp=_iso_now(),
            source="hub",
            target=agent_id,
            transport="hub",
            message_type=message_type,
            payload=payload,
            metadata=metadata or {},
        )
        
        # Phase 3.0: Write to outbox BEFORE sending for durability
        outbox_entry = None
        if self.outbox:
            try:
                # Determine target transport for outbox tracking
                resolved = self._resolve_transports(agent_id, transports)
                target_transport = resolved[0] if len(resolved) == 1 else "fanout"
                
                # Write to outbox (persists to disk)
                outbox_entry = await self.outbox.write_message(
                    envelope.to_dict(),
                    target_transport=target_transport
                )
            except Exception as exc:
                logger.warning(f"Failed to write to outbox: {exc}")
                # Continue with send even if outbox write fails (degraded mode)
        
        queue_http = transports is None or "http" in transports
        if queue_http and getattr(self.config, "agent_http_enabled", False):
            self._queue_outbound(agent_id, envelope)
        resolved = self._resolve_transports(agent_id, transports)
        await self._deliver_to_transports(agent_id, envelope, resolved)
        
        # Phase 3.0: Mark as sent after successful delivery
        if outbox_entry and self.outbox:
            try:
                target_transport = resolved[0] if len(resolved) == 1 else "fanout"
                await self.outbox.mark_sent(outbox_entry.entry_id, target_transport)
            except Exception as exc:
                logger.warning(f"Failed to mark outbox entry as sent: {exc}")
        
        return envelope

    async def poll_outbound(
        self, agent_id: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        state = self._get_state(agent_id)
        messages = []
        for _ in range(min(limit, len(state.outbox))):
            messages.append(state.outbox.popleft().to_dict())
        return messages

    async def drain_inbound(self, limit: int = 100) -> List[Dict[str, Any]]:
        messages = []
        for _ in range(min(limit, len(self._inbound))):
            messages.append(self._inbound.popleft().to_dict())
        return messages
    
    async def handle_message_ack(self, message_id: str) -> bool:
        """Handle acknowledgment of message delivery from receiver.
        
        Args:
            message_id: The message_id being acknowledged
            
        Returns:
            True if ACK was processed, False if outbox not available
        """
        if not self.outbox:
            return False
        
        try:
            await self.outbox.mark_acked(message_id)
            logger.debug(f"Message {message_id} acknowledged")
            return True
        except Exception as exc:
            logger.warning(f"Failed to process ACK for {message_id}: {exc}")
            return False
    
    async def mark_message_processed(self, message_id: str) -> bool:
        """Mark a message as successfully processed in the dedup log.
        
        Called after a message has been fully processed by the receiving agent.
        
        Args:
            message_id: The message_id that was processed
            
        Returns:
            True if marked successfully, False if dedup log not available
        """
        if not self.dedup_log:
            return False
        
        try:
            await self.dedup_log.mark_processed(message_id)
            logger.debug(f"Message {message_id} marked as processed in dedup log")
            return True
        except Exception as exc:
            logger.warning(f"Failed to mark message {message_id} as processed: {exc}")
            return False
    
    async def handle_ack_envelope(self, envelope: Dict[str, Any]) -> bool:
        """Handle an incoming ACK envelope from a receiver.
        
        This method:
        1. Validates the ACK envelope structure
        2. Updates the outbox to mark message as acked
        3. Logs ACK receipt for observability
        
        Args:
            envelope: The ACK envelope dict containing payload with
                     original_message_id, original_topic, ack_status, etc.
            
        Returns:
            True if ACK was processed successfully, False otherwise
        """
        if not self.ack_listener:
            # Create listener on first use if not already initialized
            if self.outbox:
                try:
                    self.ack_listener = await create_ack_listener(self.outbox.mark_acked)
                    logger.debug("ACK listener created on demand")
                except Exception as exc:
                    logger.warning(f"Failed to create ACK listener: {exc}")
                    return False
            else:
                logger.warning("Cannot handle ACK: no outbox initialized")
                return False
        
        try:
            return await self.ack_listener.handle_ack_envelope(envelope)
        except Exception as exc:
            logger.warning(f"Error handling ACK envelope: {exc}")
            return False
    
    async def cleanup_outbox(
        self, 
        acked_retention_hours: int = 24,
        expired_retention_hours: int = 168
    ) -> Dict[str, int]:
        """Clean up old messages from the outbox.
        
        Args:
            acked_retention_hours: Remove acked messages older than this (default 24h)
            expired_retention_hours: Remove expired messages older than this (default 7d)
            
        Returns:
            Dict with counts of cleaned messages
        """
        if not self.outbox:
            return {"acked_cleaned": 0, "expired_cleaned": 0}
        
        try:
            acked_cleaned = await self.outbox.cleanup_acked(
                older_than_hours=acked_retention_hours
            )
            expired_cleaned = await self.outbox.cleanup_expired(
                older_than_hours=expired_retention_hours
            )
            
            if acked_cleaned > 0 or expired_cleaned > 0:
                logger.debug(
                    f"Outbox cleanup: {acked_cleaned} acked, {expired_cleaned} expired"
                )
            
            return {
                "acked_cleaned": acked_cleaned,
                "expired_cleaned": expired_cleaned
            }
        except Exception as exc:
            logger.warning(f"Outbox cleanup failed: {exc}")
            return {"acked_cleaned": 0, "expired_cleaned": 0}
    
    async def cleanup_dedup_log(self, ttl_hours: int = 168) -> int:
        """Clean up old entries from the dedup log.
        
        Args:
            ttl_hours: Remove entries older than this (default 7 days = 168 hours)
            
        Returns:
            Count of entries cleaned up
        """
        if not self.dedup_log:
            return 0
        
        try:
            count = await self.dedup_log.cleanup_old(older_than_hours=ttl_hours)
            if count > 0:
                logger.debug(f"Dedup log cleanup: {count} entries removed")
            return count
        except Exception as exc:
            logger.warning(f"Dedup log cleanup failed: {exc}")
            return 0
    
    async def _outbox_cleanup_loop(self) -> None:
        """Periodic cleanup task for the outbox and dedup log."""
        # Default cleanup every 6 hours
        interval_seconds = int(
            getattr(self.config, "outbox_cleanup_interval", 6 * 3600)
        )
        
        while not self._shutdown.is_set():
            try:
                await asyncio.wait_for(
                    self._shutdown.wait(), 
                    timeout=interval_seconds
                )
                break  # Shutdown signaled
            except asyncio.TimeoutError:
                # Time to clean up
                try:
                    await self.cleanup_outbox()
                    await self.cleanup_dedup_log()
                except Exception as exc:
                    logger.warning(f"Outbox/dedup cleanup loop error: {exc}")

    async def register_ws(self, agent_id: str, websocket: Any) -> None:
        state = self._get_state(agent_id)
        state.ws = websocket
        state.transports.add("ws")
        state.last_seen = _iso_now()

    def unregister_ws(self, agent_id: str) -> None:
        state = self._get_state(agent_id)
        if state.ws is not None:
            state.ws = None

    def _get_state(self, agent_id: str) -> AgentState:
        if agent_id not in self._agents:
            self._agents[agent_id] = AgentState(
                agent_id=agent_id, mailbox_id=_sanitize_agent_id(agent_id)
            )
        return self._agents[agent_id]

    def _auto_check_in(
        self, agent_id: str, data: Dict[str, Any], state: AgentState
    ) -> None:
        if not getattr(self.config, "agent_gateway_auto_checkin", True):
            return
        metadata = data.get("metadata") if isinstance(data, dict) else None
        if not isinstance(metadata, dict):
            metadata = {}
        capabilities = data.get("capabilities") or metadata.get("capabilities")
        agent_version = (
            data.get("agent_version")
            or data.get("version")
            or metadata.get("agent_version")
        )
        try:
            session_id = self.hub.collaboration.check_in(
                agent_id, capabilities=capabilities, agent_version=agent_version
            )
            state.session_id = session_id
        except Exception as exc:
            logger.warning(f"Agent auto check-in failed for {agent_id}: {exc}")

    def _queue_inbound(self, envelope: AgentEnvelope) -> None:
        if len(self._inbound) >= int(getattr(self.config, "agent_queue_limit", 200)):
            self._inbound.popleft()
        self._inbound.append(envelope)

    def _queue_outbound(self, agent_id: str, envelope: AgentEnvelope) -> None:
        state = self._get_state(agent_id)
        limit = int(getattr(self.config, "agent_queue_limit", 200))
        if len(state.outbox) >= limit:
            state.outbox.popleft()
        state.outbox.append(envelope)

    def _emit_event(self, envelope: AgentEnvelope) -> None:
        if not hasattr(self.hub, "events"):
            return
        try:
            trace_id: Optional[str] = None
            correlation_id: Optional[str] = None

            inner = envelope.payload if isinstance(envelope.payload, dict) else None
            if isinstance(inner, dict) and any(
                key in inner
                for key in (
                    "schemaName",
                    "schemaVersion",
                    "eventType",
                    "event_type",
                    "topic",
                    "traceId",
                    "trace_id",
                    "emittedUtc",
                    "emitted_utc",
                    "correlationId",
                    "correlation_id",
                )
            ):
                normalized = normalize_comm_envelope(inner)
                trace_id = normalized.get("trace_id")
                correlation_id = normalized.get("correlation_id")

            if not trace_id and isinstance(envelope.metadata, dict):
                trace_id = envelope.metadata.get("trace_id") or envelope.metadata.get(
                    "traceId"
                )
            if not correlation_id and isinstance(envelope.metadata, dict):
                correlation_id = envelope.metadata.get(
                    "correlation_id"
                ) or envelope.metadata.get("correlationId")

            # Ensure agent messages have a stable trace in the hub even when the
            # upstream transport doesn't provide one.
            if not trace_id:
                trace_id = envelope.message_id

            self.hub.events.emit(
                "agent.message",
                envelope.to_dict(),
                source_component="agent-gateway",
                source_plugin=envelope.source,
                trace_id=trace_id,
                correlation_id=correlation_id,
            )
        except Exception as exc:
            logger.debug(f"Agent gateway event emit failed: {exc}")

    def _normalize_outbound_agent_data(
        self, envelope: AgentEnvelope, *, transport: str
    ) -> Dict[str, Any]:
        data_any: Any = envelope.to_dict()
        data: Dict[str, Any] = (
            data_any
            if isinstance(data_any, dict)
            else {"payload": {"raw": str(data_any)}}
        )
        norm_any: Any = self._normalize_inbound_agent_data(
            data,
            transport=transport,
            default_source=envelope.source,
            default_target=envelope.target,
        )
        if not isinstance(norm_any, dict):
            data = {"payload": {"raw": str(norm_any)}}
        else:
            data = norm_any
        data["transport"] = transport
        meta: Any = data.get("metadata")
        if not isinstance(meta, dict):
            meta = {}
        meta.setdefault("egress_transport", transport)
        data["metadata"] = meta
        return data

    def _resolve_transports(
        self, agent_id: str, transports: Optional[List[str]]
    ) -> List[str]:
        enabled = {
            "http": getattr(self.config, "agent_http_enabled", False),
            "ws": getattr(self.config, "agent_ws_enabled", False),
            "file": getattr(self.config, "agent_file_enabled", False),
            "git": getattr(self.config, "agent_git_enabled", False),
            "bus": getattr(self.config, "agent_bus_enabled", False),
            "plugin": getattr(self.config, "agent_plugin_enabled", False),
        }
        if transports and isinstance(transports, str):
            transports = [transports]
        if transports:
            return [t for t in transports if enabled.get(t)]
        if getattr(self.config, "agent_gateway_fanout", False):
            return [t for t, on in enabled.items() if on and t != "http"]
        state = self._agents.get(agent_id)
        if state and state.transports:
            return [t for t in state.transports if enabled.get(t)]
        return [t for t, on in enabled.items() if on and t != "http"]

    async def _deliver_to_transports(
        self, agent_id: str, envelope: AgentEnvelope, transports: List[str]
    ) -> None:
        tasks = []
        for transport in transports:
            if transport == "ws":
                tasks.append(self._send_ws(agent_id, envelope))
            elif transport == "file":
                self._write_mailbox_message(
                    Path(self.config.agent_mailbox_root), agent_id, envelope
                )
            elif transport == "git":
                self._write_mailbox_message(
                    Path(self.config.agent_git_mailbox_root), agent_id, envelope
                )
            elif transport == "bus":
                tasks.append(self._publish_bus(envelope))
            elif transport == "plugin":
                tasks.append(self._send_plugin(agent_id, envelope))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _send_ws(self, agent_id: str, envelope: AgentEnvelope) -> None:
        state = self._agents.get(agent_id)
        if not state or not state.ws:
            return
        try:
            data = self._normalize_outbound_agent_data(envelope, transport="ws")
            if not validate_outbound_or_log(data, context="agent-gateway:ws"):
                return
            await state.ws.send_text(
                json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            )
        except Exception as exc:
            logger.warning(f"WS send failed for {agent_id}: {exc}")
            state.ws = None

    def _write_mailbox_message(
        self, root: Path, agent_id: str, envelope: AgentEnvelope
    ) -> None:
        try:
            state = self._get_state(agent_id)
            inbox_dir = root / state.mailbox_id / "inbox"
            inbox_dir.mkdir(parents=True, exist_ok=True)
            safe_timestamp = str(envelope.timestamp).replace(":", "-")
            filename = f"{safe_timestamp}-{envelope.message_id}.json"
            tmp_path = inbox_dir / f".{filename}.tmp"
            # Best-effort transport label.
            transport = "git" if "git" in str(root).lower() else "file"
            data = self._normalize_outbound_agent_data(envelope, transport=transport)
            payload = json.dumps(data, ensure_ascii=True, indent=2)
            tmp_path.write_text(payload, encoding="utf-8")
            tmp_path.rename(inbox_dir / filename)
        except Exception as exc:
            logger.warning(f"Failed to write {root} mailbox for {agent_id}: {exc}")

    async def _poll_mailbox_root(self, root: Path, transport: str) -> None:
        try:
            root.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            logger.warning(f"Failed to initialize {transport} mailbox root: {exc}")
            return
        interval = int(getattr(self.config, "agent_poll_interval", 3))
        while not self._shutdown.is_set():
            try:
                await self._scan_mailbox_root(root, transport)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning(f"{transport} mailbox scan failed: {exc}")
            try:
                await asyncio.wait_for(self._shutdown.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue

    async def _scan_mailbox_root(self, root: Path, transport: str) -> None:
        for agent_dir in sorted(p for p in root.iterdir() if p.is_dir()):
            outbox = agent_dir / "outbox"
            if not outbox.exists():
                continue
            processed = agent_dir / "processed"
            failed = agent_dir / "failed"
            processed.mkdir(parents=True, exist_ok=True)
            failed.mkdir(parents=True, exist_ok=True)
            for path in sorted(outbox.glob("*.json")):
                try:
                    raw = path.read_text(encoding="utf-8")
                    data = json.loads(raw)
                except Exception as exc:
                    logger.warning(f"Failed to read agent mailbox {path}: {exc}")
                    _safe_move(path, failed / path.name)
                    continue
                envelope = AgentEnvelope.from_dict(
                    data, transport=transport, default_source=agent_dir.name
                )
                await self.receive_from_agent(
                    envelope.to_dict(), transport=transport, agent_id=envelope.source
                )
                _safe_move(path, processed / path.name)

    async def _send_plugin(self, agent_id: str, envelope: AgentEnvelope) -> None:
        try:
            if not self.hub or not self.hub.plugin_runtime:
                return
            data = self._normalize_outbound_agent_data(envelope, transport="plugin")
            if not validate_outbound_or_log(data, context="agent-gateway:plugin"):
                return
            await self.hub.plugin_runtime.invoke_command(
                agent_id, "agent.message", {"message": data}
            )
        except Exception as exc:
            logger.warning(f"Plugin transport failed for {agent_id}: {exc}")

    async def _bus_listener_loop(self) -> None:
        if not getattr(self.config, "agent_bus_url", None):
            logger.warning("Agent bus enabled but no AGENT_BUS_URL configured")
            return
        interval = int(getattr(self.config, "agent_poll_interval", 3))
        while not self._shutdown.is_set():
            ok = await self._ensure_bus_client()
            if not ok:
                try:
                    await asyncio.wait_for(self._shutdown.wait(), timeout=interval)
                except asyncio.TimeoutError:
                    continue
                break
            await self._shutdown.wait()
        await self._close_bus()

    async def _ensure_bus_client(self) -> bool:
        if not self._bus_available:
            return False
        if self._bus_client is not None:
            return True
        try:
            nats_mod: Any = importlib.import_module("nats")
            aio_mod = getattr(nats_mod, "aio", None)
            client_mod = getattr(aio_mod, "client", None)
            client_cls = getattr(client_mod, "Client", None)
            if client_cls is None:
                raise ImportError("nats client missing")
        except Exception:
            logger.warning("nats-py not installed; agent bus disabled")
            self._bus_available = False
            return False

        try:
            client: Any = client_cls()
            connect_kwargs: Dict[str, Any] = {}
            connect_kwargs["servers"] = [self.config.agent_bus_url]
            token = _resolve_secret(getattr(self.config, "agent_bus_token", None))
            if token:
                connect_kwargs["token"] = token
            await cast(Any, client).connect(**connect_kwargs)
        except Exception as exc:
            logger.warning(f"Agent bus connection failed: {exc}")
            return False

        async def _handle_message(msg):
            try:
                data = json.loads(msg.data.decode("utf-8"))
            except Exception as exc:
                logger.warning(f"Agent bus payload parse failed: {exc}")
                return
            await self.receive_from_agent(data, transport="bus")

        subject = self.config.agent_bus_subject
        try:
            self._bus_subscription = await cast(Any, client).subscribe(
                subject, cb=_handle_message
            )
        except Exception as exc:
            logger.warning(f"Agent bus subscribe failed: {exc}")
            return False
        self._bus_client = client
        logger.info(f"Agent bus connected: {self.config.agent_bus_url} ({subject})")
        return True

    async def _publish_bus(self, envelope: AgentEnvelope) -> None:
        if not getattr(self.config, "agent_bus_url", None):
            return
        ok = await self._ensure_bus_client()
        if not ok or not self._bus_client:
            return
        try:
            data_any: Any = envelope.to_dict()
            # Normalize comm envelopes carried as agent payloads.
            data_any = self._normalize_inbound_agent_data(
                cast(Dict[str, Any], data_any) if isinstance(data_any, dict) else {},
                transport="bus",
                default_source=envelope.source,
                default_target=envelope.target,
            )

            data: Dict[str, Any]
            if not isinstance(data_any, dict):
                data = {"payload": {"raw": str(data_any)}}
            else:
                data = data_any
            data["transport"] = "bus"
            meta = data.get("metadata")
            if not isinstance(meta, dict):
                meta = {}
            meta.setdefault("egress_transport", "bus")
            data["metadata"] = meta

            if not validate_outbound_or_log(data, context="agent-gateway:bus"):
                return

            payload = json.dumps(
                data, ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            await cast(Any, self._bus_client).publish(
                self.config.agent_bus_subject, payload
            )
        except Exception as exc:
            logger.warning(f"Agent bus publish failed: {exc}")

    async def _close_bus(self) -> None:
        if self._bus_client is None:
            return
        try:
            await cast(Any, self._bus_client).drain()
        except Exception as exc:
            logger.warning(f"Agent bus drain failed: {exc}")
        self._bus_client = None
        self._bus_subscription = None


class _suppress_errors:
    def __init__(self, label: str) -> None:
        self.label = label

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type, exc, _tb) -> bool:
        if exc:
            logger.debug(f"{self.label} failed: {exc}")
        return True


def _new_message_id() -> str:
    return f"msg-{uuid.uuid4().hex[:12]}"


def _safe_move(src: Path, dst: Path) -> None:
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
    except Exception as exc:
        logger.warning(f"Failed to move mailbox file {src} -> {dst}: {exc}")


def _sanitize_agent_id(agent_id: str) -> str:
    safe = []
    for ch in str(agent_id):
        if ch.isalnum() or ch in ("-", "_", "."):
            safe.append(ch)
        elif ch.isspace():
            safe.append("-")
    cleaned = "".join(safe).strip(".")
    return cleaned or "agent"


def _resolve_secret(value: Any) -> Optional[str]:
    if value is None:
        return None
    if hasattr(value, "get_secret_value"):
        try:
            return value.get_secret_value()
        except Exception:
            return None
    return str(value)
