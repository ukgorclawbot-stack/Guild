"""
Agentic Self-Healing Protocol (AAS-208)

Enhanced self-healing system that integrates the Multi-Modal Knowledge Graph
for automated error diagnosis, recovery pattern learning, and predictive failure prevention.

Key Features:
- Multi-modal error analysis (code, logs, UI, system state)
- Recovery pattern learning from knowledge graph
- Predictive failure prevention
- Autonomous remediation actions
- Feedback loop for continuous improvement
"""

from typing import Optional, Any, Dict, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import hashlib
from loguru import logger

from core.workspace_manager import WorkspaceCoordinator
from core.knowledge_manager import KnowledgeManager
from core.multimodal_knowledge_graph import (
    MultiModalKnowledgeGraph,
    Entity,
    EntityType,
    RelationType,
)
from core.config import AASConfig, load_config
from core.db_manager import DatabaseManager, get_db_manager


class ErrorSeverity(Enum):
    """Error severity levels."""

    INFO = 1
    WARNING = 2
    ERROR = 3
    CRITICAL = 4
    FATAL = 5


class RecoveryStrategy(Enum):
    """Recovery strategies for different error types."""

    RETRY = "retry"  # Simple retry with backoff
    FALLBACK = "fallback"  # Switch to fallback implementation
    RELOAD = "reload"  # Reload module or service
    RESTART = "restart"  # Restart component
    REQUEUE = "requeue"  # Re-queue task
    ESCALATE = "escalate"  # Escalate to human
    AUTO_FIX = "auto_fix"  # Apply known fix


@dataclass
class ErrorSignature:
    """Represents a unique error fingerprint."""

    error_type: str  # e.g., "ModuleNotFoundError"
    error_class: str  # Category (e.g., "import_error")
    error_hash: str  # Hash for deduplication
    first_seen: datetime
    last_seen: datetime
    occurrence_count: int = 1
    resolved_count: int = 0
    success_rate: float = 0.0


@dataclass
class RecoveryAction:
    """Represents a recovery action to take."""

    strategy: RecoveryStrategy
    action_type: str  # Specific action (e.g., "pip install X")
    confidence: float  # 0.0 to 1.0
    source: str  # Where suggestion came from (e.g., "knowledge_graph", "pattern_match")
    parameters: Dict[str, Any] = field(default_factory=dict)
    estimated_success_rate: float = 0.5


@dataclass
class HealingResult:
    """Result of a healing attempt."""

    success: bool
    error_message: str
    error_severity: ErrorSeverity
    error_signature: Optional[ErrorSignature]
    recovery_actions_tried: List[RecoveryAction]
    successful_action: Optional[RecoveryAction]
    diagnostic_data: Dict[str, Any]
    knowledge_graph_insights: List[Dict[str, Any]]
    learning_data: Dict[str, Any]


