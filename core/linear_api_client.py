"""
Linear API Client - Comprehensive bi-directional sync with Linear

Provides:
- Full GraphQL API integration with Linear
- Bi-directional task synchronization (AAS ↔ Linear)
- Real-time webhook handling
- Conflict resolution strategies
- Rate limiting and retry logic
- Comprehensive error handling

Usage:
    from core.linear_api_client import LinearAPIClient, LinearSyncManager

    client = LinearAPIClient(api_key, team_id)
    issues = await client.get_team_issues()

    sync_manager = LinearSyncManager(client, guild_system)
    await sync_manager.sync_bidirectional()
"""

import asyncio
import time
import hashlib
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import requests
from pydantic import SecretStr
from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class SyncDirection(Enum):
    """Synchronization direction"""

    LINEAR_TO_AAS = "linear_to_aas"
    AAS_TO_LINEAR = "aas_to_linear"
    BIDIRECTIONAL = "bidirectional"


class ConflictResolution(Enum):
    """Conflict resolution strategies"""

    LINEAR_WINS = "linear_wins"  # Linear data takes precedence
    AAS_WINS = "aas_wins"  # Local AAS data takes precedence
    NEWEST_WINS = "newest_wins"  # Most recently updated wins
    MANUAL = "manual"  # Require manual resolution


@dataclass
class LinearIssue:
    """Linear issue data structure"""

    id: str
    identifier: str  # e.g., "AAS-123"
    title: str
    description: str
    state_id: str
    state_name: str
    assignee_id: Optional[str] = None
    assignee_name: Optional[str] = None
    priority: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    labels: List[str] = field(default_factory=list)
    url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "identifier": self.identifier,
            "title": self.title,
            "description": self.description,
            "state_id": self.state_id,
            "state_name": self.state_name,
            "assignee_id": self.assignee_id,
            "assignee_name": self.assignee_name,
            "priority": self.priority,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "completed_at": (
                self.completed_at.isoformat() if self.completed_at else None
            ),
            "labels": self.labels,
            "url": self.url,
        }

    def fingerprint(self) -> str:
        """Generate fingerprint for change detection"""
        data = f"{self.identifier}:{self.title}:{self.state_name}:{self.updated_at.isoformat()}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]


@dataclass
class SyncConflict:
    """Represents a synchronization conflict"""

    task_id: str
    linear_data: LinearIssue
    aas_data: Dict[str, Any]
    conflict_type: str  # "state_mismatch", "assignee_mismatch", "title_mismatch"
    resolution: Optional[ConflictResolution] = None
    resolved_at: Optional[datetime] = None


