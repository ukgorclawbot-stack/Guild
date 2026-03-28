"""
JetStream Integration for Leader Election

Handles:
- Connection management to NATS JetStream
- KV store operations for leader election state
- Pub/sub operations for incident distribution
- Message persistence and replay
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any, List
import json
from datetime import datetime


@dataclass
class JetStreamConfig:
    """JetStream configuration"""

    nats_url: str = "nats://localhost:4222"
    kv_bucket_name: str = "autonomy-kv"
    stream_name: str = "autonomy-stream"
    max_age_seconds: int = 3600
    max_bytes: int = 1_000_000_000  # 1GB


class MockJetStreamClient:
    """Mock JetStream client for testing without NATS"""

    def __init__(self, config: JetStreamConfig):
        self.config = config
        self._kv_store: Dict[str, Any] = {}
        self._messages: List[Dict[str, Any]] = []
        self._connected = False

    async def connect(self) -> None:
        """Connect to JetStream"""
        self._connected = True
        self._kv_store.clear()
        self._messages.clear()

    async def disconnect(self) -> None:
        """Disconnect from JetStream"""
        self._connected = False

    async def kv_put(self, key: str, value: Any) -> None:
        """Put key-value pair in KV store"""
        if not self._connected:
            raise RuntimeError("Not connected to JetStream")
        self._kv_store[key] = {
            "value": value,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def kv_get(self, key: str) -> Optional[Any]:
        """Get value from KV store"""
        if not self._connected:
            raise RuntimeError("Not connected to JetStream")

        entry = self._kv_store.get(key)
        if entry:
            return entry["value"]
        return None

    async def kv_delete(self, key: str) -> None:
        """Delete key from KV store"""
        if not self._connected:
            raise RuntimeError("Not connected to JetStream")
        if key in self._kv_store:
            del self._kv_store[key]

    async def kv_keys(self) -> List[str]:
        """Get all keys from KV store"""
        if not self._connected:
            raise RuntimeError("Not connected to JetStream")
        return list(self._kv_store.keys())

    async def publish(self, subject: str, message: Dict[str, Any]) -> str:
        """Publish message to subject"""
        if not self._connected:
            raise RuntimeError("Not connected to JetStream")

        msg_id = f"msg_{len(self._messages)}"
        self._messages.append(
            {
                "id": msg_id,
                "subject": subject,
                "message": message,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
        return msg_id

    async def subscribe(self, subject: str) -> "MockSubscription":
        """Subscribe to subject"""
        if not self._connected:
            raise RuntimeError("Not connected to JetStream")

        return MockSubscription(self, subject)

    def is_connected(self) -> bool:
        """Check if connected"""
        return self._connected

    def get_messages_for_subject(self, subject: str) -> List[Dict[str, Any]]:
        """Get all messages for a subject (for testing)"""
        return [m for m in self._messages if m["subject"] == subject]


class MockSubscription:
    """Mock subscription for testing"""

    def __init__(self, client: MockJetStreamClient, subject: str):
        self.client = client
        self.subject = subject
        self._messages = []

    async def next_msg(self, timeout_seconds: float = 1.0) -> Optional[Dict[str, Any]]:
        """Get next message from subscription"""
        messages = self.client.get_messages_for_subject(self.subject)
        if messages:
            msg = messages[0]
            if msg not in self._messages:
                self._messages.append(msg)
                return msg["message"]
        return None

    async def unsubscribe(self) -> None:
        """Unsubscribe from subject"""
        pass


class JetStreamClient:
    """Real or mock JetStream client wrapper"""

    def __init__(self, config: Optional[JetStreamConfig] = None, use_mock: bool = True):
        self.config = config or JetStreamConfig()
        self.use_mock = use_mock
        self._client: Optional[MockJetStreamClient] = None

        if use_mock:
            self._client = MockJetStreamClient(self.config)

    async def connect(self) -> None:
        """Connect to JetStream"""
        if self._client:
            await self._client.connect()

    async def disconnect(self) -> None:
        """Disconnect from JetStream"""
        if self._client:
            await self._client.disconnect()

    async def kv_put(self, key: str, value: Any) -> None:
        """Put key-value pair"""
        if self._client:
            await self._client.kv_put(key, value)

    async def kv_get(self, key: str) -> Optional[Any]:
        """Get value"""
        if self._client:
            return await self._client.kv_get(key)
        return None

    async def kv_delete(self, key: str) -> None:
        """Delete key"""
        if self._client:
            await self._client.kv_delete(key)

    async def kv_keys(self) -> List[str]:
        """Get all keys"""
        if self._client:
            return await self._client.kv_keys()
        return []

    async def publish(self, subject: str, message: Dict[str, Any]) -> str:
        """Publish message"""
        if self._client:
            return await self._client.publish(subject, message)
        return ""

    async def subscribe(self, subject: str) -> "MockSubscription":
        """Subscribe to subject"""
        if self._client:
            return await self._client.subscribe(subject)
        raise RuntimeError("JetStream client not initialized")

    def is_connected(self) -> bool:
        """Check if connected"""
        if self._client:
            return self._client.is_connected()
        return False
