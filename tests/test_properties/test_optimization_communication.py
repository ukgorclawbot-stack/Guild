"""Property-based tests for communication optimization."""

import asyncio
from dataclasses import dataclass
from typing import Any, Dict

from hypothesis import given, settings, strategies as st

from core.integrations.maelstrom_gateway import MaelstromGateway, MaelstromTransport
from core.integrations.merlin_dual_client import (
    MerlinCallResult,
    MerlinDirectRouter,
    MerlinDualClient,
    MerlinSerialization,
    MerlinTransport,
)
from core.ipc_connection_pool import IPCConnectionPool


@dataclass
class FakeGrpcClient:
    available: bool = True

    def is_available(self) -> bool:
        return self.available


class FakeFileClient:
    def __init__(self) -> None:
        self.sent: list[Dict[str, Any]] = []

    def send_command_batch(self, commands: list[Dict[str, Any]]):
        self.sent.append({"commands": commands})
        return "file://sent"


class StubRestAdapter:
    def handle(self, method: str, payload: Any = None, *, high_frequency: bool = False):
        return MerlinCallResult(
            success=True,
            data=payload,
            transport=MerlinTransport.REST,
            serialization=MerlinSerialization.JSON,
        )


json_scalar = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-10_000, max_value=10_000),
    st.floats(allow_nan=False, allow_infinity=False, width=32),
    st.text(max_size=50),
)
json_payload = st.recursive(
    json_scalar,
    lambda children: st.lists(children, max_size=5)
    | st.dictionaries(st.text(max_size=20), children, max_size=5),
    max_leaves=10,
)


# Feature: optimization-plan, Property 1: gRPC Protocol Usage
@given(grpc_available=st.booleans(), file_available=st.booleans())
@settings(max_examples=100, deadline=None)
def test_grpc_protocol_usage_property(grpc_available: bool, file_available: bool):
    gateway = MaelstromGateway(
        grpc_client=FakeGrpcClient(grpc_available) if grpc_available else None,
        file_client=FakeFileClient() if file_available else None,
    )
    transport = gateway.select_transport()
    if grpc_available:
        assert transport == MaelstromTransport.GRPC
    elif file_available:
        assert transport == MaelstromTransport.FILE
    else:
        assert transport is None


# Feature: optimization-plan, Property 2: Dual API Support
@given(payload=json_payload)
@settings(max_examples=100, deadline=None)
def test_dual_api_support_property(payload: Any):
    router = MerlinDirectRouter(handlers={"echo": lambda value: value})
    client = MerlinDualClient(
        rest_adapter=StubRestAdapter(),
        direct_router=router,
        prefer_direct=False,
    )

    direct_result = client.call("echo", payload, mode="direct")
    rest_result = client.call("echo", payload, mode="rest")

    assert direct_result.success
    assert rest_result.success
    assert direct_result.data == payload
    assert rest_result.data == payload


# Feature: optimization-plan, Property 3: Connection Reuse
@given(request_count=st.integers(min_value=1, max_value=20))
@settings(max_examples=100, deadline=None)
def test_connection_reuse_property(request_count: int):
    async def _run():
        pool = IPCConnectionPool("test_pool", min_size=2, max_size=2)
        await pool.initialize()
        try:
            used = set()
            for _ in range(request_count):
                conn = await pool.acquire(timeout=0.1)
                assert conn is not None
                used.add(conn.connection_id)
                await pool.release(conn)
            return used, pool.max_size
        finally:
            await pool.shutdown()

    used_ids, max_size = asyncio.run(_run())
    assert len(used_ids) <= max_size


# Feature: optimization-plan, Property 5: Binary Serialization Selection
@given(payload=json_payload)
@settings(max_examples=100, deadline=None)
def test_binary_serialization_selection_property(payload: Any):
    router = MerlinDirectRouter(handlers={"echo": lambda value: value})
    client = MerlinDualClient(direct_router=router)

    result = client.call("echo", payload, mode="direct", high_frequency=True)
    assert result.success
    assert result.serialization == MerlinSerialization.BINARY