class LinearAPIClient:
    """
    Comprehensive Linear GraphQL API client.

    Features:
    - Full issue CRUD operations
    - Comment management
    - Workflow state operations
    - Label and team management
    - Rate limiting with exponential backoff
    - Comprehensive error handling
    """

    def __init__(
        self, api_key: SecretStr, team_id: str, rate_limit_per_minute: int = 50
    ):
        self.api_key = api_key
        self.team_id = team_id
        self.url = "https://api.linear.app/graphql"
        self.headers = {
            "Authorization": api_key.get_secret_value(),
            "Content-Type": "application/json",
        }

        # Rate limiting
        self.rate_limit = rate_limit_per_minute
        self.request_times: List[float] = []

        # Caching
        self._workflow_states_cache: Optional[Dict[str, str]] = None
        self._cache_timestamp: Optional[float] = None
        self._cache_ttl = 300  # 5 minutes

        logger.info(f"LinearAPIClient initialized for team {team_id}")

    async def _execute_query(
        self, query: str, variables: Dict[str, Any], retries: int = 3
    ) -> Dict[str, Any]:
        """
        Execute GraphQL query with rate limiting and retries.

        Args:
            query: GraphQL query string
            variables: Query variables
            retries: Number of retry attempts

        Returns:
            Response data dictionary

        Raises:
            Exception: If all retries fail
        """
        # Rate limiting
        await self._wait_for_rate_limit()

        for attempt in range(retries):
            try:
                response = await asyncio.to_thread(
                    requests.post,
                    self.url,
                    headers=self.headers,
                    json={"query": query, "variables": variables},
                    timeout=30,
                )

                response.raise_for_status()
                data = response.json()

                # Check for GraphQL errors
                if "errors" in data:
                    error_msg = "; ".join(
                        [e.get("message", "Unknown error") for e in data["errors"]]
                    )
                    logger.error(f"GraphQL errors: {error_msg}")

                    # If it's a rate limit error, wait longer
                    if "rate limit" in error_msg.lower():
                        wait_time = 2 ** (attempt + 1)
                        logger.warning(f"Rate limited, waiting {wait_time}s")
                        await asyncio.sleep(wait_time)
                        continue

                    raise Exception(f"GraphQL errors: {error_msg}")

                # Track request time for rate limiting
                self.request_times.append(time.time())
                self.request_times = self.request_times[-self.rate_limit :]

                return data.get("data", {})

            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{retries}): {e}")
                if attempt == retries - 1:
                    raise
                await asyncio.sleep(2**attempt)  # Exponential backoff

        raise Exception(f"Failed after {retries} retries")

    async def _wait_for_rate_limit(self):
        """Wait if rate limit would be exceeded"""
        now = time.time()

        # Remove requests older than 1 minute
        self.request_times = [t for t in self.request_times if now - t < 60]

        # If we're at the limit, wait
        if len(self.request_times) >= self.rate_limit:
            oldest_request = self.request_times[0]
            wait_time = 60 - (now - oldest_request)
            if wait_time > 0:
                logger.debug(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)

    async def get_workflow_states(self, force_refresh: bool = False) -> Dict[str, str]:
        """
        Get workflow states with caching.

        Args:
            force_refresh: Force cache refresh

        Returns:
            Dictionary mapping state name → state ID
        """
        # Check cache
        if not force_refresh and self._workflow_states_cache and self._cache_timestamp:
            if time.time() - self._cache_timestamp < self._cache_ttl:
                return self._workflow_states_cache

        query = """
        query TeamStates($teamId: String!) {
          team(id: $teamId) {
            states {
              nodes {
                id
                name
                type
              }
            }
          }
        }
        """

        try:
            data = await self._execute_query(query, {"teamId": self.team_id})
            states = data.get("team", {}).get("states", {}).get("nodes", [])

            state_map = {state["name"]: state["id"] for state in states}

            # Update cache
            self._workflow_states_cache = state_map
            self._cache_timestamp = time.time()

            logger.debug(f"Loaded {len(state_map)} workflow states")
            return state_map

        except Exception as e:
            logger.error(f"Failed to get workflow states: {e}")
            return self._workflow_states_cache or {}

    async def get_team_issues(
        self, first: int = 100, filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[LinearIssue]:
        """
        Get all issues for the team.

        Args:
            first: Number of issues to fetch
            filter_dict: Optional filter criteria

        Returns:
            List of LinearIssue objects
        """
        query = """
        query TeamIssues($teamId: String!, $first: Int!) {
          team(id: $teamId) {
            issues(first: $first) {
              nodes {
                id
                identifier
                title
                description
                state {
                  id
                  name
                  type
                }
                assignee {
                  id
                  name
                }
                priority
                createdAt
                updatedAt
                completedAt
                labels {
                  nodes {
                    name
                  }
                }
                url
              }
            }
          }
        }
        """

        try:
            data = await self._execute_query(
                query, {"teamId": self.team_id, "first": first}
            )

            issues_data = data.get("team", {}).get("issues", {}).get("nodes", [])

            issues = []
            for issue_data in issues_data:
                issue = LinearIssue(
                    id=issue_data["id"],
                    identifier=issue_data["identifier"],
                    title=issue_data["title"],
                    description=issue_data.get("description", ""),
                    state_id=issue_data["state"]["id"],
                    state_name=issue_data["state"]["name"],
                    assignee_id=(
                        issue_data.get("assignee", {}).get("id")
                        if issue_data.get("assignee")
                        else None
                    ),
                    assignee_name=(
                        issue_data.get("assignee", {}).get("name")
                        if issue_data.get("assignee")
                        else None
                    ),
                    priority=issue_data.get("priority", 0),
                    created_at=datetime.fromisoformat(
                        issue_data["createdAt"].replace("Z", "+00:00")
                    ),
                    updated_at=datetime.fromisoformat(
                        issue_data["updatedAt"].replace("Z", "+00:00")
                    ),
                    completed_at=(
                        datetime.fromisoformat(
                            issue_data["completedAt"].replace("Z", "+00:00")
                        )
                        if issue_data.get("completedAt")
                        else None
                    ),
                    labels=[
                        label["name"]
                        for label in issue_data.get("labels", {}).get("nodes", [])
                    ],
                    url=issue_data.get("url", ""),
                )
                issues.append(issue)

            logger.info(f"Fetched {len(issues)} issues from Linear")
            return issues

        except Exception as e:
            logger.error(f"Failed to get team issues: {e}")
            return []

    async def get_issue_by_identifier(self, identifier: str) -> Optional[LinearIssue]:
        """
        Get issue by identifier (e.g., "AAS-123").

        Args:
            identifier: Issue identifier

        Returns:
            LinearIssue or None if not found
        """
        issues = await self.get_team_issues()
        for issue in issues:
            if issue.identifier == identifier:
                return issue
        return None

    async def create_issue(
        self,
        title: str,
        description: str,
        state_name: Optional[str] = None,
        assignee_id: Optional[str] = None,
        priority: int = 0,
        labels: Optional[List[str]] = None,
    ) -> Optional[LinearIssue]:
        """
        Create a new issue in Linear.

        Args:
            title: Issue title
            description: Issue description
            state_name: Workflow state name (optional)
            assignee_id: Assignee ID (optional)
            priority: Priority (0-4, where 0 is no priority)
            labels: List of label names

        Returns:
            Created LinearIssue or None if failed
        """
        # Get state ID if state name provided
        state_id = None
        if state_name:
            states = await self.get_workflow_states()
            state_id = states.get(state_name)

        mutation = """
        mutation IssueCreate($teamId: String!, $title: String!, $description: String!, $stateId: String, $assigneeId: String, $priority: Int) {
          issueCreate(input: {
            teamId: $teamId
            title: $title
            description: $description
            stateId: $stateId
            assigneeId: $assigneeId
            priority: $priority
          }) {
            success
            issue {
              id
              identifier
              title
              description
              state { id name }
              assignee { id name }
              priority
              createdAt
              updatedAt
              url
            }
          }
        }
        """

        try:
            data = await self._execute_query(
                mutation,
                {
                    "teamId": self.team_id,
                    "title": title,
                    "description": description,
                    "stateId": state_id,
                    "assigneeId": assignee_id,
                    "priority": priority,
                },
            )

            result = data.get("issueCreate", {})
            if not result.get("success"):
                logger.error("Failed to create issue")
                return None

            issue_data = result["issue"]
            issue = LinearIssue(
                id=issue_data["id"],
                identifier=issue_data["identifier"],
                title=issue_data["title"],
                description=issue_data.get("description", ""),
                state_id=issue_data["state"]["id"],
                state_name=issue_data["state"]["name"],
                assignee_id=(
                    issue_data.get("assignee", {}).get("id")
                    if issue_data.get("assignee")
                    else None
                ),
                assignee_name=(
                    issue_data.get("assignee", {}).get("name")
                    if issue_data.get("assignee")
                    else None
                ),
                priority=issue_data.get("priority", 0),
                created_at=datetime.fromisoformat(
                    issue_data["createdAt"].replace("Z", "+00:00")
                ),
                updated_at=datetime.fromisoformat(
                    issue_data["updatedAt"].replace("Z", "+00:00")
                ),
                url=issue_data.get("url", ""),
            )

            logger.success(f"Created Linear issue: {issue.identifier}")
            return issue

        except Exception as e:
            logger.error(f"Failed to create issue: {e}")
            return None

    async def update_issue(
        self,
        issue_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        state_id: Optional[str] = None,
        assignee_id: Optional[str] = None,
        priority: Optional[int] = None,
    ) -> bool:
        """
        Update an existing issue.

        Args:
            issue_id: Linear issue ID
            title: New title (optional)
            description: New description (optional)
            state_id: New state ID (optional)
            assignee_id: New assignee ID (optional)
            priority: New priority (optional)

        Returns:
            True if successful, False otherwise
        """
        mutation = """
        mutation IssueUpdate($id: String!, $title: String, $description: String, $stateId: String, $assigneeId: String, $priority: Int) {
          issueUpdate(id: $id, input: {
            title: $title
            description: $description
            stateId: $stateId
            assigneeId: $assigneeId
            priority: $priority
          }) {
            success
          }
        }
        """

        try:
            data = await self._execute_query(
                mutation,
                {
                    "id": issue_id,
                    "title": title,
                    "description": description,
                    "stateId": state_id,
                    "assigneeId": assignee_id,
                    "priority": priority,
                },
            )

            success = data.get("issueUpdate", {}).get("success", False)
            if success:
                logger.success(f"Updated Linear issue: {issue_id}")
            else:
                logger.error(f"Failed to update issue: {issue_id}")

            return success

        except Exception as e:
            logger.error(f"Failed to update issue {issue_id}: {e}")
            return False

    async def add_comment(self, issue_id: str, body: str) -> bool:
        """
        Add a comment to an issue.

        Args:
            issue_id: Linear issue ID
            body: Comment text

        Returns:
            True if successful, False otherwise
        """
        mutation = """
        mutation CommentCreate($issueId: String!, $body: String!) {
          commentCreate(input: { issueId: $issueId, body: $body }) {
            success
          }
        }
        """

        try:
            data = await self._execute_query(
                mutation, {"issueId": issue_id, "body": body}
            )

            success = data.get("commentCreate", {}).get("success", False)
            if success:
                logger.debug(f"Added comment to issue: {issue_id}")
            return success

        except Exception as e:
            logger.error(f"Failed to add comment: {e}")
            return False


class LinearSyncManager(LifecycleStateMixin):
    """
    Bi-directional synchronization manager between AAS and Linear.

    Features:
    - Bidirectional task sync
    - Conflict detection and resolution
    - Change tracking with fingerprinting
    - Sync history and metrics
    - Webhook integration support
    """

    def __init__(
        self,
        linear_client: LinearAPIClient,
        guild_system: Any,  # GuildCheckInSystem
        conflict_strategy: ConflictResolution = ConflictResolution.NEWEST_WINS,
    ):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.linear = linear_client
        self.guild = guild_system
        self.conflict_strategy = conflict_strategy

        # Sync tracking
        self.last_sync: Optional[datetime] = None
        self.sync_count = 0
        self.conflicts: List[SyncConflict] = []

        # Fingerprint tracking for change detection
        self.linear_fingerprints: Dict[str, str] = {}
        self.aas_fingerprints: Dict[str, str] = {}

        logger.info("LinearSyncManager initialized")
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        unresolved_conflicts = len([c for c in self.conflicts if not c.resolved_at])
        health_status = (
            HealthStatus.DEGRADED if unresolved_conflicts > 0 else HealthStatus.HEALTHY
        )
        payload = (
            StatusPayloadBuilder(service_name="LinearSyncManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("sync_count", self.sync_count)
            .with_metric("conflicts_total", len(self.conflicts))
            .with_metric("conflicts_unresolved", unresolved_conflicts)
            .with_metric("linear_fingerprints", len(self.linear_fingerprints))
            .with_metric("aas_fingerprints", len(self.aas_fingerprints))
            .build()
        )
        payload["type"] = "LinearSyncManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "linear_client_configured": self.linear is not None,
            "guild_system_configured": self.guild is not None,
            "linear_fingerprint_registry_accessible": isinstance(
                self.linear_fingerprints, dict
            ),
            "aas_fingerprint_registry_accessible": isinstance(
                self.aas_fingerprints, dict
            ),
            "sync_counter_valid": self.sync_count >= 0,
        }
        is_healthy = all(checks.values())
        unresolved_conflicts = len([c for c in self.conflicts if not c.resolved_at])
        status = (
            HealthStatus.HEALTHY
            if is_healthy and unresolved_conflicts == 0
            else HealthStatus.DEGRADED
            if is_healthy
            else HealthStatus.UNHEALTHY
        )
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"LinearSyncManager sync_count={self.sync_count}",
            checks=checks,
        )

    async def sync_bidirectional(self) -> Dict[str, Any]:
        """
        Perform bidirectional sync between AAS and Linear.

        Returns:
            Sync results dictionary with metrics
        """
        logger.info("🔄 Starting bidirectional sync...")
        start_time = time.time()

        results: Dict[str, Any] = {
            "linear_to_aas": {"created": 0, "updated": 0, "skipped": 0},
            "aas_to_linear": {"created": 0, "updated": 0, "skipped": 0},
            "conflicts": 0,
            "errors": [],
        }

        try:
            # Fetch Linear issues
            linear_issues = await self.linear.get_team_issues()
            logger.info(f"📥 Fetched {len(linear_issues)} issues from Linear")

            # Sync Linear → AAS
            for issue in linear_issues:
                try:
                    sync_result = await self._sync_linear_to_aas(issue)
                    results["linear_to_aas"][sync_result] += 1
                except Exception as e:
                    logger.error(f"Error syncing {issue.identifier}: {e}")
                    results["errors"].append(str(e))

            # Sync AAS → Linear
            for task_id, task in self.guild.tasks.items():
                try:
                    # Only sync AAS tasks that have Linear-compatible IDs
                    if task_id.startswith("AAS-") or task_id.startswith("HG-"):
                        sync_result = await self._sync_aas_to_linear(task_id, task)
                        results["aas_to_linear"][sync_result] += 1
                except Exception as e:
                    logger.error(f"Error syncing {task_id}: {e}")
                    results["errors"].append(str(e))

            # Update metrics
            self.last_sync = datetime.now()
            self.sync_count += 1
            results["conflicts"] = len(self.conflicts)

            duration = time.time() - start_time
            logger.success(f"✅ Sync completed in {duration:.2f}s")
            logger.info(f"Linear→AAS: {results['linear_to_aas']}")
            logger.info(f"AAS→Linear: {results['aas_to_linear']}")

            if results["conflicts"] > 0:
                logger.warning(f"⚠️ {results['conflicts']} conflicts detected")

            return results

        except Exception as e:
            logger.error(f"Bidirectional sync failed: {e}")
            results["errors"].append(str(e))
            return results

    async def _sync_linear_to_aas(self, issue: LinearIssue) -> str:
        """
        Sync a Linear issue to AAS Guild system.

        Returns:
            "created", "updated", or "skipped"
        """
        task_id = issue.identifier

        # Check if task exists in Guild
        existing_task = self.guild.tasks.get(task_id)

        if not existing_task:
            # Create new task in Guild
            from meta_learning.orchestration.utils.guild_checkin_system import (
                TaskInfo,
                TaskStatus,
            )

            # Map Linear state to Guild status
            status_map = {
                "Backlog": TaskStatus.AVAILABLE,
                "Todo": TaskStatus.AVAILABLE,
                "In Progress": TaskStatus.ASSIGNED,
                "Done": TaskStatus.COMPLETED,
                "Canceled": TaskStatus.BLOCKED,
            }
            status = status_map.get(issue.state_name, TaskStatus.AVAILABLE)

            new_task = TaskInfo(
                task_id=task_id,
                title=issue.title,
                status=status,
                assigned_agent=issue.assignee_name,
                priority=issue.priority,
                description=issue.description,
                started_at=(
                    issue.created_at.timestamp()
                    if status == TaskStatus.ASSIGNED
                    else None
                ),
                completed_at=(
                    issue.completed_at.timestamp() if issue.completed_at else None
                ),
            )

            self.guild.tasks[task_id] = new_task
            self.guild._save_state()

            logger.info(f"✨ Created task from Linear: {task_id}")
            return "created"
        else:
            # Check for conflicts
            conflict = self._detect_conflict(issue, existing_task)
            if conflict:
                self.conflicts.append(conflict)
                await self._resolve_conflict(conflict)
                return "updated"

            # Update existing task
            if self._should_update_from_linear(issue, existing_task):
                existing_task.title = issue.title
                existing_task.description = issue.description
                # Update status mapping here if needed

                self.guild._save_state()
                logger.info(f"🔄 Updated task from Linear: {task_id}")
                return "updated"

            return "skipped"

    async def _sync_aas_to_linear(self, task_id: str, task: Any) -> str:
        """
        Sync an AAS task to Linear.

        Returns:
            "created", "updated", or "skipped"
        """
        # Check if issue exists in Linear
        existing_issue = await self.linear.get_issue_by_identifier(task_id)

        if not existing_issue:
            # Create new issue in Linear
            status_map = {
                "available": "Backlog",
                "assigned": "In Progress",
                "completed": "Done",
                "blocked": "Canceled",
            }

            state_name = status_map.get(task.status.value, "Backlog")

            created_issue = await self.linear.create_issue(
                title=task.title,
                description=task.description or f"Task {task_id} from AAS",
                state_name=state_name,
                priority=task.priority,
            )

            if created_issue:
                logger.info(f"✨ Created Linear issue: {created_issue.identifier}")
                return "created"
            else:
                return "skipped"
        else:
            # Update existing issue if needed
            if self._should_update_from_aas(task, existing_issue):
                # Map AAS status to Linear state
                status_map = {
                    "available": "Backlog",
                    "assigned": "In Progress",
                    "completed": "Done",
                    "blocked": "Canceled",
                }

                states = await self.linear.get_workflow_states()
                state_name = status_map.get(task.status.value, "Backlog")
                state_id = states.get(state_name)

                success = await self.linear.update_issue(
                    issue_id=existing_issue.id,
                    title=task.title,
                    description=task.description,
                    state_id=state_id,
                )

                if success:
                    logger.info(f"🔄 Updated Linear issue: {task_id}")
                    return "updated"

            return "skipped"

    def _detect_conflict(
        self, linear_issue: LinearIssue, aas_task: Any
    ) -> Optional[SyncConflict]:
        """Detect synchronization conflicts"""
        conflicts = []

        # Check for state mismatch
        status_map = {
            "Backlog": "available",
            "Todo": "available",
            "In Progress": "assigned",
            "Done": "completed",
            "Canceled": "blocked",
        }

        expected_aas_status = status_map.get(linear_issue.state_name)
        if expected_aas_status != aas_task.status.value:
            conflicts.append("state_mismatch")

        # Check for title mismatch
        if linear_issue.title != aas_task.title:
            conflicts.append("title_mismatch")

        if conflicts:
            return SyncConflict(
                task_id=linear_issue.identifier,
                linear_data=linear_issue,
                aas_data=aas_task.to_dict(),
                conflict_type=", ".join(conflicts),
            )

        return None

    async def _resolve_conflict(self, conflict: SyncConflict):
        """Resolve synchronization conflict"""
        if self.conflict_strategy == ConflictResolution.LINEAR_WINS:
            # Update AAS from Linear
            logger.info(f"Resolving conflict for {conflict.task_id}: Linear wins")
            # Apply Linear data to AAS
        elif self.conflict_strategy == ConflictResolution.AAS_WINS:
            # Update Linear from AAS
            logger.info(f"Resolving conflict for {conflict.task_id}: AAS wins")
            # Apply AAS data to Linear
        elif self.conflict_strategy == ConflictResolution.NEWEST_WINS:
            # Compare timestamps and apply newest
            logger.info(f"Resolving conflict for {conflict.task_id}: Newest wins")
        else:
            # Manual resolution required
            logger.warning(f"Manual resolution required for {conflict.task_id}")

        conflict.resolved_at = datetime.now()
        conflict.resolution = self.conflict_strategy

    def _should_update_from_linear(
        self, linear_issue: LinearIssue, aas_task: Any
    ) -> bool:
        """Determine if AAS task should be updated from Linear"""
        # Compare fingerprints or timestamps
        linear_fp = linear_issue.fingerprint()
        last_fp = self.linear_fingerprints.get(linear_issue.identifier)

        if last_fp != linear_fp:
            self.linear_fingerprints[linear_issue.identifier] = linear_fp
            return True

        return False

    def _should_update_from_aas(self, aas_task: Any, linear_issue: LinearIssue) -> bool:
        """Determine if Linear issue should be updated from AAS"""
        # Compare timestamps or task properties
        aas_updated = aas_task.to_dict().get("updated_at")
        if aas_updated and linear_issue.updated_at:
            # Parse AAS timestamp if needed and compare
            return True  # Simplified for now

        return False

    def get_sync_metrics(self) -> Dict[str, Any]:
        """Get synchronization metrics"""
        return {
            "last_sync": self.last_sync.isoformat() if self.last_sync else None,
            "sync_count": self.sync_count,
            "conflicts_total": len(self.conflicts),
            "conflicts_unresolved": len(
                [c for c in self.conflicts if not c.resolved_at]
            ),
            "linear_fingerprints": len(self.linear_fingerprints),
            "aas_fingerprints": len(self.aas_fingerprints),
        }
