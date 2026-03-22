from __future__ import annotations

import asyncio
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Protocol, Union


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SessionStatus(str, Enum):
    ACTIVE = "active"
    ERROR = "error"
    VALIDATING = "validating"
    COMPLETE = "complete"


class Layer(str, Enum):
    ORCHESTRATION = "orchestration"
    RESEARCH = "research"
    PROCESSING = "processing"
    REFLECTOR = "reflector"
    INVESTIGATION = "investigation"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    STALLED = "stalled"
    COMPLETED = "completed"
    FAILED = "failed"
    SELF_HEALING_REQUIRED = "self-healing-required"


@dataclass
class TaskSpec:
    layer: Layer
    payload: Dict[str, Any] = field(default_factory=dict)
    id: Optional[str] = None
    depends_on: List[str] = field(default_factory=list)


@dataclass
class TaskRecord:
    id: str
    layer: str
    status: str
    payload: Dict[str, Any]
    output: Dict[str, Any] = field(default_factory=dict)
    validation_score: float = 0.0
    attempts: int = 0
    depends_on: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "layer": self.layer,
            "status": self.status,
            "payload": dict(self.payload),
            "output": dict(self.output),
            "validation_score": self.validation_score,
            "attempts": self.attempts,
            "depends_on": list(self.depends_on),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "TaskRecord":
        return cls(
            id=str(value.get("id") or ""),
            layer=str(value.get("layer") or Layer.RESEARCH.value),
            status=str(value.get("status") or TaskStatus.PENDING.value),
            payload=dict(value.get("payload") or {}),
            output=dict(value.get("output") or {}),
            validation_score=float(value.get("validation_score") or 0.0),
            attempts=int(value.get("attempts") or 0),
            depends_on=[str(item) for item in (value.get("depends_on") or [])],
            created_at=str(value.get("created_at") or _utc_now()),
            updated_at=str(value.get("updated_at") or _utc_now()),
        )


@dataclass
class BlackboardMemory:
    objective: str
    tasks: List[TaskRecord] = field(default_factory=list)
    governance_logs: List[Dict[str, Any]] = field(default_factory=list)
    error_trace: List[Dict[str, Any]] = field(default_factory=list)
    processing_guidance: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "objective": self.objective,
            "tasks": [task.to_dict() for task in self.tasks],
            "governance_logs": [dict(log) for log in self.governance_logs],
            "error_trace": [dict(item) for item in self.error_trace],
            "processing_guidance": list(self.processing_guidance),
        }

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "BlackboardMemory":
        tasks = []
        for item in value.get("tasks") or []:
            if isinstance(item, dict):
                tasks.append(TaskRecord.from_dict(item))
        return cls(
            objective=str(value.get("objective") or ""),
            tasks=tasks,
            governance_logs=[
                dict(item)
                for item in (value.get("governance_logs") or [])
                if isinstance(item, dict)
            ],
            error_trace=[
                dict(item)
                for item in (value.get("error_trace") or [])
                if isinstance(item, dict)
            ],
            processing_guidance=[
                str(item) for item in (value.get("processing_guidance") or [])
            ],
        )


@dataclass
class BlackboardState:
    session_id: str
    status: str
    current_layer: str
    memory: BlackboardMemory

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "status": self.status,
            "current_layer": self.current_layer,
            "memory": self.memory.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "BlackboardState":
        memory_value = value.get("memory") or {}
        if not isinstance(memory_value, dict):
            memory_value = {}
        return cls(
            session_id=str(value.get("session_id") or ""),
            status=str(value.get("status") or SessionStatus.ACTIVE.value),
            current_layer=str(value.get("current_layer") or Layer.ORCHESTRATION.value),
            memory=BlackboardMemory.from_dict(memory_value),
        )


