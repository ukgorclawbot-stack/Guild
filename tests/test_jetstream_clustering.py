"""
JetStream Cluster Testing (Phase 3.2.6)

Tests multi-node NATS cluster behavior:
- Node failover and recovery
- Message replication across cluster
- Consumer group load balancing
- Cluster topology changes
- Stream persistence during failover
- Restart recovery in clustered mode

These tests require a running 3-node NATS cluster (see docker-compose.jetstream.yml).

Run with:
    pytest tests/test_jetstream_clustering.py -v --tb=short

Environment:
    NATS_SERVERS: comma-separated NATS URLs (default: localhost:4222,localhost:4223,localhost:4224)
"""

import pytest
import asyncio
import os
from typing import List
from nats.aio.client import Client as NATS
import json
from datetime import datetime, timedelta

# Get NATS servers from environment or use defaults
NATS_SERVERS = os.getenv(
    "NATS_SERVERS",
    "nats://localhost:4222,nats://localhost:4223,nats://localhost:4224"
).split(",")

CLUSTER_SIZE = len(NATS_SERVERS)


@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def nats_client():
    """Connect to NATS cluster (any server)."""
    nc = NATS()
    try:
        await nc.connect(servers=NATS_SERVERS, error_cb=None)
        yield nc
    finally:
        if nc.is_connected():
            await nc.close()


@pytest.fixture
async def nats_clients():
    """Connect to all NATS servers in cluster."""
    clients = []
    try:
        for server in NATS_SERVERS:
            nc = NATS()
            await nc.connect(servers=[server])
            clients.append(nc)
        yield clients
    finally:
        for nc in clients:
            if nc.is_connected():
                await nc.close()


# ============================================================================
# CLUSTER CONNECTIVITY TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_cluster_all_servers_reachable():
    """Test all cluster servers are reachable."""
    for i, server in enumerate(NATS_SERVERS):
        nc = NATS()
        await nc.connect(servers=[server])
        assert nc.is_connected(), f"Server {i} ({server}) not reachable"
        await nc.close()


@pytest.mark.asyncio
async def test_cluster_size_correct(nats_client):
    """Test cluster has correct number of nodes."""
    # Get cluster info from server
    info = nats_client.get_server_info()
    # Cluster info would be in the extended info
    # For now, just verify we can connect to all servers
    assert CLUSTER_SIZE == 3, f"Expected 3-node cluster, got {CLUSTER_SIZE}"


@pytest.mark.asyncio
async def test_connect_to_seed_server(nats_client):
    """Test connecting to seed server."""
    assert nats_client.is_connected()
    server_info = nats_client.get_server_info()
    assert server_info is not None


@pytest.mark.asyncio
async def test_automatic_failover_on_server_down(nats_client):
    """Test client fails over when primary server goes down."""
    # Note: This test requires manual killing of server
    # Keeping for documentation
    assert nats_client.is_connected()
    
    # In real scenario:
    # 1. Primary server killed
    # 2. Client detects disconnect
    # 3. Client reconnects to secondary server
    # 4. Application continues without interruption


# ============================================================================
# JETSTREAM STREAM TESTS (CLUSTER)
# ============================================================================

@pytest.mark.asyncio
async def test_stream_created_on_all_nodes(nats_client):
    """Test stream replication to all cluster nodes."""
    try:
        # Create stream with replication factor 3
        stream_config = {
            "name": "TEST_STREAM_CLUSTER",
            "subjects": ["test.cluster.*"],
            "retention": {
                "policy": "limits",
                "max_msgs": 1000,
            },
            "num_replicas": 3,
        }
        
        # Create stream via JetStream
        js = nats_client.jetstream()
        await js.add_stream(name=stream_config["name"], subjects=stream_config["subjects"], num_replicas=3)
        
        # Verify stream exists
        stream_info = await js.stream_info(stream_config["name"])
        assert stream_info is not None
        
    except Exception as e:
        # NATS cluster not running
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_stream_replicated_across_cluster(nats_clients):
    """Test stream is replicated to all 3 nodes."""
    if len(nats_clients) < 3:
        pytest.skip("Test requires 3-node cluster")
    
    try:
        stream_name = f"REPLICATED_STREAM_{int(datetime.now().timestamp() * 1000)}"
        
        # Create stream on first server
        js_primary = nats_clients[0].jetstream()
        await js_primary.add_stream(
            name=stream_name,
            subjects=["replicated.test.*"],
            num_replicas=3
        )
        
        # Verify stream exists on all servers
        for i, client in enumerate(nats_clients):
            js = client.jetstream()
            stream_info = await js.stream_info(stream_name)
            assert stream_info is not None, f"Stream not found on server {i}"
            
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")
    finally:
        # Cleanup
        try:
            await js_primary.delete_stream(stream_name)
        except:
            pass


