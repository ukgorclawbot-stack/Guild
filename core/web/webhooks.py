from typing import Dict, Any
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_webhook_routes(app: FastAPI, hub: ManagerHub):
    @app.post("/webhook/execute")
    async def webhook_execute(request: Request):
        try:
            payload = await request.json()
            # Standard envelope fields: kind, topic, message_id, trace_id, emitted_utc
            kind = payload.get("kind", "webhook_event")
            topic = payload.get("topic", "default")

            logger.info(f"Received webhook: {kind} on topic {topic}")

            # Routing logic based on topic/kind
            if topic == "task_update":
                # Handle task update
                pass

            if hub.ws:
                await hub.ws.broadcast({
                    "event_type": "WEBHOOK_RECEIVED",
                    "kind": kind,
                    "topic": topic,
                    "payload": payload
                })

            return {"status": "accepted", "kind": kind, "topic": topic}
        except Exception as e:
            logger.error(f"Webhook execution failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