@dataclass
class AgentOutcome:
    status: TaskStatus
    output: Dict[str, Any] = field(default_factory=dict)
    validation_score: float = 1.0
    errors: List[str] = field(default_factory=list)
    requested_tasks: List[TaskSpec] = field(default_factory=list)
    feedback: str = ""

    @classmethod
    def from_value(cls, value: Any) -> "AgentOutcome":
        if isinstance(value, AgentOutcome):
            return value
        if isinstance(value, dict):
            status_raw = str(value.get("status") or TaskStatus.COMPLETED.value)
            try:
                status = TaskStatus(status_raw)
            except ValueError:
                status = TaskStatus.FAILED

            requested_specs: List[TaskSpec] = []
            for item in value.get("requested_tasks") or []:
                if not isinstance(item, dict):
                    continue
                layer_raw = str(item.get("layer") or Layer.RESEARCH.value)
                try:
                    layer = Layer(layer_raw)
                except ValueError:
                    layer = Layer.RESEARCH
                requested_specs.append(
                    TaskSpec(
                        id=item.get("id"),
                        layer=layer,
                        payload=dict(item.get("payload") or {}),
                        depends_on=list(item.get("depends_on") or []),
                    )
                )

            output = value.get("output")
            if not isinstance(output, dict):
                output = {"value": output}

            return cls(
                status=status,
                output=output,
                validation_score=float(value.get("validation_score") or 0.0),
                errors=[str(item) for item in (value.get("errors") or [])],
                requested_tasks=requested_specs,
                feedback=str(value.get("feedback") or ""),
            )
        return cls(
            status=TaskStatus.FAILED,
            output={},
            validation_score=0.0,
            errors=[f"Invalid agent outcome type: {type(value).__name__}"],
            feedback="invalid agent outcome",
        )