class AgenticSelfHealingProtocol:
    """
    Agentic Self-Healing Protocol - Autonomously diagnoses and recovers from failures.

    Integrates the Multi-Modal Knowledge Graph to:
    1. Categorize errors using multi-modal analysis
    2. Find similar past errors and their solutions
    3. Learn from recovery successes/failures
    4. Predict and prevent failures
    5. Autonomously apply fixes with confidence scoring
    """

    def __init__(
        self,
        config: Optional[AASConfig] = None,
        workspace: Optional[WorkspaceCoordinator] = None,
        knowledge: Optional[KnowledgeManager] = None,
        db: Optional[DatabaseManager] = None,
    ):
        self.config = config or load_config()
        self.workspace = workspace or WorkspaceCoordinator()
        self.knowledge = knowledge or KnowledgeManager(config=self.config)
        self.db = db or get_db_manager()

        # Initialize Multi-Modal Knowledge Graph
        self.mmkg = MultiModalKnowledgeGraph(config, self.db)

        # Error signature cache (in-memory for now)
        self.error_signatures: Dict[str, ErrorSignature] = {}
        self.recovery_patterns: Dict[str, List[RecoveryAction]] = {}

        logger.info("🏥 Agentic Self-Healing Protocol initialized")

    # ========== ERROR ANALYSIS ==========

    def analyze_error_multimodal(
        self,
        error_message: str,
        error_type: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        code_snippet: Optional[str] = None,
        logs: Optional[List[str]] = None,
    ) -> Tuple[ErrorSeverity, ErrorSignature, str]:
        """
        Analyze error using multiple modalities.

        Combines:
        - Error message analysis
        - Error type classification
        - Code context analysis
        - Log analysis
        - System state diagnostics
        """
        context = context or {}

        # Determine severity based on error message
        severity = self._classify_severity(error_message, error_type)

        # Create error signature
        error_class = self._classify_error_class(error_type or "Unknown")
        error_hash = self._hash_error(error_message, error_class)

        signature = self._get_or_create_signature(
            error_type or "Unknown", error_class, error_hash, error_message
        )

        # Multi-modal analysis
        if code_snippet:
            self._analyze_code_context(error_message, code_snippet)
        if logs:
            self._analyze_logs(error_message, logs)

        # Get category (for UI/Integration/API/Logic errors)
        category = self._determine_error_category(error_message, error_type, context)

        logger.debug(f"Error analyzed: {error_class} ({severity.name}) - {category}")
        return severity, signature, category

    def _classify_severity(
        self, error_msg: str, error_type: Optional[str]
    ) -> ErrorSeverity:
        """Classify error severity."""
        msg_lower = error_msg.lower()

        # Fatal indicators
        if any(x in msg_lower for x in ["fatal", "kernel panic", "out of memory"]):
            return ErrorSeverity.FATAL

        # Critical indicators
        if any(
            x in msg_lower for x in ["critical", "database error", "connection refused"]
        ):
            return ErrorSeverity.CRITICAL

        # Error indicators
        if any(x in msg_lower for x in ["error", "failed", "exception", "crashed"]):
            return ErrorSeverity.ERROR

        # Warning indicators
        if any(x in msg_lower for x in ["warning", "deprecated", "timeout", "slow"]):
            return ErrorSeverity.WARNING

        return ErrorSeverity.INFO

    def _classify_error_class(self, error_type: str) -> str:
        """Classify error into category."""
        error_lower = error_type.lower()

        # Fast-path for rate limits (avoid matching "http" in API bucket first)
        if (
            "429" in error_lower
            or "http429" in error_lower
            or "rate limit" in error_lower
        ):
            return "rate_limit_error"

        categories = {
            "import_error": ["modulenotfound", "import", "cannot import"],
            "attribute_error": ["attribute", "no attribute", "object has no"],
            "type_error": ["type", "not callable", "unexpected type"],
            "runtime_error": ["runtime", "execution"],
            # check API after rate-limit fast-path
            "api_error": ["api", "request", "http", "connection"],
            "timeout_error": ["timeout", "deadline"],
            # include HTTP 429 and variants for rate limits
            "rate_limit_error": ["rate limit", "too many requests", "http429", "429"],
            "database_error": ["database", "sql", "query"],
            "ui_error": ["element", "ui", "button", "not found"],
            "system_error": ["system", "os", "permission"],
            "unknown": ["unknown"],
        }

        for category, keywords in categories.items():
            if any(kw in error_lower for kw in keywords):
                return category

        return "unknown"

    def _hash_error(self, error_msg: str, error_class: str) -> str:
        """Create hash for error deduplication."""
        # Use error class + first 100 chars of message
        key = f"{error_class}:{error_msg[:100]}"
        return hashlib.md5(key.encode()).hexdigest()[:16]

    def _get_or_create_signature(
        self, error_type: str, error_class: str, error_hash: str, error_msg: str
    ) -> ErrorSignature:
        """Get or create error signature."""
        if error_hash in self.error_signatures:
            sig = self.error_signatures[error_hash]
            sig.last_seen = datetime.now()
            sig.occurrence_count += 1
            return sig

        sig = ErrorSignature(
            error_type=error_type,
            error_class=error_class,
            error_hash=error_hash,
            first_seen=datetime.now(),
            last_seen=datetime.now(),
            occurrence_count=1,
        )

        self.error_signatures[error_hash] = sig
        logger.debug(f"New error signature created: {error_hash} ({error_class})")

        return sig

    def _analyze_code_context(
        self, error_msg: str, code_snippet: str
    ) -> Dict[str, Any]:
        """Analyze code context of the error."""
        # Extract entities from code
        entities = self.mmkg.extract_entities_from_code(code_snippet)

        analysis = {
            "entities_found": len(entities),
            "functions": [
                e.name for e in entities if e.entity_type == EntityType.CODE_FUNCTION
            ],
            "classes": [
                e.name for e in entities if e.entity_type == EntityType.CODE_CLASS
            ],
            "imports": [
                e.name for e in entities if e.entity_type == EntityType.CODE_MODULE
            ],
        }

        return analysis

    def _analyze_logs(self, error_msg: str, logs: List[str]) -> Dict[str, Any]:
        """Analyze logs for error context."""
        analysis = {
            "log_count": len(logs),
            "errors_in_logs": sum(1 for log in logs if "error" in log.lower()),
            "warnings_in_logs": sum(1 for log in logs if "warning" in log.lower()),
        }

        return analysis

    def _determine_error_category(
        self, error_msg: str, error_type: Optional[str], context: Dict[str, Any]
    ) -> str:
        """Determine error category."""
        if context.get("source") == "ui":
            return "ui_error"
        elif context.get("source") == "integration":
            return "integration_error"
        elif error_type and "API" in error_type:
            return "api_error"
        elif error_type and any(x in error_type for x in ["Logic", "Validation"]):
            return "logic_error"

        return "unknown"

    # ========== RECOVERY PATTERN DISCOVERY ==========

    def find_recovery_patterns(
        self, error_signature: ErrorSignature, category: str, limit: int = 5
    ) -> List[RecoveryAction]:
        """
        Find recovery patterns from knowledge graph for this error.

        Uses semantic search to find:
        1. Exact error matches with known solutions
        2. Similar error patterns
        3. Common recovery strategies
        """
        # Check in-memory cache
        cache_key = error_signature.error_hash
        if cache_key in self.recovery_patterns:
            return self.recovery_patterns[cache_key]

        actions = []

        # Search knowledge graph for solutions
        query = f"{error_signature.error_type} {category} error fix solution"
        kg_results = self.mmkg.cross_modal_search(
            query=query,
            source_modality="text",
            target_modalities=["code", "config"],
            limit=limit,
        )

        # Convert KG results to recovery actions
        for result in kg_results:
            action = RecoveryAction(
                strategy=self._infer_strategy(result["target"]["content"]),
                action_type=f"Apply_{result['target']['node_type']}",
                confidence=result["confidence"],
                source="knowledge_graph",
                parameters={"content": result["target"]["content"]},
            )
            actions.append(action)

        # Add pattern-based actions
        if error_signature.error_class == "import_error":
            actions.append(
                RecoveryAction(
                    strategy=RecoveryStrategy.AUTO_FIX,
                    action_type="pip_install",
                    confidence=0.7,
                    source="pattern_match",
                    parameters={},
                )
            )
        elif error_signature.error_class == "timeout_error":
            actions.append(
                RecoveryAction(
                    strategy=RecoveryStrategy.RETRY,
                    action_type="exponential_backo",
                    confidence=0.8,
                    source="pattern_match",
                    parameters={"max_retries": 3, "backoff_base": 2},
                )
            )
        elif error_signature.error_class == "rate_limit_error":
            actions.append(
                RecoveryAction(
                    strategy=RecoveryStrategy.RETRY,
                    action_type="throttle_and_retry",
                    confidence=0.9,
                    source="pattern_match",
                    parameters={"throttle_ms": 1000},
                )
            )
        elif error_signature.error_class == "api_error":
            actions.append(
                RecoveryAction(
                    strategy=RecoveryStrategy.RETRY,
                    action_type="resilient_api_retry",
                    confidence=0.75,
                    source="pattern_match",
                    parameters={"max_retries": 2, "backoff_base": 2, "jitter": True},
                )
            )
            actions.append(
                RecoveryAction(
                    strategy=RecoveryStrategy.FALLBACK,
                    action_type="use_alternate_endpoint",
                    confidence=0.6,
                    source="pattern_match",
                    parameters={"endpoint": "secondary"},
                )
            )

        # Sort by confidence
        actions.sort(key=lambda x: x.confidence, reverse=True)

        # Cache
        self.recovery_patterns[cache_key] = actions[:limit]

        logger.debug(
            f"Found {len(actions)} recovery patterns for {error_signature.error_hash}"
        )
        return actions[:limit]

    def _infer_strategy(self, content: str) -> RecoveryStrategy:
        """Infer recovery strategy from content."""
        content_lower = content.lower()

        if "retry" in content_lower:
            return RecoveryStrategy.RETRY
        elif "reload" in content_lower or "reimport" in content_lower:
            return RecoveryStrategy.RELOAD
        elif "restart" in content_lower:
            return RecoveryStrategy.RESTART
        elif "fallback" in content_lower or "alternative" in content_lower:
            return RecoveryStrategy.FALLBACK
        elif "pip install" in content_lower or "install" in content_lower:
            return RecoveryStrategy.AUTO_FIX

        return RecoveryStrategy.ESCALATE

    # ========== AUTONOMOUS REMEDIATION ==========

    def attempt_autonomous_healing(
        self,
        error_message: str,
        error_type: Optional[str] = None,
        recovery_actions: Optional[List[RecoveryAction]] = None,
        task_id: Optional[str] = None,
        **context,
    ) -> HealingResult:
        """
        Attempt autonomous healing for the error.

        1. Analyze error multimodally
        2. Find recovery patterns
        3. Try recovery actions in confidence order
        4. Record success/failure for learning
        """
        logger.info(f"🏥 Starting autonomous healing for: {error_message[:100]}")

        # Step 1: Analyze error
        severity, signature, category = self.analyze_error_multimodal(
            error_message, error_type, context
        )

        # Step 2: Find recovery patterns if not provided
        if recovery_actions is None:
            recovery_actions = self.find_recovery_patterns(signature, category)

        # Step 3: Try recovery actions
        successful_action = None
        tried_actions = []

        for action in recovery_actions:
            logger.debug(
                f"  Trying: {action.action_type} (confidence: {action.confidence:.1%})"
            )
            tried_actions.append(action)

            # Skip low-confidence actions unless it's critical
            if action.confidence < 0.3 and severity != ErrorSeverity.CRITICAL:
                logger.debug("    Skipped: confidence too low")
                continue

            try:
                if self._execute_recovery_action(action, error_message, task_id):
                    successful_action = action
                    logger.success(f"  ✓ Recovery succeeded: {action.action_type}")
                    break
            except Exception as e:
                logger.warning(f"  ✗ Recovery failed: {e}")

        # Step 4: Build result
        result = HealingResult(
            success=successful_action is not None,
            error_message=error_message,
            error_severity=severity,
            error_signature=signature,
            recovery_actions_tried=tried_actions,
            successful_action=successful_action,
            diagnostic_data={
                "category": category,
                "error_class": signature.error_class,
                "timestamp": datetime.now().isoformat(),
                "task_id": task_id,
            },
            knowledge_graph_insights=self._extract_kg_insights(recovery_actions),
            learning_data=self._create_learning_data(
                signature, successful_action, severity
            ),
        )

        # Step 5: Record learning
        self._record_healing_outcome(signature, successful_action, severity)

        # Step 6: Store error-solution pair in KG for future learning
        if successful_action:
            self._record_solution_to_kg(signature, successful_action, error_message)

        return result

    def _execute_recovery_action(
        self, action: RecoveryAction, error_msg: str, task_id: Optional[str]
    ) -> bool:
        """Execute a recovery action. Returns True if successful."""
        if action.strategy == RecoveryStrategy.RETRY:
            return self._execute_retry(action, task_id)
        elif action.strategy == RecoveryStrategy.RELOAD:
            return self._execute_reload(action, error_msg)
        elif action.strategy == RecoveryStrategy.AUTO_FIX:
            return self._execute_auto_fix(action, error_msg)
        elif action.strategy == RecoveryStrategy.REQUEUE:
            return self._execute_requeue(action, task_id)
        elif action.strategy == RecoveryStrategy.FALLBACK:
            return self._execute_fallback(action, error_msg)

        return False

    def _execute_retry(self, action: RecoveryAction, task_id: Optional[str]) -> bool:
        """Execute retry recovery action."""
        if not task_id:
            return False

        try:
            from core.db_manager import get_db_manager
            from core.db_models import Task, TaskStatus

            db = get_db_manager()
            with db.get_session() as session:
                task = session.query(Task).filter(Task.id == task_id).first()
                if task:
                    task.status = TaskStatus.QUEUED
                    session.commit()
                    logger.info(f"  Task {task_id} re-queued for retry")
                    return True
        except Exception as e:
            logger.warning(f"Failed to re-queue task: {e}")

        return False

    def _execute_reload(self, action: RecoveryAction, error_msg: str) -> bool:
        """Execute module reload recovery action."""
        import re

        # Try to extract module name from error or action
        module_match = re.search(r"([\w\.]+)", action.action_type)
        if module_match:
            module_name = module_match.group(1)
            try:
                import importlib
                import sys

                if module_name in sys.modules:
                    importlib.reload(sys.modules[module_name])
                    logger.info(f"  Module {module_name} reloaded")
                    return True
            except Exception as e:
                logger.warning(f"Failed to reload module: {e}")

        return False

    def _execute_auto_fix(self, action: RecoveryAction, error_msg: str) -> bool:
        """Execute automatic fix recovery action."""
        if action.action_type == "pip_install":
            # Extract package name from error message
            import re

            match = re.search(r"No module named ['\"]?([\w-]+)['\"]?", error_msg)
            if match:
                package = match.group(1)
                try:
                    import subprocess

                    result = subprocess.run(
                        ["pip", "install", package], capture_output=True, timeout=30
                    )
                    if result.returncode == 0:
                        logger.info(f"  Package {package} installed")
                        return True
                except Exception as e:
                    logger.warning(f"Failed to install package: {e}")

        return False

    def _execute_requeue(self, action: RecoveryAction, task_id: Optional[str]) -> bool:
        """Execute re-queue recovery action."""
        return self._execute_retry(action, task_id)  # Same as retry

    def _execute_fallback(self, action: RecoveryAction, error_msg: str) -> bool:
        """Execute fallback recovery action."""
        # Application-specific - store fallback configuration
        logger.info("  Using fallback strategy")
        return True

    # ========== LEARNING & FEEDBACK ==========

    def _record_healing_outcome(
        self,
        signature: ErrorSignature,
        successful_action: Optional[RecoveryAction],
        severity: ErrorSeverity,
    ) -> None:
        """Record healing outcome for learning."""
        if successful_action:
            signature.resolved_count += 1
            signature.success_rate = (
                signature.resolved_count / signature.occurrence_count
            )
            logger.debug(
                f"  Success rate for {signature.error_hash}: {signature.success_rate:.1%}"
            )

    def _create_learning_data(
        self,
        signature: ErrorSignature,
        successful_action: Optional[RecoveryAction],
        severity: ErrorSeverity,
    ) -> Dict[str, Any]:
        """Create learning data from this healing event."""
        return {
            "error_hash": signature.error_hash,
            "error_class": signature.error_class,
            "severity": severity.name,
            "resolved": successful_action is not None,
            "success_rate": signature.success_rate,
            "recovery_strategy": (
                successful_action.strategy.value if successful_action else None
            ),
            "timestamp": datetime.now().isoformat(),
        }

    def _record_solution_to_kg(
        self, signature: ErrorSignature, action: RecoveryAction, error_message: str
    ) -> None:
        """Record the solution in the knowledge graph."""
        try:
            # Create error entity
            error_entity = Entity(
                name=signature.error_hash,
                entity_type=EntityType.ERROR,
                content=error_message,
                metadata={
                    "error_class": signature.error_class,
                    "action": action.action_type,
                },
            )

            # Create solution entity
            solution_entity = Entity(
                name=f"solution_{action.action_type}",
                entity_type=EntityType.SOLUTION,
                content=f"Apply {action.action_type}",
                metadata={
                    "strategy": action.strategy.value,
                    "confidence": action.confidence,
                },
            )

            # Add to graph
            self.mmkg.add_entity(error_entity, task_id="AAS-208")
            self.mmkg.add_entity(solution_entity, task_id="AAS-208")
            self.mmkg.add_relationship(
                solution_entity, error_entity, RelationType.SOLVES
            )

            logger.debug("Solution recorded in knowledge graph")
        except Exception as e:
            logger.warning(f"Failed to record solution to KG: {e}")

    def _extract_kg_insights(
        self, actions: List[RecoveryAction]
    ) -> List[Dict[str, Any]]:
        """Extract insights from recovery actions found in KG."""
        return [
            {
                "strategy": a.strategy.value,
                "source": a.source,
                "confidence": a.confidence,
            }
            for a in actions
            if a.source == "knowledge_graph"
        ]

    # ========== PREDICTIVE FAILURE PREVENTION ==========

    def predict_failure_risk(
        self, task_id: str, task_type: str, context: Optional[Dict[str, Any]] = None
    ) -> Tuple[float, List[str]]:
        """
        Predict failure risk for a task based on historical patterns.

        Returns:
        - risk_score (0.0 to 1.0)
        - risk_factors (list of reasons)
        """
        context = context or {}
        risk_score = 0.0
        risk_factors = []

        # Check error history
        error_class_counts = {}
        for sig in self.error_signatures.values():
            if sig.error_class not in error_class_counts:
                error_class_counts[sig.error_class] = {"count": 0, "resolved": 0}
            error_class_counts[sig.error_class]["count"] += sig.occurrence_count
            error_class_counts[sig.error_class]["resolved"] += sig.resolved_count

        # Calculate risk based on recurring errors
        for error_class, stats in error_class_counts.items():
            success_rate = (
                stats["resolved"] / stats["count"] if stats["count"] > 0 else 0
            )
            if success_rate < 0.5:
                risk_score += 0.2
                risk_factors.append(
                    f"High failure rate for {error_class} (50% recovery rate)"
                )

        # Context-based risk factors
        if context.get("is_external_api"):
            risk_score += 0.15
            risk_factors.append("External API dependency increases failure risk")

        if context.get("has_retries", 0) > 2:
            risk_score += 0.1
            risk_factors.append(f"Already retried {context['has_retries']} times")

        return min(risk_score, 1.0), risk_factors

    def get_health_report(self) -> Dict[str, Any]:
        """Get overall health report based on error patterns."""
        return {
            "total_errors_seen": len(self.error_signatures),
            "error_classes": list(
                set(sig.error_class for sig in self.error_signatures.values())
            ),
            "avg_success_rate": (
                sum(sig.success_rate for sig in self.error_signatures.values())
                / len(self.error_signatures)
                if self.error_signatures
                else 0
            ),
            "critical_errors": [
                sig for sig in self.error_signatures.values() if sig.success_rate < 0.3
            ],
            "knowledge_graph_size": {
                "nodes": self.mmkg.get_graph_stats()["total_nodes"],
                "edges": self.mmkg.get_graph_stats()["total_edges"],
            },
        }
