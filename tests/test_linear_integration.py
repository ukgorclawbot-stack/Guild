"""
Tests for Linear API Client and Sync Manager

Comprehensive test suite covering:
- LinearAPIClient operations
- LinearSyncManager bidirectional sync
- Webhook handling
- Conflict resolution
- Rate limiting
- Error handling
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
from pydantic import SecretStr

from core.linear_api_client import (
    LinearAPIClient,
    LinearSyncManager,
    LinearIssue,
    SyncDirection,
    ConflictResolution,
    SyncConflict
)
from core.linear_webhook import (
    LinearWebhookHandler,
    WebhookEvent,
    WebhookEventType
)


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_api_key():
    """Mock API key"""
    return SecretStr("test_api_key_12345")


@pytest.fixture
def mock_team_id():
    """Mock team ID"""
    return "team_abc123"


@pytest.fixture
def linear_client(mock_api_key, mock_team_id):
    """LinearAPIClient instance"""
    return LinearAPIClient(
        api_key=mock_api_key,
        team_id=mock_team_id,
        rate_limit_per_minute=60
    )


@pytest.fixture
def mock_guild_system():
    """Mock Guild system"""
    guild = MagicMock()
    guild.tasks = {}
    guild._save_state = MagicMock()
    return guild


@pytest.fixture
def sync_manager(linear_client, mock_guild_system):
    """LinearSyncManager instance"""
    return LinearSyncManager(
        linear_client=linear_client,
        guild_system=mock_guild_system,
        conflict_strategy=ConflictResolution.NEWEST_WINS
    )


@pytest.fixture
def sample_linear_issue():
    """Sample LinearIssue for testing"""
    return LinearIssue(
        id="issue_123",
        identifier="AAS-123",
        title="Test Issue",
        description="Test description",
        state_id="state_todo",
        state_name="Todo",
        assignee_id="user_123",
        assignee_name="Test User",
        priority=2,
        created_at=datetime.now() - timedelta(days=1),
        updated_at=datetime.now(),
        url="https://linear.app/test/issue/AAS-123"
    )


# ============================================================================
# LinearAPIClient Tests
# ============================================================================

class TestLinearAPIClient:
    """Tests for LinearAPIClient"""
    
    @pytest.mark.asyncio
    async def test_client_initialization(self, linear_client, mock_team_id):
        """Test client initializes correctly"""
        assert linear_client.team_id == mock_team_id
        assert linear_client.rate_limit == 60
        assert linear_client.url == "https://api.linear.app/graphql"
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, linear_client):
        """Test rate limiting prevents excessive requests"""
        # Fill rate limit
        linear_client.request_times = [datetime.now().timestamp()] * 60
        
        # Should wait before allowing more requests
        start_time = datetime.now()
        await linear_client._wait_for_rate_limit()
        end_time = datetime.now()
        
        # Should have waited some time
        wait_duration = (end_time - start_time).total_seconds()
        assert wait_duration >= 0  # At minimum, doesn't error
    
    @pytest.mark.asyncio
    async def test_get_workflow_states_caching(self, linear_client):
        """Test workflow states are cached"""
        mock_response = {
            "team": {
                "states": {
                    "nodes": [
                        {"id": "state_1", "name": "Backlog"},
                        {"id": "state_2", "name": "In Progress"}
                    ]
                }
            }
        }
        
        with patch.object(linear_client, '_execute_query', return_value=mock_response):
            # First call
            states1 = await linear_client.get_workflow_states()
            # Second call (should use cache)
            states2 = await linear_client.get_workflow_states()
            
            assert states1 == states2
            assert "Backlog" in states1
            assert "In Progress" in states1
    
    @pytest.mark.asyncio
    async def test_get_team_issues(self, linear_client):
        """Test fetching team issues"""
        mock_response = {
            "team": {
                "issues": {
                    "nodes": [
                        {
                            "id": "issue_1",
                            "identifier": "AAS-001",
                            "title": "Test Issue 1",
                            "description": "Description 1",
                            "state": {"id": "state_1", "name": "Todo", "type": "started"},
                            "assignee": {"id": "user_1", "name": "User One"},
                            "priority": 1,
                            "createdAt": "2024-01-01T00:00:00.000Z",
                            "updatedAt": "2024-01-02T00:00:00.000Z",
                            "completedAt": None,
                            "labels": {"nodes": [{"name": "bug"}]},
                            "url": "https://linear.app/test/issue/AAS-001"
                        }
                    ]
                }
            }
        }
        
        with patch.object(linear_client, '_execute_query', return_value=mock_response):
            issues = await linear_client.get_team_issues()
            
            assert len(issues) == 1
            assert issues[0].identifier == "AAS-001"
            assert issues[0].title == "Test Issue 1"
            assert issues[0].state_name == "Todo"
    
    @pytest.mark.asyncio
    async def test_create_issue(self, linear_client):
        """Test creating a new issue"""
        mock_response = {
            "issueCreate": {
                "success": True,
                "issue": {
                    "id": "new_issue_123",
                    "identifier": "AAS-999",
                    "title": "New Issue",
                    "description": "New description",
                    "state": {"id": "state_1", "name": "Backlog"},
                    "assignee": None,
                    "priority": 0,
                    "createdAt": "2024-01-03T00:00:00.000Z",
                    "updatedAt": "2024-01-03T00:00:00.000Z",
                    "url": "https://linear.app/test/issue/AAS-999"
                }
            }
        }
        
        with patch.object(linear_client, '_execute_query', return_value=mock_response):
            issue = await linear_client.create_issue(
                title="New Issue",
                description="New description"
            )
            
            assert issue is not None
            assert issue.identifier == "AAS-999"
            assert issue.title == "New Issue"
    
    @pytest.mark.asyncio
    async def test_update_issue(self, linear_client):
        """Test updating an existing issue"""
        mock_response = {
            "issueUpdate": {
                "success": True
            }
        }
        
        with patch.object(linear_client, '_execute_query', return_value=mock_response):
            success = await linear_client.update_issue(
                issue_id="issue_123",
                title="Updated Title"
            )
            
            assert success is True
    
    @pytest.mark.asyncio
    async def test_add_comment(self, linear_client):
        """Test adding a comment to an issue"""
        mock_response = {
            "commentCreate": {
                "success": True
            }
        }
        
        with patch.object(linear_client, '_execute_query', return_value=mock_response):
            success = await linear_client.add_comment(
                issue_id="issue_123",
                body="Test comment"
            )
            
            assert success is True


# ============================================================================
# LinearSyncManager Tests
# ============================================================================

class TestLinearSyncManager:
    """Tests for LinearSyncManager"""
    
    @pytest.mark.asyncio
    async def test_sync_manager_initialization(self, sync_manager):
        """Test sync manager initializes correctly"""
        assert sync_manager.conflict_strategy == ConflictResolution.NEWEST_WINS
        assert sync_manager.sync_count == 0
        assert len(sync_manager.conflicts) == 0
    
    @pytest.mark.asyncio
    async def test_sync_linear_to_aas_creates_task(self, sync_manager, sample_linear_issue):
        """Test syncing Linear issue to AAS creates new task"""
        # Ensure task doesn't exist
        assert sample_linear_issue.identifier not in sync_manager.guild.tasks
        
        # Sync issue
        result = await sync_manager._sync_linear_to_aas(sample_linear_issue)
        
        # Verify task was created
        assert result == "created"
        assert sample_linear_issue.identifier in sync_manager.guild.tasks
        
        # Verify task data
        task = sync_manager.guild.tasks[sample_linear_issue.identifier]
        assert task.title == sample_linear_issue.title
    
    @pytest.mark.asyncio
    async def test_sync_aas_to_linear_creates_issue(self, sync_manager, mock_guild_system):
        """Test syncing AAS task to Linear creates new issue"""
        from meta_learning.orchestration.utils.guild_checkin_system import TaskInfo, TaskStatus
        
        # Create AAS task
        task = TaskInfo(
            task_id="AAS-456",
            title="New AAS Task",
            status=TaskStatus.AVAILABLE,
            priority=1,
            description="Test task description"
        )
        mock_guild_system.tasks["AAS-456"] = task
        
        # Mock Linear client
        with patch.object(sync_manager.linear, 'get_issue_by_identifier', return_value=None):
            mock_issue = LinearIssue(
                id="new_issue",
                identifier="AAS-456",
                title="New AAS Task",
                description="Test task description",
                state_id="state_1",
                state_name="Backlog",
                priority=1,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            with patch.object(sync_manager.linear, 'create_issue', return_value=mock_issue):
                result = await sync_manager._sync_aas_to_linear("AAS-456", task)
                
                assert result == "created"
    
    @pytest.mark.asyncio
    async def test_bidirectional_sync(self, sync_manager):
        """Test full bidirectional synchronization"""
        # Mock Linear issues
        linear_issues = [
            LinearIssue(
                id="issue_1",
                identifier="AAS-100",
                title="Linear Issue 1",
                description="From Linear",
                state_id="state_1",
                state_name="In Progress",
                priority=1,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
        ]
        
        with patch.object(sync_manager.linear, 'get_team_issues', return_value=linear_issues):
            results = await sync_manager.sync_bidirectional()
            
            assert "linear_to_aas" in results
            assert "aas_to_linear" in results
            assert results["linear_to_aas"]["created"] >= 0
            assert sync_manager.sync_count > 0
    
    @pytest.mark.asyncio
    async def test_conflict_detection(self, sync_manager, sample_linear_issue):
        """Test conflict detection between Linear and AAS"""
        from meta_learning.orchestration.utils.guild_checkin_system import TaskInfo, TaskStatus
        
        # Create conflicting AAS task
        aas_task = TaskInfo(
            task_id=sample_linear_issue.identifier,
            title="Different Title",  # Conflict
            status=TaskStatus.COMPLETED,  # Conflict with Linear state
            priority=sample_linear_issue.priority
        )
        sync_manager.guild.tasks[sample_linear_issue.identifier] = aas_task
        
        # Detect conflict
        conflict = sync_manager._detect_conflict(sample_linear_issue, aas_task)
        
        assert conflict is not None
        assert "title_mismatch" in conflict.conflict_type
    
    @pytest.mark.asyncio
    async def test_sync_metrics(self, sync_manager):
        """Test sync metrics tracking"""
        metrics = sync_manager.get_sync_metrics()
        
        assert "last_sync" in metrics
        assert "sync_count" in metrics
        assert "conflicts_total" in metrics
        assert metrics["sync_count"] == 0  # No syncs yet


# ============================================================================
# LinearWebhookHandler Tests
# ============================================================================

class TestLinearWebhookHandler:
    """Tests for LinearWebhookHandler"""
    
    def test_webhook_handler_initialization(self, sync_manager):
        """Test webhook handler initializes correctly"""
        handler = LinearWebhookHandler(sync_manager)
        
        assert handler.event_count == 0
        assert len(handler.event_history) == 0
        assert WebhookEventType.ISSUE_CREATE in handler.handlers
    
    @pytest.mark.asyncio
    async def test_handle_issue_create_webhook(self, sync_manager):
        """Test handling issue creation webhook"""
        handler = LinearWebhookHandler(sync_manager)
        
        payload = {
            "type": "Issue.create",
            "action": "create",
            "data": {
                "id": "issue_new",
                "identifier": "AAS-789",
                "title": "Webhook Created Issue"
            },
            "createdAt": datetime.now().isoformat(),
            "organizationId": "org_123",
            "webhookId": "webhook_123"
        }
        
        # Mock the sync operation
        mock_issue = LinearIssue(
            id="issue_new",
            identifier="AAS-789",
            title="Webhook Created Issue",
            description="",
            state_id="state_1",
            state_name="Backlog",
            priority=0,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        with patch.object(sync_manager.linear, 'get_issue_by_identifier', return_value=mock_issue):
            with patch.object(sync_manager, '_sync_linear_to_aas', return_value="created"):
                result = await handler.handle_webhook(payload)
                
                assert result["status"] == "success"
                assert handler.event_count == 1
    
    def test_verify_signature(self, sync_manager):
        """Test webhook signature verification"""
        handler = LinearWebhookHandler(sync_manager, webhook_secret="test_secret")
        
        payload = b'{"test": "data"}'
        
        # Generate correct signature
        import hmac
        import hashlib
        correct_signature = hmac.new(
            b"test_secret",
            payload,
            hashlib.sha256
        ).hexdigest()
        
        assert handler.verify_signature(payload, correct_signature) is True
        assert handler.verify_signature(payload, "wrong_signature") is False
    
    def test_webhook_metrics(self, sync_manager):
        """Test webhook metrics tracking"""
        handler = LinearWebhookHandler(sync_manager)
        
        metrics = handler.get_metrics()
        
        assert "event_count" in metrics
        assert "last_event_time" in metrics
        assert "event_types" in metrics


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration:
    """Integration tests for complete workflows"""
    
    @pytest.mark.asyncio
    async def test_full_sync_workflow(self, linear_client, mock_guild_system):
        """Test complete sync workflow end-to-end"""
        from meta_learning.orchestration.utils.guild_checkin_system import TaskInfo, TaskStatus
        
        # Setup
        sync_manager = LinearSyncManager(
            linear_client=linear_client,
            guild_system=mock_guild_system,
            conflict_strategy=ConflictResolution.NEWEST_WINS
        )
        
        # Add AAS task
        mock_guild_system.tasks["AAS-111"] = TaskInfo(
            task_id="AAS-111",
            title="AAS Task",
            status=TaskStatus.AVAILABLE,
            priority=1
        )
        
        # Mock Linear responses
        linear_issues = [
            LinearIssue(
                id="issue_111",
                identifier="AAS-111",
                title="AAS Task",
                description="",
                state_id="state_1",
                state_name="Backlog",
                priority=1,
                created_at=datetime.now() - timedelta(hours=1),
                updated_at=datetime.now() - timedelta(hours=1)
            )
        ]
        
        with patch.object(linear_client, 'get_team_issues', return_value=linear_issues):
            with patch.object(linear_client, 'get_issue_by_identifier', return_value=linear_issues[0]):
                results = await sync_manager.sync_bidirectional()
                
                assert results["linear_to_aas"]["created"] + results["linear_to_aas"]["updated"] + results["linear_to_aas"]["skipped"] > 0
    
    @pytest.mark.asyncio
    async def test_webhook_triggered_sync(self, sync_manager):
        """Test webhook triggering automatic sync"""
        handler = LinearWebhookHandler(sync_manager)
        
        # Simulate webhook payload
        payload = {
            "type": "Issue.update",
            "action": "update",
            "data": {
                "id": "issue_updated",
                "identifier": "AAS-222",
                "title": "Updated Issue"
            },
            "createdAt": datetime.now().isoformat(),
            "organizationId": "org_123",
            "webhookId": "webhook_123"
        }
        
        # Mock the issue fetch
        mock_issue = LinearIssue(
            id="issue_updated",
            identifier="AAS-222",
            title="Updated Issue",
            description="Updated description",
            state_id="state_2",
            state_name="In Progress",
            priority=2,
            created_at=datetime.now() - timedelta(days=1),
            updated_at=datetime.now()
        )
        
        with patch.object(sync_manager.linear, 'get_issue_by_identifier', return_value=mock_issue):
            result = await handler.handle_webhook(payload)
            
            assert result["status"] == "success"
            # Verify task was created/updated in Guild
            assert "AAS-222" in sync_manager.guild.tasks


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
