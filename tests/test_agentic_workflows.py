"""
Tests for LangGraph-based Agentic Workflows (AAS-007).

Covers workflow graph construction, state management, execution,
and integration with AgenticSelfHealingProtocol.
"""

import pytest
from typing import Dict, Any
from datetime import datetime
import asyncio

from core.agentic_workflows import (
    WorkflowState, WorkflowNode, WorkflowGraph, AgentWorkflowExecutor,
    NodeType, StateChange, create_reasoning_workflow
)


class TestWorkflowState:
    """Test WorkflowState data structure."""
    
    def test_state_initialization(self):
        """Workflow state initializes with default values."""
        state = WorkflowState()
        assert state.workflow_id
        assert state.step == 0
        assert state.messages == []
        assert state.context == {}
        assert state.decisions_made == []
        assert state.errors == []
    
    def test_add_message(self):
        """Messages can be added to state."""
        state = WorkflowState()
        state.add_message("user", "Hello, assistant!", metadata={"source": "test"})
        
        assert len(state.messages) == 1
        assert state.messages[0]["role"] == "user"
        assert state.messages[0]["content"] == "Hello, assistant!"
        assert state.messages[0]["metadata"]["source"] == "test"
    
    def test_add_context(self):
        """Context can be added to state."""
        state = WorkflowState()
        state.add_context("key1", "value1")
        state.add_context("key2", {"nested": "value2"})
        
        assert state.context["key1"] == "value1"
        assert state.context["key2"]["nested"] == "value2"
    
    def test_record_decision(self):
        """Decisions can be recorded."""
        state = WorkflowState()
        state.record_decision("branch", "high priority", ["branch_a", "branch_b"])
        
        assert len(state.decisions_made) == 1
        assert state.decisions_made[0]["decision"] == "branch"
        assert state.decisions_made[0]["reason"] == "high priority"
        assert "branch_a" in state.decisions_made[0]["options_considered"]
    
    def test_record_error(self):
        """Errors can be recorded."""
        state = WorkflowState()
        state.record_error("Test error message")
        
        assert len(state.errors) == 1
        error_entry = state.errors[0]
        assert isinstance(error_entry, dict)
        assert error_entry.get("error") == "Test error message"
        assert error_entry.get("step") == 0
    
    def test_state_to_dict(self):
        """State can be converted to dictionary."""
        state = WorkflowState()
        state.add_message("assistant", "Response")
        state.add_context("key", "value")
        
        state_dict = state.to_dict()
        assert "workflow_id" in state_dict
        assert "messages" in state_dict
        assert "context" in state_dict
        assert len(state_dict["messages"]) == 1
        assert state_dict["context"]["key"] == "value"


class TestWorkflowNode:
    """Test WorkflowNode structure."""
    
    async def test_node_initialization(self):
        """Node initializes with correct values."""
        async def dummy_handler(state):
            return {"result": "success"}
        
        node = WorkflowNode(
            name="test_node",
            node_type=NodeType.ACTION,
            description="Test action node",
            handler=dummy_handler,
            next_nodes={"success": "next_node"}
        )
        
        assert node.name == "test_node"
        assert node.node_type == NodeType.ACTION
        assert node.next_nodes["success"] == "next_node"
    
    @pytest.mark.asyncio
    async def test_node_execution_success(self):
        """Node execution handles success case."""
        async def handler(state):
            state.add_message("node", "Executed")
            return {"result": "success"}
        
        node = WorkflowNode(
            name="success_node",
            node_type=NodeType.ACTION,
            description="Success node",
            handler=handler,
            next_nodes={"default": "next"}
        )
        
        state = WorkflowState()
        result = await node.execute(state)
        
        assert result["success"] is True
        assert result["result"]["result"] == "success"
        assert len(state.messages) == 1
    
    @pytest.mark.asyncio
    async def test_node_execution_error(self):
        """Node execution handles error case."""
        async def failing_handler(state):
            raise ValueError("Simulated error")
        
        node = WorkflowNode(
            name="error_node",
            node_type=NodeType.ACTION,
            description="Error node",
            handler=failing_handler,
            next_nodes={"error": "error_handler"}
        )
        
        state = WorkflowState()
        result = await node.execute(state)
        
        assert result["success"] is False
        assert "error" in result
        assert len(state.errors) == 1


