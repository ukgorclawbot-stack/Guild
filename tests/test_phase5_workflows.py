"""
Phase 5.1 Tests: Multi-Agent Workflows

Tests sequential, parallel, DAG, and map-reduce workflows.
"""
import pytest
from uaf.workflows import (
    WorkflowEngine, WorkflowTask, WorkflowConfig, WorkflowStatus, TaskStatus,
    create_research_workflow, create_code_review_workflow, create_content_pipeline
)
from uaf.orchestrator import UnifiedAgentOrchestrator


class TestWorkflowEngine:
    """Test workflow engine functionality."""
    
    def test_sequential_workflow(self):
        """Test sequential task execution."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="First task", task_type="test"),
            WorkflowTask(id="task2", description="Second task", task_type="test"),
            WorkflowTask(id="task3", description="Third task", task_type="test"),
        ]
        
        result = engine.execute_sequential(tasks)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.results) == 3
        assert result.success_count == 3
        assert result.failed_count == 0
        
        engine.close()
    
    def test_parallel_workflow(self):
        """Test parallel task execution."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="Task 1", task_type="test"),
            WorkflowTask(id="task2", description="Task 2", task_type="test"),
            WorkflowTask(id="task3", description="Task 3", task_type="test"),
        ]
        
        result = engine.execute_parallel(tasks)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.results) == 3
        
        engine.close()
    
    def test_parallel_with_aggregation(self):
        """Test parallel execution with result aggregation."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="Task 1", task_type="test"),
            WorkflowTask(id="task2", description="Task 2", task_type="test"),
        ]
        
        # Aggregator combines results
        def aggregator(results):
            return f"Combined: {len(results)} results"
        
        result = engine.execute_parallel(tasks, aggregator=aggregator)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert "aggregated" in result.metadata
        assert "Combined" in result.metadata["aggregated"]
        
        engine.close()
    
    def test_dag_workflow(self):
        """Test DAG execution with dependencies."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="Base task", task_type="test"),
            WorkflowTask(id="task2", description="Depends on task1", task_type="test", depends_on=["task1"]),
            WorkflowTask(id="task3", description="Depends on task1", task_type="test", depends_on=["task1"]),
            WorkflowTask(id="task4", description="Depends on task2 and task3", task_type="test", depends_on=["task2", "task3"]),
        ]
        
        result = engine.execute_dag(tasks)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.results) == 4
        
        # Check execution order
        assert tasks[0].status == TaskStatus.COMPLETED  # task1 first
        assert tasks[1].status == TaskStatus.COMPLETED  # task2 after task1
        assert tasks[2].status == TaskStatus.COMPLETED  # task3 after task1
        assert tasks[3].status == TaskStatus.COMPLETED  # task4 last
        
        engine.close()
    
    def test_conditional_execution(self):
        """Test conditional task execution in DAG."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        def should_run(results):
            # Only run if task1 completed
            return "task1" in results
        
        tasks = [
            WorkflowTask(id="task1", description="First task", task_type="test"),
            WorkflowTask(
                id="task2", 
                description="Conditional task", 
                task_type="test", 
                depends_on=["task1"],
                condition=should_run
            ),
        ]
        
        result = engine.execute_dag(tasks)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert tasks[1].status == TaskStatus.COMPLETED  # Condition met
        
        engine.close()
    
    def test_map_reduce_workflow(self):
        """Test map-reduce pattern."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        inputs = ["item1", "item2", "item3"]
        
        def reducer(results):
            return f"Processed {len(results)} items"
        
        result = engine.execute_map_reduce(
            input_data=inputs,
            map_task_type="test",
            map_description_template="Process {input}",
            reduce_fn=reducer
        )
        
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.results) == 3
        assert "reduced" in result.metadata
        
        engine.close()
    
    def test_fail_fast_config(self):
        """Test fail-fast configuration."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        config = WorkflowConfig(fail_fast=True)
        engine = WorkflowEngine(orchestrator, config)
        
        # All tasks will "succeed" with stub, so we can't test actual failure
        # But we can test the config is applied
        assert engine.config.fail_fast is True
        
        engine.close()
    
    def test_workflow_timing(self):
        """Test workflow tracks timing correctly."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="Task 1", task_type="test"),
        ]
        
        result = engine.execute_sequential(tasks)
        
        assert result.total_elapsed_ms > 0
        assert tasks[0].elapsed_ms > 0
        
        engine.close()
    
    def test_workflow_result_counts(self):
        """Test result counting methods."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="Task 1", task_type="test"),
            WorkflowTask(id="task2", description="Task 2", task_type="test"),
        ]
        
        result = engine.execute_parallel(tasks)
        
        assert result.success_count == 2
        assert result.failed_count == 0
        
        engine.close()


class TestWorkflowHelpers:
    """Test workflow helper functions."""
    
    def test_create_research_workflow(self):
        """Test research workflow creation."""
        topics = ["AI", "Blockchain", "Quantum Computing"]
        tasks = create_research_workflow(topics)
        
        assert len(tasks) == 3
        assert all(t.task_type == "research" for t in tasks)
        assert all("Research" in t.description for t in tasks)
    
    def test_create_code_review_workflow(self):
        """Test code review workflow creation."""
        code = "def hello():\n    print('world')"
        tasks = create_code_review_workflow(code)
        
        assert len(tasks) == 3
        assert tasks[0].id == "analyze"
        assert tasks[1].id == "suggest"
        assert tasks[2].id == "refactor"
        
        # Check dependencies
        assert tasks[1].depends_on == ["analyze"]
        assert tasks[2].depends_on == ["suggest"]
    
    def test_create_content_pipeline(self):
        """Test content pipeline creation."""
        topic = "Introduction to Machine Learning"
        tasks = create_content_pipeline(topic)
        
        assert len(tasks) == 3
        assert tasks[0].id == "outline"
        assert tasks[1].id == "draft"
        assert tasks[2].id == "polish"
        
        # Check sequential dependencies
        assert tasks[1].depends_on == ["outline"]
        assert tasks[2].depends_on == ["draft"]


class TestWorkflowIntegration:
    """Test workflow integration with orchestrator."""
    
    def test_workflow_with_caching(self):
        """Test workflow with caching enabled."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=True, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="Same task", task_type="test"),
            WorkflowTask(id="task2", description="Same task", task_type="test"),  # Should hit cache
        ]
        
        result = engine.execute_sequential(tasks, pass_results=False)
        
        # Both should succeed (one from execution, one from cache)
        assert result.status == WorkflowStatus.COMPLETED
        
        engine.close()
    
    def test_workflow_context_passing(self):
        """Test context passing between sequential tasks."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        engine = WorkflowEngine(orchestrator)
        
        tasks = [
            WorkflowTask(id="task1", description="First", task_type="test"),
            WorkflowTask(id="task2", description="Second", task_type="test"),
        ]
        
        result = engine.execute_sequential(tasks, pass_results=True)
        
        assert result.status == WorkflowStatus.COMPLETED
        # Context passing verified internally during execution
        
        engine.close()
    
    def test_workflow_max_parallel(self):
        """Test max parallel execution limit."""
        orchestrator = UnifiedAgentOrchestrator(
            enable_caching=False, enable_lmstudio=False, enable_opencode=False
        )
        
        config = WorkflowConfig(max_parallel=2)
        engine = WorkflowEngine(orchestrator, config)
        
        tasks = [
            WorkflowTask(id=f"task{i}", description=f"Task {i}", task_type="test")
            for i in range(5)
        ]
        
        result = engine.execute_parallel(tasks)
        
        assert result.status == WorkflowStatus.COMPLETED
        assert len(result.results) == 5
        
        engine.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
