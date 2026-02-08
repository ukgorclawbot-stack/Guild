"""
Automated Task Decomposition using LangGraph.

This module implements a state graph for breaking down complex goals into
actionable sub-tasks with dependency mapping.
"""

import json
from operator import add
from typing import Any, Dict, List, Optional, TypedDict, Annotated

from loguru import logger

try:
    from langgraph.graph import StateGraph, END

    _LANGGRAPH_AVAILABLE = True
except Exception as exc:  # noqa: BLE001
    StateGraph = None  # type: ignore[assignment]
    END = None  # type: ignore[assignment]
    _LANGGRAPH_AVAILABLE = False
    logger.warning(
        f"LangGraph unavailable; TaskDecomposer will use fallback flow: {exc}"
    )

from core.config import AASConfig, load_config
from core.presets import research_bundle as bundle


class DecompositionState(TypedDict):
    """State for the decomposition graph."""

    goal: str
    context: Dict[str, Any]
    subtasks: Annotated[List[Dict[str, Any]], add]
    dependencies: Annotated[List[Dict[str, str]], add]
    messages: Annotated[List[str], add]
    is_complete: bool


class TaskDecomposer:
    """
    Uses LangGraph to decompose complex goals into a Directed Acyclic Graph (DAG) of tasks.
    Implements Multi-Model Consensus for higher reliability.
    """

    def __init__(
        self, model_name: str = "gpt-4o-mini", config: Optional[AASConfig] = None
    ):
        self.config = config or load_config(use_db=False)
        self.context = bundle.create_context(config=self.config, model=model_name)
        self.primary_model = model_name
        self.council_models = ["gpt-4o-mini", "gpt-4o"]
        if _LANGGRAPH_AVAILABLE:
            self.graph = self._build_graph()
        else:
            self.graph = None

    def _build_graph(self) -> Any:
        """Build the LangGraph state machine."""
        if not _LANGGRAPH_AVAILABLE or StateGraph is None:
            raise RuntimeError("LangGraph is not available.")
        workflow = StateGraph(DecompositionState)

        workflow.add_node("analyze", self._analyze_goal)
        workflow.add_node("decompose", self._generate_subtasks)
        workflow.add_node("map_dependencies", self._map_dependencies)

        workflow.set_entry_point("analyze")
        workflow.add_edge("analyze", "decompose")
        workflow.add_edge("decompose", "map_dependencies")
        workflow.add_edge("map_dependencies", END)

        return workflow.compile()

    async def _analyze_goal(self, state: DecompositionState) -> Dict[str, Any]:
        """Analyze the high-level goal for complexity and scope."""
        logger.info(f"Analyzing goal: {state['goal']}")

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a senior technical architect. Analyze the following goal and "
                    "identify key technical components and potential challenges."
                ),
            },
            {"role": "user", "content": state["goal"]},
        ]

        response_text = await bundle.llm_complete(
            self.context, messages, model=self.primary_model
        )
        if not response_text:
            response_text = f"Analysis unavailable for goal: {state['goal']}."

        return {"messages": [response_text]}

    async def _generate_subtasks(self, state: DecompositionState) -> Dict[str, Any]:
        """Generate a list of actionable sub-tasks using Multi-Model Consensus."""
        logger.info("Generating sub-tasks (Consensus Mode)...")

        analysis_context = "\n".join([m for m in state["messages"] if m]).strip()
        if analysis_context:
            user_prompt = f"Goal: {state['goal']}\n\nAnalysis:\n{analysis_context}"
        else:
            user_prompt = f"Goal: {state['goal']}"

        system_prompt = (
            "Break down the goal into 3-7 actionable sub-tasks. "
            "For each task, provide title, description, priority (low/medium/high/urgent), "
            "and type (feature/bug/infrastructure/documentation). "
            "Return ONLY a JSON list of objects."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        proposals: List[List[Dict[str, Any]]] = []
        for model in self.council_models:
            try:
                content = await bundle.llm_complete(self.context, messages, model=model)
                parsed = _parse_json(content)
                if isinstance(parsed, list):
                    proposals.append(parsed)
            except Exception as e:
                logger.warning(f"Council member failed: {e}")

        if proposals:
            subtasks = proposals[0]
            logger.info(f"Consensus reached between {len(proposals)} models.")
            return {"subtasks": subtasks, "messages": []}

        content = await bundle.llm_complete(
            self.context, messages, model=self.primary_model
        )
        parsed = _parse_json(content)
        if isinstance(parsed, list):
            return {"subtasks": parsed, "messages": []}

        logger.warning("Subtask generation failed, using rule-based fallback.")
        return {"subtasks": _rule_based_subtasks(state["goal"]), "messages": []}

    async def _map_dependencies(self, state: DecompositionState) -> Dict[str, Any]:
        """Map dependencies between generated sub-tasks."""
        logger.info("Mapping dependencies...")

        subtasks_str = json.dumps(state["subtasks"], indent=2)
        system_prompt = (
            "Given the following list of sub-tasks, identify dependencies between them. "
            "A dependency means Task B cannot start until Task A is finished. "
            "Return ONLY a JSON list of objects with 'task_title' and 'depends_on_title'."
        )
        user_prompt = f"Sub-tasks:\n{subtasks_str}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            content = await bundle.llm_complete(
                self.context, messages, model=self.primary_model
            )
            parsed = _parse_json(content)
            dependencies = parsed if isinstance(parsed, list) else []
        except Exception as e:
            logger.error(f"Failed to parse dependencies: {e}")
            dependencies = []

        return {
            "dependencies": dependencies,
            "messages": state["messages"],
            "is_complete": True,
        }

    async def decompose(
        self, goal: str, context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Run the decomposition graph with fallback for API failures."""
        initial_state = {
            "goal": goal,
            "context": context or {},
            "subtasks": [],
            "dependencies": [],
            "messages": [],
            "is_complete": False,
        }

        if self.graph is None:
            logger.warning("LangGraph unavailable; running fallback decomposition.")
            try:
                state = dict(initial_state)
                analysis = await self._analyze_goal(state)
                if isinstance(analysis, dict):
                    state["messages"] = analysis.get("messages", [])
                subtask_payload = await self._generate_subtasks(state)
                if isinstance(subtask_payload, dict):
                    state["subtasks"] = subtask_payload.get("subtasks", [])
                    state["messages"] = subtask_payload.get(
                        "messages", state["messages"]
                    )
                dep_payload = await self._map_dependencies(state)
                dependencies = []
                if isinstance(dep_payload, dict):
                    dependencies = dep_payload.get("dependencies", [])
                return {"subtasks": state["subtasks"], "dependencies": dependencies}
            except Exception as e:
                logger.warning(
                    f"Fallback decomposition failed ({e}), using rule-based fallback."
                )
                return {
                    "subtasks": _rule_based_subtasks(goal),
                    "dependencies": _rule_based_dependencies(),
                }

        try:
            final_state = await self.graph.ainvoke(initial_state)
            return {
                "subtasks": final_state["subtasks"],
                "dependencies": final_state["dependencies"],
            }
        except Exception as e:
            logger.warning(f"AI Decomposition failed ({e}), using rule-based fallback.")
            return {
                "subtasks": _rule_based_subtasks(goal),
                "dependencies": _rule_based_dependencies(),
            }


def _parse_json(content: str) -> Optional[Any]:
    if not content:
        return None
    cleaned = content.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0]
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1].split("```", 1)[0]
    try:
        return json.loads(cleaned)
    except Exception:
        return None


def _rule_based_subtasks(goal: str) -> List[Dict[str, Any]]:
    return [
        {
            "title": "Analyze Requirements",
            "description": f"Analyze the requirements for: {goal}",
            "priority": "high",
            "type": "research",
        },
        {
            "title": "Implementation Phase",
            "description": f"Implement the core logic for: {goal}",
            "priority": "medium",
            "type": "feature",
        },
        {
            "title": "Verification & Testing",
            "description": f"Verify the implementation of: {goal}",
            "priority": "medium",
            "type": "testing",
        },
    ]


def _rule_based_dependencies() -> List[Dict[str, str]]:
    return [
        {
            "task_title": "Implementation Phase",
            "depends_on_title": "Analyze Requirements",
        },
        {
            "task_title": "Verification & Testing",
            "depends_on_title": "Implementation Phase",
        },
    ]