class TestWorkflowGraph:
    """Test WorkflowGraph structure and management."""
    
    def test_graph_initialization(self):
        """Graph initializes correctly."""
        graph = WorkflowGraph("test_workflow", "Test workflow")
        assert graph.name == "test_workflow"
        assert graph.description == "Test workflow"
        assert len(graph.nodes) == 0
    
    def test_add_node(self):
        """Nodes can be added to graph."""
        async def handler(state):
            return {"result": "ok"}
        
        graph = WorkflowGraph("test_workflow")
        graph.add_node(
            "node1",
            NodeType.ACTION,
            "First node",
            handler
        )
        
        assert "node1" in graph.nodes
        assert graph.nodes["node1"].name == "node1"
        assert graph.initial_node == "node1"
    
    def test_add_edge(self):
        """Edges can be added between nodes."""
        async def handler(state):
            return {}
        
        graph = WorkflowGraph("test_workflow")
        graph.add_node("node1", NodeType.ACTION, "Node 1", handler)
        graph.add_node("node2", NodeType.ACTION, "Node 2", handler)
        graph.add_edge("node1", "node2")
        
        assert graph.nodes["node1"].next_nodes["default"] == "node2"
    
    def test_multiple_edges(self):
        """Multiple edges from one node with conditions."""
        async def handler(state):
            return {}
        
        graph = WorkflowGraph("test_workflow")
        graph.add_node("decision", NodeType.DECISION, "Decision", handler)
        graph.add_node("branch_a", NodeType.ACTION, "Branch A", handler)
        graph.add_node("branch_b", NodeType.ACTION, "Branch B", handler)
        
        graph.add_edge("decision", "branch_a", "condition_a")
        graph.add_edge("decision", "branch_b", "condition_b")
        
        assert graph.nodes["decision"].next_nodes["condition_a"] == "branch_a"
        assert graph.nodes["decision"].next_nodes["condition_b"] == "branch_b"
    
    def test_compile_graph(self):
        """Graph can be compiled to executable form."""
        async def handler(state):
            return {}
        
        graph = WorkflowGraph("test_workflow")
        graph.add_node("start", NodeType.ACTION, "Start", handler)
        
        compiled = graph.compile()
        # Should not raise exception (LangGraph may not be available)
        assert compiled is None or hasattr(compiled, 'ainvoke')


class TestAgentWorkflowExecutor:
    """Test AgentWorkflowExecutor."""
    
    def test_executor_initialization(self):
        """Executor initializes correctly."""
        executor = AgentWorkflowExecutor("test_executor")
        assert executor.name == "test_executor"
        assert len(executor.workflows) == 0
        assert len(executor.tools) == 0
    
    def test_register_workflow(self):
        """Workflows can be registered."""
        async def handler(state):
            return {}
        
        executor = AgentWorkflowExecutor()
        workflow = WorkflowGraph("test_wf")
        workflow.add_node("node", NodeType.ACTION, "Test", handler)
        
        executor.register_workflow(workflow)
        assert "test_wf" in executor.workflows
    
    def test_register_tool(self):
        """Tools can be registered."""
        async def tool_handler():
            return "result"
        
        executor = AgentWorkflowExecutor()
        executor.register_tool("test_tool", tool_handler, "Test tool")
        
        assert "test_tool" in executor.tools
        tool_info = executor.tools["test_tool"]
        assert isinstance(tool_info, dict)
        assert tool_info.get("description") == "Test tool"
    
    @pytest.mark.asyncio
    async def test_execute_workflow(self):
        """Workflow can be executed."""
        async def handler(state):
            state.add_message("system", "Step completed")
            return {"next_node": "end"}
        
        executor = AgentWorkflowExecutor()
        workflow = WorkflowGraph("simple_wf")
        workflow.add_node("step1", NodeType.ACTION, "Step 1", handler)
        
        executor.register_workflow(workflow)
        
        final_state = await executor.execute_workflow(
            "simple_wf",
            {"initial": "context"}
        )
        
        assert final_state.context["initial"] == "context"
        assert len(final_state.messages) >= 1
    
    @pytest.mark.asyncio
    async def test_execute_workflow_not_found(self):
        """Executing non-existent workflow raises error."""
        executor = AgentWorkflowExecutor()
        
        with pytest.raises(ValueError):
            await executor.execute_workflow("nonexistent_workflow")
    
    @pytest.mark.asyncio
    async def test_execution_history(self):
        """Execution history is recorded."""
        async def handler(state):
            return {"next_node": "end"}
        
        executor = AgentWorkflowExecutor()
        workflow = WorkflowGraph("tracked_wf")
        workflow.add_node("node", NodeType.ACTION, "Test", handler)
        executor.register_workflow(workflow)
        
        await executor.execute_workflow("tracked_wf")
        await executor.execute_workflow("tracked_wf")
        
        summary = executor.get_execution_summary()
        assert summary["total_executions"] == 2
        assert "tracked_wf" in summary["workflows_used"]
    
    def test_execution_summary(self):
        """Execution summary provides useful information."""
        async def handler(state):
            return {}
        
        executor = AgentWorkflowExecutor()
        executor.register_tool("tool1", handler, "Tool 1")
        executor.register_tool("tool2", handler, "Tool 2")
        
        summary = executor.get_execution_summary()
        assert summary["total_executions"] == 0
        assert len(summary["tools_registered"]) == 2


