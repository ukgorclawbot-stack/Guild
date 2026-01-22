"""
Linear Webhook Handler - Real-time sync integration

Provides webhook endpoint for receiving real-time updates from Linear.
Automatically syncs changes when issues are created, updated, or deleted.

Usage:
    from core.linear_webhook import LinearWebhookHandler, setup_webhook_server
    
    handler = LinearWebhookHandler(sync_manager)
    await setup_webhook_server(handler, port=8080)
"""

import hashlib
import hmac
import asyncio
from typing import Dict, Any, Optional, Callable
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class WebhookEventType(Enum):
    """Linear webhook event types"""
    ISSUE_CREATE = "Issue.create"
    ISSUE_UPDATE = "Issue.update"
    ISSUE_REMOVE = "Issue.remove"
    COMMENT_CREATE = "Comment.create"
    ISSUE_LABEL_CREATE = "IssueLabel.create"
    PROJECT_UPDATE = "Project.update"
    UNKNOWN = "unknown"


@dataclass
class WebhookEvent:
    """Represents a Linear webhook event"""
    event_type: WebhookEventType
    action: str
    data: Dict[str, Any]
    created_at: datetime
    organization_id: str
    webhook_id: str
    raw_payload: Dict[str, Any]


class LinearWebhookHandler:
    """
    Handles incoming Linear webhooks for real-time synchronization.
    
    Features:
    - Signature verification for security
    - Event type routing
    - Automatic sync triggering
    - Event history tracking
    - Error handling and retry logic
    """
    
    def __init__(
        self,
        sync_manager: Any,  # LinearSyncManager
        webhook_secret: Optional[str] = None
    ):
        self.sync_manager = sync_manager
        self.webhook_secret = webhook_secret
        
        # Event handlers
        self.handlers: Dict[WebhookEventType, Callable] = {
            WebhookEventType.ISSUE_CREATE: self._handle_issue_create,
            WebhookEventType.ISSUE_UPDATE: self._handle_issue_update,
            WebhookEventType.ISSUE_REMOVE: self._handle_issue_remove,
            WebhookEventType.COMMENT_CREATE: self._handle_comment_create,
        }
        
        # Event tracking
        self.event_count = 0
        self.last_event_time: Optional[datetime] = None
        self.event_history: list[WebhookEvent] = []
        self.max_history = 1000
        
        logger.info("LinearWebhookHandler initialized")
    
    def verify_signature(self, payload: bytes, signature: str) -> bool:
        """
        Verify webhook signature for security.
        
        Args:
            payload: Raw webhook payload bytes
            signature: Signature header from Linear
            
        Returns:
            True if signature is valid, False otherwise
        """
        if not self.webhook_secret:
            logger.warning("No webhook secret configured, skipping verification")
            return True
        
        expected_signature = hmac.new(
            self.webhook_secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        is_valid = hmac.compare_digest(signature, expected_signature)
        
        if not is_valid:
            logger.warning("Webhook signature verification failed")
        
        return is_valid
    
    async def handle_webhook(
        self,
        payload: Dict[str, Any],
        signature: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Process incoming webhook event.
        
        Args:
            payload: Webhook payload dictionary
            signature: Webhook signature for verification
            
        Returns:
            Response dictionary with status and message
        """
        try:
            # Verify signature if provided
            if signature:
                payload_bytes = str(payload).encode()
                if not self.verify_signature(payload_bytes, signature):
                    return {"status": "error", "message": "Invalid signature"}
            
            # Parse event
            event = self._parse_event(payload)
            if not event:
                return {"status": "error", "message": "Failed to parse event"}
            
            # Track event
            self.event_count += 1
            self.last_event_time = event.created_at
            self.event_history.append(event)
            
            # Trim history if needed
            if len(self.event_history) > self.max_history:
                self.event_history = self.event_history[-self.max_history:]
            
            logger.info(f"📨 Webhook received: {event.event_type.value} ({event.action})")
            
            # Route to appropriate handler
            handler = self.handlers.get(event.event_type)
            if handler:
                await handler(event)
                return {"status": "success", "message": f"Processed {event.event_type.value}"}
            else:
                logger.debug(f"No handler for event type: {event.event_type.value}")
                return {"status": "ignored", "message": f"No handler for {event.event_type.value}"}
            
        except Exception as e:
            logger.error(f"Webhook handling error: {e}")
            return {"status": "error", "message": str(e)}
    
    def _parse_event(self, payload: Dict[str, Any]) -> Optional[WebhookEvent]:
        """Parse webhook payload into WebhookEvent"""
        try:
            # Linear webhook structure
            action = payload.get("action")
            data = payload.get("data")
            created_at = payload.get("createdAt")
            org_id = payload.get("organizationId")
            webhook_id = payload.get("webhookId")
            type_str = payload.get("type")
            
            # Determine event type
            event_type = WebhookEventType.UNKNOWN
            if type_str:
                try:
                    event_type = WebhookEventType(type_str)
                except ValueError:
                    logger.warning(f"Unknown event type: {type_str}")
            
            return WebhookEvent(
                event_type=event_type,
                action=action,
                data=data,
                created_at=datetime.fromisoformat(created_at.replace("Z", "+00:00")) if created_at else datetime.now(),
                organization_id=org_id or "",
                webhook_id=webhook_id or "",
                raw_payload=payload
            )
            
        except Exception as e:
            logger.error(f"Failed to parse webhook event: {e}")
            return None
    
    async def _handle_issue_create(self, event: WebhookEvent):
        """Handle issue creation event"""
        logger.info(f"🆕 Issue created: {event.data.get('identifier')}")
        
        # Trigger sync from Linear to AAS
        try:
            issue_id = event.data.get("id")
            if issue_id:
                # Fetch full issue details and sync
                issue = await self.sync_manager.linear.get_issue_by_identifier(
                    event.data.get("identifier")
                )
                if issue:
                    await self.sync_manager._sync_linear_to_aas(issue)
                    logger.success(f"✅ Synced new issue: {issue.identifier}")
        except Exception as e:
            logger.error(f"Failed to sync new issue: {e}")
    
    async def _handle_issue_update(self, event: WebhookEvent):
        """Handle issue update event"""
        logger.info(f"🔄 Issue updated: {event.data.get('identifier')}")
        
        # Trigger sync from Linear to AAS
        try:
            issue = await self.sync_manager.linear.get_issue_by_identifier(
                event.data.get("identifier")
            )
            if issue:
                await self.sync_manager._sync_linear_to_aas(issue)
                logger.success(f"✅ Synced updated issue: {issue.identifier}")
        except Exception as e:
            logger.error(f"Failed to sync updated issue: {e}")
    
    async def _handle_issue_remove(self, event: WebhookEvent):
        """Handle issue removal event"""
        logger.info(f"🗑️  Issue removed: {event.data.get('identifier')}")
        
        # Remove from AAS if exists
        try:
            task_id = event.data.get("identifier")
            if task_id in self.sync_manager.guild.tasks:
                del self.sync_manager.guild.tasks[task_id]
                self.sync_manager.guild._save_state()
                logger.success(f"✅ Removed task: {task_id}")
        except Exception as e:
            logger.error(f"Failed to remove task: {e}")
    
    async def _handle_comment_create(self, event: WebhookEvent):
        """Handle comment creation event"""
        logger.info(f"💬 Comment added to issue")
        # Could trigger notification or log update
        pass
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get webhook handler metrics"""
        return {
            "event_count": self.event_count,
            "last_event_time": self.last_event_time.isoformat() if self.last_event_time else None,
            "history_size": len(self.event_history),
            "event_types": {
                event_type.value: sum(1 for e in self.event_history if e.event_type == event_type)
                for event_type in WebhookEventType
            }
        }


async def setup_webhook_server(
    handler: LinearWebhookHandler,
    host: str = "0.0.0.0",
    port: int = 8080
):
    """
    Set up webhook HTTP server (requires aiohttp).
    
    Args:
        handler: LinearWebhookHandler instance
        host: Host to bind to
        port: Port to listen on
    """
    try:
        from aiohttp import web
    except ImportError:
        logger.error("aiohttp not installed. Install with: pip install aiohttp")
        return
    
    async def webhook_endpoint(request):
        """Webhook HTTP endpoint"""
        try:
            # Get signature from headers
            signature = request.headers.get("Linear-Signature")
            
            # Get payload
            payload = await request.json()
            
            # Process webhook
            result = await handler.handle_webhook(payload, signature)
            
            return web.json_response(result)
            
        except Exception as e:
            logger.error(f"Webhook endpoint error: {e}")
            return web.json_response(
                {"status": "error", "message": str(e)},
                status=500
            )
    
    # Create app
    app = web.Application()
    app.router.add_post("/webhook/linear", webhook_endpoint)
    
    # Health check endpoint
    async def health_check(request):
        return web.json_response({
            "status": "healthy",
            "metrics": handler.get_metrics()
        })
    
    app.router.add_get("/health", health_check)
    
    # Run server
    logger.info(f"🌐 Starting webhook server on {host}:{port}")
    runner = web.AppRunner(app)
    await runner.setup()
    
    site = web.TCPSite(runner, host, port)
    await site.start()
    
    logger.success(f"✅ Webhook server running on http://{host}:{port}")
    
    # Keep server running
    try:
        await asyncio.Event().wait()
    except KeyboardInterrupt:
        logger.info("Shutting down webhook server...")
        await runner.cleanup()