class GovernanceMemory(Protocol):
    def add(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> None: ...

    def query(self, query: str, limit: int = 3) -> List[Dict[str, Any]]: ...


class SessionStore(Protocol):
    def save(self, state: Dict[str, Any]) -> None: ...

    def load(self, session_id: str) -> Optional[Dict[str, Any]]: ...

    def list_recent(self, limit: int = 20) -> List[Dict[str, Any]]: ...


class InMemoryGovernanceMemory:
    def __init__(self) -> None:
        self._entries: List[Dict[str, Any]] = []

    def add(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        tokens = self._tokenize(text)
        self._entries.append(
            {
                "text": text,
                "metadata": dict(metadata or {}),
                "tokens": tokens,
                "timestamp": _utc_now(),
            }
        )

    def query(self, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        target = self._tokenize(query)
        if not target:
            return []
        ranked: List[Dict[str, Any]] = []
        for entry in self._entries:
            overlap = len(target.intersection(entry.get("tokens") or set()))
            if overlap <= 0:
                continue
            ranked.append(
                {
                    "score": overlap,
                    "text": entry["text"],
                    "metadata": dict(entry.get("metadata") or {}),
                    "timestamp": entry.get("timestamp"),
                }
            )
        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked[: max(1, limit)]

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        parts = [part.strip().lower() for part in str(text).replace("_", " ").split()]
        return {part for part in parts if part}


class SQLiteGovernanceMemory:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS governance_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    text TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def add(self, text: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        payload = json.dumps(dict(metadata or {}), ensure_ascii=True)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO governance_memory (ts, text, metadata_json) VALUES (?, ?, ?)",
                (_utc_now(), str(text), payload),
            )
            conn.commit()

    def query(self, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        tokens = [token for token in InMemoryGovernanceMemory._tokenize(query) if token]
        if not tokens:
            return []

        conditions = " OR ".join(["LOWER(text) LIKE ?" for _ in tokens])
        params: List[Any] = [f"%{token}%" for token in tokens]
        sql = (
            "SELECT ts, text, metadata_json FROM governance_memory "
            f"WHERE {conditions} ORDER BY id DESC LIMIT ?"
        )
        params.append(max(1, int(limit)))

        results: List[Dict[str, Any]] = []
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        for ts, text, metadata_json in rows:
            try:
                metadata = json.loads(metadata_json or "{}")
            except json.JSONDecodeError:
                metadata = {}
            results.append(
                {
                    "score": 1,
                    "text": str(text),
                    "metadata": metadata if isinstance(metadata, dict) else {},
                    "timestamp": str(ts),
                }
            )
        return results


class SQLiteSessionStore:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS blackboard_sessions (
                    session_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    state_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save(self, state: Dict[str, Any]) -> None:
        session_id = str(state.get("session_id") or "")
        if not session_id:
            return
        payload = json.dumps(state, ensure_ascii=True)
        status = str(state.get("status") or "unknown")
        updated_at = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO blackboard_sessions (session_id, status, updated_at, state_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id)
                DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at, state_json=excluded.state_json
                """,
                (session_id, status, updated_at, payload),
            )
            conn.commit()

    def load(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT state_json FROM blackboard_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        try:
            value = json.loads(str(row[0]))
            return value if isinstance(value, dict) else None
        except json.JSONDecodeError:
            return None

    def list_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        rows: List[tuple] = []
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT session_id, status, updated_at
                FROM blackboard_sessions
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (max(1, int(limit)),),
            ).fetchall()
        return [
            {
                "session_id": str(row[0]),
                "status": str(row[1]),
                "updated_at": str(row[2]),
            }
            for row in rows
        ]


AgentCallable = Callable[
    [BlackboardState, TaskRecord],
    Union[AgentOutcome, Dict[str, Any], Awaitable[Union[AgentOutcome, Dict[str, Any]]]],
]


ProcessingExecutor = Callable[
    [str, Dict[str, Any], Optional[str]],
    Union[Any, Awaitable[Any]],
]


class BlackboardOrchestrator:
    def __init__(
        self,
        *,
        research_agent: Optional[AgentCallable] = None,
        processing_agent: Optional[AgentCallable] = None,
        investigation_agent: Optional[AgentCallable] = None,
        critic_agent: Optional[AgentCallable] = None,
        processing_executor: Optional[ProcessingExecutor] = None,
        validation_threshold: float = 0.8,
        max_correction_depth: int = 2,
        max_steps: int = 100,
        parallel_validation: bool = True,
        governance_memory: Optional[GovernanceMemory] = None,
        session_store: Optional[SessionStore] = None,
        max_token_budget_per_task: int = 12000,
        max_token_budget_per_session: int = 120000,
        model_selector: Optional[Callable[[Layer, TaskRecord], str]] = None,
        research_retriever: Optional[Callable[[str, int], List[Dict[str, Any]]]] = None,
    ) -> None:
        self.validation_threshold = max(0.0, min(1.0, validation_threshold))
        self.max_correction_depth = max(0, max_correction_depth)
        self.max_steps = max(1, max_steps)
        self.parallel_validation = bool(parallel_validation)
        self.processing_executor = processing_executor
        self.governance_memory: GovernanceMemory = (
            governance_memory or InMemoryGovernanceMemory()
        )
        self.session_store = session_store
        self.max_token_budget_per_task = max(256, int(max_token_budget_per_task))
        self.max_token_budget_per_session = max(1024, int(max_token_budget_per_session))
        self.model_selector = model_selector
        self.research_retriever = research_retriever
        self._task_token_usage: Dict[str, int] = {}
        self._session_token_usage = 0

        self.research_agent = research_agent or self._default_research_agent
        self.processing_agent = processing_agent or self._default_processing_agent
        self.investigation_agent = (
            investigation_agent or self._default_investigation_agent
        )
        self.critic_agent = critic_agent or self._default_critic_agent

    def run(
        self,
        *,
        objective: str,
        tasks: List[TaskSpec],
        session_id: str = "auto-suite-001",
    ) -> BlackboardState:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(
                self.run_async(objective=objective, tasks=tasks, session_id=session_id)
            )
        raise RuntimeError(
            "BlackboardOrchestrator.run() cannot be used inside an active event loop"
        )

    def resume(self, session_id: str) -> BlackboardState:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.resume_async(session_id))
        raise RuntimeError(
            "BlackboardOrchestrator.resume() cannot be used inside an active event loop"
        )

    async def run_async(
        self,
        *,
        objective: str,
        tasks: List[TaskSpec],
        session_id: str = "auto-suite-001",
    ) -> BlackboardState:
        self._task_token_usage = {}
        self._session_token_usage = 0
        state = BlackboardState(
            session_id=session_id,
            status=SessionStatus.ACTIVE.value,
            current_layer=Layer.ORCHESTRATION.value,
            memory=BlackboardMemory(objective=objective),
        )

        for spec in tasks:
            self._add_task(state, spec)

        self._log(
            state,
            event="session_started",
            message="Blackboard orchestration started",
            details={"objective": objective, "tasks": len(tasks)},
        )
        self._persist_session(state)
        await self._execute_loop(state)
        return state

    async def resume_async(self, session_id: str) -> BlackboardState:
        if self.session_store is None:
            raise ValueError("resume_async requires session_store to be configured")
        loaded = self.session_store.load(session_id)
        if not loaded:
            raise ValueError(f"Session not found: {session_id}")

        state = BlackboardState.from_dict(loaded)
        if not state.session_id:
            state.session_id = session_id
        if state.status in {SessionStatus.COMPLETE.value, SessionStatus.ERROR.value}:
            for task in state.memory.tasks:
                if task.status in {
                    TaskStatus.PENDING.value,
                    TaskStatus.IN_PROGRESS.value,
                    TaskStatus.SELF_HEALING_REQUIRED.value,
                }:
                    state.status = SessionStatus.ACTIVE.value
                    break

        for task in state.memory.tasks:
            if task.status == TaskStatus.IN_PROGRESS.value:
                task.status = TaskStatus.PENDING.value

        if state.status != SessionStatus.ACTIVE.value:
            self._persist_session(state)
            return state

        self._log(
            state,
            event="session_resumed",
            message="Blackboard orchestration resumed",
            details={"session_id": state.session_id},
        )
        self._persist_session(state)
        await self._execute_loop(state)
        return state

    async def _execute_loop(self, state: BlackboardState) -> None:
        step = 0
        while step < self.max_steps and state.status == SessionStatus.ACTIVE.value:
            step += 1
            state.current_layer = Layer.ORCHESTRATION.value
            next_task = self._select_next_task(state)
            if next_task is None:
                self._finalize_state(state)
                self._persist_session(state)
                break
            await self._execute_selected_task(state, next_task)
            self._persist_session(state)

        if step >= self.max_steps and state.status == SessionStatus.ACTIVE.value:
            state.status = SessionStatus.ERROR.value
            self._record_error(
                state,
                task_id="orchestrator",
                layer=Layer.ORCHESTRATION,
                message=f"Max steps exceeded ({self.max_steps})",
            )
            self._log(
                state,
                event="session_failed",
                message="Execution halted by max step guard",
            )
            self._persist_session(state)

    def _add_task(self, state: BlackboardState, spec: TaskSpec) -> TaskRecord:
        task_id = spec.id or f"T{len(state.memory.tasks) + 1}"
        existing = self._task_by_id(state, task_id)
        if existing is not None:
            return existing
        now = _utc_now()
        task = TaskRecord(
            id=task_id,
            layer=spec.layer.value,
            status=TaskStatus.PENDING.value,
            payload=dict(spec.payload),
            depends_on=list(spec.depends_on),
            created_at=now,
            updated_at=now,
        )
        state.memory.tasks.append(task)
        self._log(
            state,
            event="task_created",
            message=f"Task created: {task.id}",
            details={"layer": task.layer, "depends_on": task.depends_on},
        )
        return task

    def _task_by_id(self, state: BlackboardState, task_id: str) -> Optional[TaskRecord]:
        for task in state.memory.tasks:
            if task.id == task_id:
                return task
        return None

    def _deps_ready(self, state: BlackboardState, task: TaskRecord) -> bool:
        for dependency in task.depends_on:
            dep_task = self._task_by_id(state, dependency)
            if dep_task is None:
                return False
            if dep_task.status != TaskStatus.COMPLETED.value:
                return False
        return True

    def _select_next_task(self, state: BlackboardState) -> Optional[TaskRecord]:
        investigation_task = self._ensure_investigation_task(state)
        if (
            investigation_task is not None
            and investigation_task.status == TaskStatus.PENDING.value
        ):
            return investigation_task

        for layer in (
            Layer.RESEARCH.value,
            Layer.PROCESSING.value,
            Layer.INVESTIGATION.value,
        ):
            candidates = [
                task
                for task in state.memory.tasks
                if task.layer == layer
                and task.status == TaskStatus.PENDING.value
                and self._deps_ready(state, task)
            ]
            if candidates:
                candidates.sort(key=lambda item: (item.created_at, item.id))
                return candidates[0]
        return None

    def _ensure_investigation_task(
        self, state: BlackboardState
    ) -> Optional[TaskRecord]:
        unresolved = [
            item for item in state.memory.error_trace if not item.get("handled")
        ]
        healing_tasks = [
            task
            for task in state.memory.tasks
            if task.status == TaskStatus.SELF_HEALING_REQUIRED.value
        ]
        if not unresolved and not healing_tasks:
            return None

        for task in state.memory.tasks:
            if task.layer == Layer.INVESTIGATION.value and task.status in {
                TaskStatus.PENDING.value,
                TaskStatus.IN_PROGRESS.value,
            }:
                return task

        payload = {
            "reason": "self-healing",
            "open_errors": len(unresolved),
            "healing_tasks": [task.id for task in healing_tasks],
        }
        return self._add_task(
            state,
            TaskSpec(
                id=f"INV-{len(state.memory.tasks) + 1}",
                layer=Layer.INVESTIGATION,
                payload=payload,
            ),
        )

    async def _execute_selected_task(
        self, state: BlackboardState, task: TaskRecord
    ) -> None:
        task.status = TaskStatus.IN_PROGRESS.value
        task.updated_at = _utc_now()

        if self.model_selector is not None:
            try:
                selected_model = self.model_selector(Layer(task.layer), task)
                if selected_model:
                    task.payload.setdefault("selected_model", str(selected_model))
            except Exception as exc:
                self._record_error(
                    state,
                    task_id=task.id,
                    layer=Layer(task.layer),
                    message=f"Model selection failed: {exc}",
                )

        if task.layer == Layer.RESEARCH.value:
            state.current_layer = Layer.RESEARCH.value
            outcome = await self._run_agent(self.research_agent, state, task)
            outcome = self._enforce_token_budget(state, task, outcome)
            self._apply_outcome(state, task, outcome)
            self._run_reflector(state, task, outcome)
            return

        if task.layer == Layer.PROCESSING.value:
            state.current_layer = Layer.PROCESSING.value
            outcome = await self._run_processing_with_shadow_validation(state, task)
            outcome = self._enforce_token_budget(state, task, outcome)
            self._apply_outcome(state, task, outcome)
            self._run_reflector(state, task, outcome)
            return

        state.current_layer = Layer.INVESTIGATION.value
        outcome = await self._run_agent(self.investigation_agent, state, task)
        outcome = self._enforce_token_budget(state, task, outcome)
        self._apply_outcome(state, task, outcome)
        self._apply_investigation_results(state, task)

    async def _run_processing_with_shadow_validation(
        self, state: BlackboardState, task: TaskRecord
    ) -> AgentOutcome:
        processing_call = self._run_agent(self.processing_agent, state, task)
        if self.parallel_validation and self.critic_agent is not None:
            critic_call = self._run_agent(self.critic_agent, state, task)
            processing_outcome, critic_outcome = await asyncio.gather(
                processing_call, critic_call
            )
            processing_outcome.validation_score = min(
                processing_outcome.validation_score,
                critic_outcome.validation_score,
            )
            if critic_outcome.feedback and not processing_outcome.feedback:
                processing_outcome.feedback = critic_outcome.feedback
            if critic_outcome.errors:
                processing_outcome.errors.extend(critic_outcome.errors)
            return processing_outcome

        processing_outcome = await processing_call
        if self.critic_agent is not None:
            critic_outcome = await self._run_agent(self.critic_agent, state, task)
            processing_outcome.validation_score = min(
                processing_outcome.validation_score,
                critic_outcome.validation_score,
            )
            if critic_outcome.feedback and not processing_outcome.feedback:
                processing_outcome.feedback = critic_outcome.feedback
            if critic_outcome.errors:
                processing_outcome.errors.extend(critic_outcome.errors)
        return processing_outcome

    async def _run_agent(
        self, agent: AgentCallable, state: BlackboardState, task: TaskRecord
    ) -> AgentOutcome:
        try:
            result = agent(state, task)
            if asyncio.iscoroutine(result):
                result = await result
            return AgentOutcome.from_value(result)
        except Exception as exc:
            return AgentOutcome(
                status=TaskStatus.SELF_HEALING_REQUIRED
                if task.layer == Layer.PROCESSING.value
                else TaskStatus.FAILED,
                output={},
                validation_score=0.0,
                errors=[str(exc)],
                feedback="agent execution failed",
            )

    def _apply_outcome(
        self, state: BlackboardState, task: TaskRecord, outcome: AgentOutcome
    ) -> None:
        task.attempts += 1
        task.updated_at = _utc_now()
        task.output = dict(outcome.output)
        task.validation_score = max(0.0, min(1.0, outcome.validation_score))
        task.status = outcome.status.value

        for error in outcome.errors:
            self._record_error(state, task.id, Layer(task.layer), error)

        for spec in outcome.requested_tasks:
            self._add_task(state, spec)

        self._log(
            state,
            event="task_updated",
            message=f"Task updated: {task.id}",
            details={
                "layer": task.layer,
                "status": task.status,
                "validation_score": task.validation_score,
            },
        )

    def _apply_investigation_results(
        self, state: BlackboardState, task: TaskRecord
    ) -> None:
        if task.status != TaskStatus.COMPLETED.value:
            return

        guidance_items = task.output.get("processing_guidance") or []
        if isinstance(guidance_items, str):
            guidance_items = [guidance_items]

        for guidance in guidance_items:
            text = str(guidance).strip()
            if not text:
                continue
            if text not in state.memory.processing_guidance:
                state.memory.processing_guidance.append(text)
            self.governance_memory.add(
                text,
                metadata={"type": "processing_guidance", "task_id": task.id},
            )

        for item in state.memory.error_trace:
            item["handled"] = True

        for candidate in state.memory.tasks:
            if candidate.status != TaskStatus.SELF_HEALING_REQUIRED.value:
                continue
            candidate.status = TaskStatus.PENDING.value
            candidate.updated_at = _utc_now()
            retry_count = int(candidate.payload.get("_heal_retry_count") or 0) + 1
            candidate.payload["_heal_retry_count"] = retry_count
            if retry_count > 3:
                candidate.status = TaskStatus.FAILED.value
                self._record_error(
                    state,
                    task_id=candidate.id,
                    layer=Layer.PROCESSING,
                    message="Self-healing retry budget exhausted",
                )
                continue
            if state.memory.processing_guidance:
                candidate.payload["guidance"] = list(state.memory.processing_guidance)

        self._log(
            state,
            event="investigation_applied",
            message=f"Investigation applied by {task.id}",
            details={"guidance_count": len(state.memory.processing_guidance)},
        )

    def _run_reflector(
        self, state: BlackboardState, task: TaskRecord, outcome: AgentOutcome
    ) -> None:
        state.current_layer = Layer.REFLECTOR.value

        if task.status != TaskStatus.COMPLETED.value:
            return

        if task.validation_score >= self.validation_threshold:
            self._log(
                state,
                event="validation_pass",
                message=f"Validation passed for {task.id}",
                details={"score": task.validation_score},
            )
            return

        correction_depth = int(task.payload.get("_correction_depth") or 0)
        if correction_depth >= self.max_correction_depth:
            task.status = TaskStatus.FAILED.value
            self._record_error(
                state,
                task_id=task.id,
                layer=Layer(task.layer),
                message=(
                    "Validation remained below threshold after correction budget "
                    f"(score={task.validation_score:.2f})"
                ),
            )
            return

        correction_payload = dict(task.payload)
        correction_payload["_correction_depth"] = correction_depth + 1
        correction_payload["correction"] = {
            "source_task_id": task.id,
            "score": task.validation_score,
            "feedback": outcome.feedback or "Reflector requested correction",
        }

        correction_id = f"{task.id}.corr{correction_depth + 1}"
        self._add_task(
            state,
            TaskSpec(
                id=correction_id,
                layer=Layer(task.layer),
                payload=correction_payload,
            ),
        )
        task.status = TaskStatus.STALLED.value
        task.updated_at = _utc_now()
        state.current_layer = task.layer
        self._log(
            state,
            event="correction_requested",
            message=f"Correction task created for {task.id}",
            details={
                "correction_id": correction_id,
                "score": task.validation_score,
                "threshold": self.validation_threshold,
            },
        )

    def _finalize_state(self, state: BlackboardState) -> None:
        state.current_layer = Layer.ORCHESTRATION.value
        if any(
            task.status
            in {
                TaskStatus.PENDING.value,
                TaskStatus.IN_PROGRESS.value,
                TaskStatus.SELF_HEALING_REQUIRED.value,
            }
            for task in state.memory.tasks
        ):
            state.status = SessionStatus.ERROR.value
            self._log(
                state,
                event="session_failed",
                message="Session ended with unresolved tasks",
            )
            return

        if any(task.status == TaskStatus.FAILED.value for task in state.memory.tasks):
            state.status = SessionStatus.ERROR.value
            self._log(
                state,
                event="session_failed",
                message="Session ended with failed tasks",
            )
            return

        state.status = SessionStatus.COMPLETE.value
        self._log(
            state,
            event="session_complete",
            message="Session completed successfully",
        )

    def _record_error(
        self,
        state: BlackboardState,
        task_id: str,
        layer: Layer,
        message: str,
    ) -> None:
        entry = {
            "timestamp": _utc_now(),
            "task_id": task_id,
            "layer": layer.value,
            "message": str(message),
            "handled": False,
        }
        state.memory.error_trace.append(entry)
        self._log(
            state,
            event="error_recorded",
            message=f"Error recorded for {task_id}",
            details={"layer": layer.value, "error": str(message)},
        )

    def _log(
        self,
        state: BlackboardState,
        *,
        event: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        entry = {
            "timestamp": _utc_now(),
            "session_id": state.session_id,
            "trace_id": f"{state.session_id}:{len(state.memory.governance_logs) + 1}",
            "event": event,
            "message": message,
            "details": dict(details or {}),
        }
        state.memory.governance_logs.append(entry)
        self.governance_memory.add(
            f"{event}: {message}", metadata={"details": dict(details or {})}
        )

    def _persist_session(self, state: BlackboardState) -> None:
        if self.session_store is None:
            return
        try:
            self.session_store.save(state.to_dict())
        except Exception as exc:
            self._record_error(
                state,
                task_id="orchestrator",
                layer=Layer.ORCHESTRATION,
                message=f"Session persistence failed: {exc}",
            )

    def _estimate_tokens(self, payload: Dict[str, Any]) -> int:
        try:
            text = json.dumps(payload, ensure_ascii=True)
        except Exception:
            text = str(payload)
        return max(1, len(text) // 4)

    def _enforce_token_budget(
        self, state: BlackboardState, task: TaskRecord, outcome: AgentOutcome
    ) -> AgentOutcome:
        estimated_tokens = self._estimate_tokens(
            {
                "payload": task.payload,
                "output": outcome.output,
                "errors": outcome.errors,
                "feedback": outcome.feedback,
            }
        )

        self._session_token_usage += estimated_tokens
        self._task_token_usage[task.id] = (
            self._task_token_usage.get(task.id, 0) + estimated_tokens
        )

        if self._session_token_usage > self.max_token_budget_per_session:
            return AgentOutcome(
                status=TaskStatus.FAILED,
                output={},
                validation_score=0.0,
                errors=[
                    "Session token budget exceeded "
                    f"({self._session_token_usage}/{self.max_token_budget_per_session})"
                ],
                feedback="Stop condition triggered by budget governance",
            )

        task_usage = self._task_token_usage.get(task.id, 0)
        if task_usage > self.max_token_budget_per_task:
            return AgentOutcome(
                status=TaskStatus.FAILED,
                output={},
                validation_score=0.0,
                errors=[
                    "Task token budget exceeded "
                    f"({task_usage}/{self.max_token_budget_per_task})"
                ],
                feedback="Task halted by budget governance",
            )

        return outcome

    @staticmethod
    def _normalize_historical_fix_text(text: str) -> str:
        marker = "historical fix:"
        value = str(text).strip()
        lowered = value.lower()
        while lowered.startswith(marker):
            value = value[len(marker) :].strip()
            lowered = value.lower()
        return value

    async def _default_research_agent(
        self, state: BlackboardState, task: TaskRecord
    ) -> AgentOutcome:
        query = str(task.payload.get("query") or "").strip()
        if not query:
            requested = TaskSpec(
                id=f"{task.id}.input",
                layer=Layer.RESEARCH,
                payload={
                    "query": f"Provide required research context for {task.id}",
                    "source": "reflector-request",
                },
            )
            return AgentOutcome(
                status=TaskStatus.STALLED,
                output={"reason": "missing_query"},
                validation_score=0.0,
                requested_tasks=[requested],
                feedback="Research payload requires query",
            )

        retrieval_context: List[Dict[str, Any]] = []
        if self.research_retriever is not None:
            try:
                retrieval_context = self.research_retriever(query, 5) or []
            except Exception as exc:
                retrieval_context = [{"error": f"retriever failure: {exc}"}]
        else:
            retrieval_context = self.governance_memory.query(query, limit=3)

        summary = {
            "query": query,
            "findings": [
                f"Primary objective interpreted as: {state.memory.objective}",
                f"Research task {task.id} completed for query: {query}",
            ],
            "retrieval_context": retrieval_context,
            "sources": task.payload.get("sources") or [],
        }
        return AgentOutcome(
            status=TaskStatus.COMPLETED,
            output=summary,
            validation_score=float(task.payload.get("target_score") or 0.9),
        )

    async def _default_processing_agent(
        self, state: BlackboardState, task: TaskRecord
    ) -> AgentOutcome:
        payload = dict(task.payload)

        simulated_status = payload.get("simulate_http_status")
        if isinstance(simulated_status, int) and simulated_status >= 400:
            return AgentOutcome(
                status=TaskStatus.SELF_HEALING_REQUIRED,
                output={"http_status": simulated_status, "ok": False},
                validation_score=0.0,
                errors=[f"HTTP {simulated_status} returned by processing task"],
                feedback="Processing failed with HTTP error",
            )

        action = str(payload.get("action") or "noop").strip().lower()
        if action == "invoke_capability":
            capability = str(payload.get("capability") or "").strip()
            if not capability:
                return AgentOutcome(
                    status=TaskStatus.FAILED,
                    output={"ok": False},
                    validation_score=0.0,
                    errors=["capability is required for invoke_capability action"],
                )
            if self.processing_executor is None:
                return AgentOutcome(
                    status=TaskStatus.FAILED,
                    output={"ok": False},
                    validation_score=0.0,
                    errors=["processing_executor is not configured"],
                )

            args = dict(payload.get("args") or {})
            provider_raw = payload.get("provider")
            provider = str(provider_raw) if provider_raw is not None else None
            result = self.processing_executor(capability, args, provider)
            if asyncio.iscoroutine(result):
                result = await result

            status_code = None
            if isinstance(result, dict):
                for key in ("status_code", "http_status", "status"):
                    candidate = result.get(key)
                    if isinstance(candidate, int):
                        status_code = candidate
                        break
            if isinstance(status_code, int) and status_code >= 400:
                return AgentOutcome(
                    status=TaskStatus.SELF_HEALING_REQUIRED,
                    output={"ok": False, "result": result},
                    validation_score=0.0,
                    errors=[
                        f"Capability invocation returned HTTP status {status_code}"
                    ],
                    feedback="Router invocation returned an error status",
                )

            return AgentOutcome(
                status=TaskStatus.COMPLETED,
                output={
                    "ok": True,
                    "action": action,
                    "capability": capability,
                    "result": result,
                    "guidance_used": list(state.memory.processing_guidance),
                },
                validation_score=0.9,
            )

        return AgentOutcome(
            status=TaskStatus.COMPLETED,
            output={
                "ok": True,
                "action": action,
                "message": "No processing action requested",
            },
            validation_score=0.85,
        )

    async def _default_investigation_agent(
        self, state: BlackboardState, task: TaskRecord
    ) -> AgentOutcome:
        unresolved_errors = [
            item for item in state.memory.error_trace if not item.get("handled")
        ]
        recommendations: List[str] = []
        for error in unresolved_errors:
            message = str(error.get("message") or "")
            lowered = message.lower()
            if "401" in lowered or "403" in lowered:
                recommendations.append("Verify credentials and required permissions")
            elif "404" in lowered:
                recommendations.append("Verify endpoint path or capability id")
            elif "timeout" in lowered:
                recommendations.append("Apply retry with exponential backoff")
            elif "http" in lowered or "5" in lowered:
                recommendations.append("Add defensive retries and fallback handling")

        for trace in unresolved_errors:
            history = self.governance_memory.query(
                str(trace.get("message") or ""), limit=2
            )
            for item in history:
                text = str(item.get("text") or "").strip()
                if text:
                    normalized = self._normalize_historical_fix_text(text)
                    if normalized:
                        recommendations.append(f"Historical fix: {normalized}")

        deduped: List[str] = []
        for item in recommendations:
            entry = item.strip()
            if entry and entry not in deduped:
                deduped.append(entry)

        if not deduped:
            deduped.append("Increase input validation and add guarded fallback path")

        return AgentOutcome(
            status=TaskStatus.COMPLETED,
            output={
                "processing_guidance": deduped,
                "error_count": len(unresolved_errors),
            },
            validation_score=0.95,
        )

    async def _default_critic_agent(
        self, state: BlackboardState, task: TaskRecord
    ) -> AgentOutcome:
        payload = task.payload
        score = 1.0
        feedback = ""

        if (
            task.layer == Layer.RESEARCH.value
            and not str(payload.get("query") or "").strip()
        ):
            score = 0.2
            feedback = "query field should be non-empty"

        if (
            task.layer == Layer.PROCESSING.value
            and str(payload.get("action") or "").strip().lower() == "invoke_capability"
        ):
            capability = str(payload.get("capability") or "").strip()
            if not capability:
                score = min(score, 0.2)
                feedback = "capability is required"

        return AgentOutcome(
            status=TaskStatus.COMPLETED,
            output={"critic": "shadow", "task": task.id},
            validation_score=score,
            feedback=feedback,
        )