class TestReasoningWorkflow:
    """Test pre-built reasoning workflow."""
    
    def test_reasoning_workflow_creation(self):
        """Reasoning workflow can be created."""
        workflow = create_reasoning_workflow()
        
        assert workflow.name == "reasoning_workflow"
        assert "think" in workflow.nodes
        assert "plan" in workflow.nodes
        assert "act" in workflow.nodes
        assert "observe" in workflow.nodes
    
    def test_reasoning_workflow_structure(self):
        """Reasoning workflow has correct structure."""
        workflow = create_reasoning_workflow()
        
        # Check initial node
        assert workflow.initial_node == "think"
        
        # Check node types
        assert workflow.nodes["think"].node_type == NodeType.DECISION
        assert workflow.nodes["plan"].node_type == NodeType.ACTION
        assert workflow.nodes["act"].node_type == NodeType.TOOL_USE
        assert workflow.nodes["observe"].node_type == NodeType.CHECKPOINT
    
    @pytest.mark.asyncio
    async def test_reasoning_workflow_execution(self):
        """Reasoning workflow executes through all steps."""
        executor = AgentWorkflowExecutor()
        workflow = create_reasoning_workflow()
        executor.register_workflow(workflow)
        
        state = await executor.execute_workflow("reasoning_workflow")
        
        # Should have messages from all nodes
        assert len(state.messages) >= 4


class TestWorkflowIntegration:
    """Integration tests for complete workflows."""
    
    @pytest.mark.asyncio
    async def test_multi_step_workflow(self):
        """Complex multi-step workflow executes correctly."""
        steps_executed = []
        
        async def step1(state):
            steps_executed.append(1)
            state.add_message("step1", "Done")
            return {"next_node": "step2"}
        
        async def step2(state):
            steps_executed.append(2)
            state.add_message("step2", "Done")
            return {"next_node": "step3"}
        
        async def step3(state):
            steps_executed.append(3)
            state.add_message("step3", "Done")
            return {"next_node": "end"}
        
        executor = AgentWorkflowExecutor()
        workflow = WorkflowGraph("multi_step")
        
        workflow.add_node("step1", NodeType.ACTION, "Step 1", step1)
        workflow.add_node("step2", NodeType.ACTION, "Step 2", step2)
        workflow.add_node("step3", NodeType.ACTION, "Step 3", step3)
        
        workflow.add_edge("step1", "step2")
        workflow.add_edge("step2", "step3")
        
        executor.register_workflow(workflow)
        state = await executor.execute_workflow("multi_step")
        
        assert steps_executed == [1, 2, 3]
        assert len(state.messages) == 3
    
    @pytest.mark.asyncio
    async def test_branching_workflow(self):
        """Workflow with conditional branching."""
        async def decision(state):
            state.record_decision("route", "priority check", ["high_priority", "normal"])
            value = state.context.get("priority", "normal")
            return {"next_node": "high_priority" if value == "high" else "normal"}
        
        async def high_priority_handler(state):
            state.add_message("system", "Processing high priority")
            return {"next_node": "end"}
        
        async def normal_handler(state):
            state.add_message("system", "Processing normal priority")
            return {"next_node": "end"}
        
        executor = AgentWorkflowExecutor()
        workflow = WorkflowGraph("branching")
        
        workflow.add_node("decision", NodeType.DECISION, "Decide route", decision)
        workflow.add_node("high_priority", NodeType.ACTION, "High priority", high_priority_handler)
        workflow.add_node("normal", NodeType.ACTION, "Normal priority", normal_handler)
        
        workflow.add_edge("decision", "high_priority")
        workflow.add_edge("decision", "normal")
        
        executor.register_workflow(workflow)
        
        # Test high priority path
        state = await executor.execute_workflow("branching", {"priority": "high"})
        assert len(state.decisions_made) == 1
        assert "high priority" in state.messages[-1]["content"]
        
        # Test normal priority path
        state = await executor.execute_workflow("branching", {"priority": "normal"})
        assert "normal priority" in state.messages[-1]["content"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