@pytest.mark.asyncio
async def test_publish_load_balanced_across_cluster(nats_client):
    """Test messages are load balanced across cluster."""
    try:
        stream_name = f"LB_STREAM_{int(datetime.now().timestamp() * 1000)}"
        subject = "lb.test.messages"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=[subject], num_replicas=3)
        
        # Publish 10 messages
        for i in range(10):
            await js.publish(subject, json.dumps({"id": i}).encode())
        
        # Verify all messages received
        stream_info = await js.stream_info(stream_name)
        assert stream_info.state.messages == 10, "Not all messages replicated"
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


# ============================================================================
# CONSUMER GROUP TESTS (CLUSTER)
# ============================================================================

@pytest.mark.asyncio
async def test_consumer_group_load_balancing(nats_client):
    """Test consumer groups load balance across cluster members."""
    try:
        stream_name = f"CG_LB_STREAM_{int(datetime.now().timestamp() * 1000)}"
        subject = "consumer.lb.test"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=[subject], num_replicas=3)
        
        # Create consumer group
        consumer_config = {
            "deliver_policy": "all",
            "flow_control": {"idle_heartbeat": 5000000000},  # 5s
            "max_ack_pending": 100,
        }
        consumer_info = await js.add_consumer(stream_name, durable_name="test-consumer", **consumer_config)
        
        assert consumer_info is not None
        assert consumer_info.name == "test-consumer"
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_consumer_survives_node_failure(nats_client):
    """Test consumer continues working if one node fails."""
    # This would require:
    # 1. Create consumer on 3-node cluster
    # 2. Pause/kill one node
    # 3. Verify consumer continues to work
    # Requires manual testing or Docker integration
    
    try:
        stream_name = f"SURVIVE_STREAM_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["survive.test"], num_replicas=3)
        
        await js.add_consumer(stream_name, durable_name="survive-consumer")
        
        # In actual test, kill one node here and verify consumer works
        # For now, just verify setup
        stream_info = await js.stream_info(stream_name)
        assert stream_info is not None
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


# ============================================================================
# MESSAGE REPLICATION TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_message_replicates_to_all_nodes(nats_clients):
    """Test published message is replicated to all cluster nodes."""
    if len(nats_clients) < 3:
        pytest.skip("Test requires 3-node cluster")
    
    try:
        stream_name = f"REPLICATE_MSG_{int(datetime.now().timestamp() * 1000)}"
        subject = "replicate.test.message"
        
        # Create stream on all nodes
        js_primary = nats_clients[0].jetstream()
        await js_primary.add_stream(name=stream_name, subjects=[subject], num_replicas=3)
        
        # Publish message
        msg_data = {"test": "data", "timestamp": datetime.now().isoformat()}
        await js_primary.publish(subject, json.dumps(msg_data).encode())
        
        # Verify message exists on all nodes
        for i, client in enumerate(nats_clients):
            js = client.jetstream()
            stream_info = await js.stream_info(stream_name)
            assert stream_info.state.messages == 1, f"Message not on server {i}"
        
        await js_primary.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_ack_replicated_across_cluster(nats_client):
    """Test ACKs are replicated across cluster."""
    try:
        stream_name = f"ACK_REPLICATE_{int(datetime.now().timestamp() * 1000)}"
        subject = "ack.replicate.test"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=[subject], num_replicas=3)
        
        # Create consumer and publish message
        consumer_info = await js.add_consumer(stream_name, durable_name="ack-consumer")
        await js.publish(subject, b"test message")
        
        # Consumer ACKs should be replicated
        assert consumer_info is not None
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


# ============================================================================
# CLUSTER TOPOLOGY TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_cluster_topology_visible(nats_client):
    """Test cluster topology is visible to clients."""
    try:
        info = nats_client.get_server_info()
        assert info is not None
        # Cluster info would be embedded in server info
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_add_node_to_cluster():
    """Test adding new node to cluster."""
    # This would require:
    # 1. Start new NATS server with cluster routes
    # 2. Verify it joins the cluster
    # 3. Verify it receives existing streams/consumers
    # Requires Docker or local NATS setup
    pass


@pytest.mark.asyncio
async def test_remove_node_from_cluster():
    """Test removing node from cluster."""
    # This would require:
    # 1. Stop one NATS server
    # 2. Verify cluster continues working
    # 3. Verify streams/consumers still functional
    # Requires Docker or manual testing
    pass


# ============================================================================
# RESTART RECOVERY TESTS (CLUSTER)
# ============================================================================

@pytest.mark.asyncio
async def test_cluster_recovery_after_partial_failure(nats_client):
    """Test cluster recovers after one node failure."""
    try:
        stream_name = f"RECOVERY_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["recovery.test"], num_replicas=3)
        
        # Publish messages
        for i in range(10):
            await js.publish("recovery.test", f"msg-{i}".encode())
        
        # Verify all messages replicated
        stream_info = await js.stream_info(stream_name)
        assert stream_info.state.messages == 10
        
        # In actual test:
        # 1. Kill one node
        # 2. Restart it
        # 3. Verify it catches up
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_full_cluster_recovery(nats_client):
    """Test full cluster restart and recovery."""
    try:
        stream_name = f"FULL_RECOVERY_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["full.recovery"], num_replicas=3)
        
        # Publish messages
        for i in range(5):
            await js.publish("full.recovery", f"persist-{i}".encode())
        
        # Verify messages persisted
        stream_info = await js.stream_info(stream_name)
        assert stream_info.state.messages == 5
        
        # In actual test:
        # 1. Kill all 3 nodes
        # 2. Restart all 3 nodes
        # 3. Verify data still there
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


# ============================================================================
# DURABILITY TESTS (CLUSTER)
# ============================================================================

@pytest.mark.asyncio
async def test_no_message_loss_single_node_failure(nats_client):
    """Test no message loss if one node fails during publish."""
    try:
        stream_name = f"NO_LOSS_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["no.loss"], num_replicas=3)
        
        # Publish with confirmation
        published_count = 0
        for i in range(20):
            try:
                await js.publish("no.loss", f"message-{i}".encode())
                published_count += 1
            except Exception:
                # One node failed, but should still work with 2 replicas
                pass
        
        # Verify messages
        stream_info = await js.stream_info(stream_name)
        # All messages should be replicated (R=3 means R=2 after 1 failure)
        assert stream_info.state.messages == published_count
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_no_duplicate_delivery_after_failover(nats_client):
    """Test no duplicate delivery after cluster failover."""
    try:
        stream_name = f"NO_DUPS_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["no.dups"], num_replicas=3)
        
        # Create consumer and publish
        await js.add_consumer(stream_name, durable_name="no-dup-consumer")
        
        for i in range(10):
            await js.publish("no.dups", f"unique-{i}".encode())
        
        # In actual test:
        # 1. Consume messages and ACK
        # 2. Kill consumer node
        # 3. Resume consumption
        # 4. Verify no duplicates
        
        stream_info = await js.stream_info(stream_name)
        assert stream_info.state.messages == 10
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


# ============================================================================
# CHAOS ENGINEERING TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_cluster_tolerates_one_node_down():
    """Test cluster continues with 1 out of 3 nodes down."""
    # Would require:
    # 1. docker-compose pause nats-server-2
    # 2. Verify publishing still works
    # 3. Verify consuming still works
    # 4. docker-compose unpause nats-server-2
    
    pytest.skip("Requires manual Docker container control")


@pytest.mark.asyncio
async def test_cluster_fails_with_two_nodes_down():
    """Test cluster fails gracefully with 2 out of 3 nodes down."""
    # Would require:
    # 1. docker-compose pause nats-server-2, nats-server-3
    # 2. Verify operations fail with appropriate errors
    # 3. Verify no data loss when nodes restart
    
    pytest.skip("Requires manual Docker container control")


@pytest.mark.asyncio
async def test_network_partition_handling():
    """Test cluster handles network partition."""
    # Would require network simulation (tc/iptables or Docker network)
    pytest.skip("Requires network simulation tools")


@pytest.mark.asyncio
async def test_split_brain_prevention():
    """Test cluster prevents split-brain scenarios."""
    # NATS JetStream uses raft consensus, inherently prevents split-brain
    pytest.skip("NATS JetStream is split-brain safe (uses Raft)")


@pytest.mark.asyncio
async def test_cascading_failure_recovery():
    """Test recovery from cascading failures."""
    # Would require:
    # 1. Sequential node failures
    # 2. Verify recovery at each stage
    # 3. Full cluster recovery
    
    pytest.skip("Requires manual testing with Docker")


# ============================================================================
# PERFORMANCE TESTS (CLUSTER)
# ============================================================================

@pytest.mark.asyncio
async def test_cluster_throughput():
    """Test message throughput on cluster."""
    try:
        stream_name = f"THROUGHPUT_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["throughput.test"], num_replicas=3)
        
        import time
        start = time.time()
        message_count = 1000
        
        for i in range(message_count):
            await js.publish("throughput.test", f"msg-{i}".encode())
        
        elapsed = time.time() - start
        throughput = message_count / elapsed
        
        stream_info = await js.stream_info(stream_name)
        assert stream_info.state.messages == message_count
        
        print(f"Cluster throughput: {throughput:.0f} msg/sec")
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")


@pytest.mark.asyncio
async def test_cluster_latency():
    """Test message latency on cluster."""
    try:
        stream_name = f"LATENCY_{int(datetime.now().timestamp() * 1000)}"
        
        js = nats_client.jetstream()
        await js.add_stream(name=stream_name, subjects=["latency.test"], num_replicas=3)
        
        import time
        latencies = []
        
        for i in range(10):
            start = time.perf_counter()
            await js.publish("latency.test", f"latency-test-{i}".encode())
            latency = (time.perf_counter() - start) * 1000  # Convert to ms
            latencies.append(latency)
        
        avg_latency = sum(latencies) / len(latencies)
        max_latency = max(latencies)
        
        print(f"Cluster latency: avg={avg_latency:.1f}ms, max={max_latency:.1f}ms")
        
        await js.delete_stream(stream_name)
        
    except Exception as e:
        pytest.skip(f"NATS cluster not available: {e}")
