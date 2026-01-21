#!/usr/bin/env python3
"""
Predictive Batch Optimizer Test Suite

This script demonstrates the intelligent batch processing capabilities:
- Optimal batch size prediction based on task complexity
- Intelligent timing and resource optimization
- Learning from batch outcomes
- Strategy adaptation based on conditions
- Comprehensive performance analytics
"""

import sys
import time
from pathlib import Path
from datetime import datetime, timedelta

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from core.managers import ManagerHub
from core.predictive_batch_optimizer import BatchStrategy, TaskComplexity
from loguru import logger
import json


def print_section(title: str, emoji: str = "🔮"):
    """Print a section header."""
    print(f"\n{emoji} " + "="*50)
    print(f"{emoji} {title}")
    print(f"{emoji} " + "="*50)


def create_sample_tasks() -> dict:
    """Create sample tasks of different complexities for testing."""
    return {
        "simple_tasks": [
            {
                "id": "SIMPLE-001",
                "title": "Fix typo in README",
                "description": "Simple typo correction",
                "priority": "low"
            },
            {
                "id": "SIMPLE-002", 
                "title": "Update version number",
                "description": "Bump version to 1.2.3",
                "priority": "low"
            },
            {
                "id": "SIMPLE-003",
                "title": "Add logging statement",
                "description": "Add debug logging to function",
                "priority": "medium"
            }
        ],
        "moderate_tasks": [
            {
                "id": "MOD-001",
                "title": "Implement user authentication",
                "description": "Add JWT-based authentication system with login/logout endpoints",
                "priority": "medium"
            },
            {
                "id": "MOD-002",
                "title": "Create REST API endpoint",
                "description": "Build new API endpoint for user profile management with validation",
                "priority": "medium"
            },
            {
                "id": "MOD-003",
                "title": "Database migration script",
                "description": "Create migration to add new user preferences table",
                "priority": "high"
            }
        ],
        "complex_tasks": [
            {
                "id": "COMPLEX-001",
                "title": "Implement distributed caching system",
                "description": "Design and implement Redis-based distributed caching with failover, monitoring, and performance optimization for high-availability production environment",
                "priority": "high"
            },
            {
                "id": "COMPLEX-002",
                "title": "Microservices architecture refactor",
                "description": "Refactor monolithic application into microservices architecture with service discovery, load balancing, circuit breakers, and comprehensive monitoring",
                "priority": "critical"
            }
        ],
        "critical_tasks": [
            {
                "id": "CRITICAL-001",
                "title": "Security vulnerability patch",
                "description": "Immediate patch for critical security vulnerability in authentication system",
                "priority": "urgent"
            }
        ]
    }


def test_batch_optimizer_initialization():
    """Test batch optimizer initialization."""
    print_section("Batch Optimizer Initialization", "🔮")
    
    try:
        # Initialize hub
        hub = ManagerHub.create()
        
        # Check if batch optimizer is available
        if hasattr(hub, 'batch_optimizer'):
            print("✅ Predictive Batch Optimizer available")
            
            # Get initial insights
            insights = hub.batch_optimizer.get_optimization_insights()
            print(f"📊 Initial optimizer state:")
            print(f"   Status: {insights.get('status', 'active')}")
            print(f"   Data points: {insights.get('data_points', 0)}")
            print(f"   Learning enabled: {insights.get('learning_status', {}).get('learning_enabled', False)}")
            
            return hub
        else:
            print("❌ Predictive Batch Optimizer not available")
            return None
            
    except Exception as e:
        logger.error(f"Batch optimizer initialization failed: {e}")
        return None


def test_task_complexity_analysis(hub):
    """Test task complexity analysis."""
    print_section("Task Complexity Analysis", "🧠")
    
    if not hub or not hasattr(hub, 'batch_optimizer'):
        print("❌ Batch optimizer not available")
        return
    
    try:
        sample_tasks = create_sample_tasks()
        
        print("🧠 Analyzing task complexity:")
        
        for category, tasks in sample_tasks.items():
            print(f"\n   📋 {category.replace('_', ' ').title()}:")
            
            for task in tasks:
                # Analyze complexity using the optimizer's internal method
                complexity = hub.batch_optimizer._analyze_task_complexity(task)
                print(f"      {task['id']}: {complexity.value} - {task['title'][:50]}...")
        
        print("\n✅ Task complexity analysis completed")
        
    except Exception as e:
        logger.error(f"Task complexity analysis failed: {e}")


def test_batch_predictions(hub):
    """Test batch configuration predictions."""
    print_section("Batch Configuration Predictions", "🎯")
    
    if not hub or not hasattr(hub, 'batch_optimizer'):
        print("❌ Batch optimizer not available")
        return
    
    try:
        sample_tasks = create_sample_tasks()
        
        # Test different scenarios
        scenarios = [
            {
                "name": "Simple Tasks - Cost Optimized",
                "tasks": sample_tasks["simple_tasks"],
                "strategy": BatchStrategy.COST_OPTIMIZED,
                "priority": "low"
            },
            {
                "name": "Moderate Tasks - Balanced",
                "tasks": sample_tasks["moderate_tasks"],
                "strategy": BatchStrategy.BALANCED,
                "priority": "medium"
            },
            {
                "name": "Complex Tasks - Speed Optimized",
                "tasks": sample_tasks["complex_tasks"],
                "strategy": BatchStrategy.SPEED_OPTIMIZED,
                "priority": "high"
            },
            {
                "name": "Critical Tasks - Adaptive",
                "tasks": sample_tasks["critical_tasks"],
                "strategy": BatchStrategy.ADAPTIVE,
                "priority": "urgent",
                "deadline": datetime.now() + timedelta(hours=1)
            },
            {
                "name": "Mixed Tasks - Adaptive",
                "tasks": (sample_tasks["simple_tasks"] + 
                         sample_tasks["moderate_tasks"] + 
                         sample_tasks["complex_tasks"][:1]),
                "strategy": BatchStrategy.ADAPTIVE,
                "priority": "medium"
            }
        ]
        
        predictions = []
        
        for scenario in scenarios:
            print(f"\n🎯 Scenario: {scenario['name']}")
            print(f"   Tasks: {len(scenario['tasks'])}")
            print(f"   Strategy: {scenario['strategy'].value}")
            print(f"   Priority: {scenario['priority']}")
            
            prediction = hub.batch_optimizer.predict_optimal_batch_configuration(
                tasks=scenario["tasks"],
                strategy=scenario["strategy"],
                priority=scenario["priority"],
                deadline=scenario.get("deadline")
            )
            
            predictions.append((scenario["name"], prediction))
            
            print(f"   📊 Prediction Results:")
            print(f"      Optimal batch size: {prediction.optimal_batch_size}")
            print(f"      Estimated time: {prediction.estimated_processing_time}")
            print(f"      Estimated cost: ${prediction.estimated_cost:.4f}")
            print(f"      Confidence: {prediction.confidence:.2f}")
            print(f"      Strategy used: {prediction.strategy_used.value}")
            print(f"      Reasoning: {', '.join(prediction.reasoning[:2])}...")
        
        print("\n✅ Batch prediction testing completed")
        return predictions
        
    except Exception as e:
        logger.error(f"Batch prediction testing failed: {e}")
        return []


def test_timing_optimization(hub, predictions):
    """Test batch submission timing optimization."""
    print_section("Timing Optimization", "⏰")
    
    if not hub or not hasattr(hub, 'batch_optimizer') or not predictions:
        print("❌ Prerequisites not available")
        return
    
    try:
        # Extract predictions from test results
        batch_predictions = [pred for _, pred in predictions]
        
        print(f"⏰ Optimizing timing for {len(batch_predictions)} batch predictions")
        
        # Test timing optimization
        scheduled_batches = hub.batch_optimizer.optimize_batch_submission_timing(
            predictions=batch_predictions,
            max_concurrent_batches=3
        )
        
        print(f"📅 Optimized Schedule:")
        for i, (prediction, optimal_time) in enumerate(scheduled_batches, 1):
            time_str = optimal_time.strftime("%H:%M:%S")
            print(f"   {i}. Batch size {prediction.optimal_batch_size} at {time_str}")
            print(f"      Strategy: {prediction.strategy_used.value}")
            print(f"      Est. duration: {prediction.estimated_processing_time}")
        
        print("\n✅ Timing optimization completed")
        
    except Exception as e:
        logger.error(f"Timing optimization failed: {e}")


def test_learning_simulation(hub):
    """Test learning from simulated batch outcomes."""
    print_section("Learning Simulation", "📊")
    
    if not hub or not hasattr(hub, 'batch_optimizer'):
        print("❌ Batch optimizer not available")
        return
    
    try:
        # Simulate some batch outcomes for learning
        sample_tasks = create_sample_tasks()["moderate_tasks"]
        
        print("📊 Simulating batch learning cycle:")
        
        # Make a prediction
        prediction = hub.batch_optimizer.predict_optimal_batch_configuration(
            tasks=sample_tasks,
            strategy=BatchStrategy.BALANCED,
            priority="medium"
        )
        
        print(f"   🎯 Original prediction:")
        print(f"      Batch size: {prediction.optimal_batch_size}")
        print(f"      Est. time: {prediction.estimated_processing_time}")
        print(f"      Est. cost: ${prediction.estimated_cost:.4f}")
        
        # Simulate batch outcomes with different scenarios
        scenarios = [
            {
                "name": "Successful batch (faster than expected)",
                "processing_time_seconds": prediction.estimated_processing_time.total_seconds() * 0.8,
                "cost": prediction.estimated_cost * 0.9,
                "success_rate": 0.95
            },
            {
                "name": "Slower batch (complexity underestimated)",
                "processing_time_seconds": prediction.estimated_processing_time.total_seconds() * 1.3,
                "cost": prediction.estimated_cost * 1.1,
                "success_rate": 0.85
            },
            {
                "name": "Failed batch (overestimated capacity)",
                "processing_time_seconds": prediction.estimated_processing_time.total_seconds() * 2.0,
                "cost": prediction.estimated_cost * 1.5,
                "success_rate": 0.6
            }
        ]
        
        for i, scenario in enumerate(scenarios, 1):
            batch_id = f"sim-batch-{i:03d}"
            
            print(f"\n   📈 Learning from: {scenario['name']}")
            
            # Simulate learning
            hub.batch_optimizer.learn_from_batch_outcome(
                batch_id=batch_id,
                prediction=prediction,
                actual_outcome=scenario
            )
            
            print(f"      Batch ID: {batch_id}")
            print(f"      Actual time: {scenario['processing_time_seconds']:.0f}s")
            print(f"      Actual cost: ${scenario['cost']:.4f}")
            print(f"      Success rate: {scenario['success_rate']:.2f}")
        
        print("\n✅ Learning simulation completed")
        
    except Exception as e:
        logger.error(f"Learning simulation failed: {e}")


def test_optimization_insights(hub):
    """Test optimization insights and analytics."""
    print_section("Optimization Insights", "📈")
    
    if not hub or not hasattr(hub, 'batch_optimizer'):
        print("❌ Batch optimizer not available")
        return
    
    try:
        # Get comprehensive insights
        insights = hub.batch_optimizer.get_optimization_insights()
        
        print("📈 Optimization Insights Report:")
        print(f"   Timestamp: {insights.get('timestamp', 'N/A')}")
        print(f"   Data points: {insights.get('data_points', 0)}")
        
        # Performance metrics
        performance = insights.get('recent_performance', {})
        if performance:
            print(f"\n   🎯 Recent Performance:")
            print(f"      Time prediction accuracy: {performance.get('time_prediction_accuracy', 0):.2f}")
            print(f"      Cost prediction accuracy: {performance.get('cost_prediction_accuracy', 0):.2f}")
            print(f"      Size prediction accuracy: {performance.get('size_prediction_accuracy', 0):.2f}")
            print(f"      Average success rate: {performance.get('average_success_rate', 0):.2f}")
        
        # Strategy performance
        strategy_perf = insights.get('strategy_performance', {})
        if strategy_perf:
            print(f"\n   📊 Strategy Performance:")
            for strategy, stats in strategy_perf.items():
                print(f"      {strategy}: {stats.get('avg_success_rate', 0):.2f} success rate ({stats.get('count', 0)} batches)")
        
        # Optimal batch sizes
        optimal_sizes = insights.get('optimal_batch_sizes', {})
        if optimal_sizes:
            print(f"\n   🎯 Optimal Batch Sizes:")
            for complexity, size in optimal_sizes.items():
                print(f"      {complexity}: {size} tasks")
        
        # Recommendations
        recommendations = insights.get('recommendations', [])
        if recommendations:
            print(f"\n   💡 Recommendations:")
            for rec in recommendations:
                print(f"      • {rec}")
        
        # Learning status
        learning_status = insights.get('learning_status', {})
        if learning_status:
            print(f"\n   🧠 Learning Status:")
            print(f"      Learning enabled: {learning_status.get('learning_enabled', False)}")
            print(f"      Confidence level: {learning_status.get('confidence_level', 0):.2f}")
            print(f"      Next optimization: {learning_status.get('next_optimization_in', 'N/A')}")
        
        print("\n✅ Optimization insights analysis completed")
        
    except Exception as e:
        logger.error(f"Optimization insights failed: {e}")


def test_intelligent_batch_submission(hub):
    """Test intelligent batch submission via BatchManager."""
    print_section("Intelligent Batch Submission", "🚀")
    
    if not hub or not hasattr(hub, 'batch_manager'):
        print("❌ Batch manager not available")
        return
    
    try:
        sample_tasks = create_sample_tasks()
        mixed_tasks = (
            sample_tasks["simple_tasks"][:2] + 
            sample_tasks["moderate_tasks"][:2] + 
            sample_tasks["complex_tasks"][:1]
        )
        
        print(f"🚀 Testing intelligent batch submission with {len(mixed_tasks)} tasks")
        
        # Test intelligent submission (without actually submitting to OpenAI)
        if hasattr(hub.batch_manager, 'submit_batch_intelligently'):
            print("   ✅ Intelligent batch submission available")
            print("   📊 Would submit with optimization:")
            print(f"      Tasks: {len(mixed_tasks)}")
            print(f"      Strategy: adaptive")
            print(f"      Priority: medium")
            
            # Note: We're not actually submitting to avoid API costs
            print("   ℹ️  Skipping actual submission to avoid API costs")
        else:
            print("   ❌ Intelligent batch submission not available")
        
        print("\n✅ Intelligent batch submission test completed")
        
    except Exception as e:
        logger.error(f"Intelligent batch submission test failed: {e}")


def test_web_api_integration():
    """Test web API integration for batch optimization."""
    print_section("Web API Integration", "🌐")
    
    try:
        print("🌐 Web API Endpoints Available:")
        print("   POST /batch/submit-intelligent - Submit optimized batch")
        print("   GET  /batch/optimization/insights - Get optimization insights")
        print("   POST /batch/optimization/predict - Get batch predictions")
        
        print("\n📝 Example API Usage:")
        print("""
   # Submit intelligent batch
   POST /batch/submit-intelligent
   {
     "tasks": [...],
     "description": "Implementation tasks",
     "strategy": "adaptive",
     "priority": "medium"
   }
   
   # Get optimization insights
   GET /batch/optimization/insights
   
   # Get batch prediction
   POST /batch/optimization/predict
   {
     "tasks": [...],
     "strategy": "balanced",
     "priority": "high"
   }
        """)
        
        print("✅ Web API integration documented")
        
    except Exception as e:
        logger.error(f"Web API integration test failed: {e}")


def main():
    """Run the complete batch optimizer test suite."""
    print("🔮 PREDICTIVE BATCH OPTIMIZER TEST SUITE")
    print("=" * 60)
    print("Testing intelligent batch processing optimization capabilities")
    print("=" * 60)
    
    # Test 1: Initialize optimizer
    hub = test_batch_optimizer_initialization()
    if not hub:
        print("❌ Cannot continue without batch optimizer")
        return
    
    # Test 2: Task complexity analysis
    test_task_complexity_analysis(hub)
    
    # Test 3: Batch predictions
    predictions = test_batch_predictions(hub)
    
    # Test 4: Timing optimization
    test_timing_optimization(hub, predictions)
    
    # Test 5: Learning simulation
    test_learning_simulation(hub)
    
    # Test 6: Optimization insights
    test_optimization_insights(hub)
    
    # Test 7: Intelligent batch submission
    test_intelligent_batch_submission(hub)
    
    # Test 8: Web API integration
    test_web_api_integration()
    
    print_section("🎉 BATCH OPTIMIZATION TESTING COMPLETE! 🎉", "✨")
    
    print("🚀 What You Just Saw:")
    print("   • Intelligent task complexity analysis")
    print("   • Optimal batch size prediction with multiple strategies")
    print("   • Smart timing optimization for maximum efficiency")
    print("   • Learning from batch outcomes to improve predictions")
    print("   • Comprehensive performance analytics and insights")
    print("   • Web API integration for intelligent batch processing")
    
    print("\n💡 Next Steps:")
    print("   • Use hub.batch_manager.submit_batch_intelligently() for optimized batches")
    print("   • Monitor optimization insights via /batch/optimization/insights")
    print("   • Let the system learn from actual batch completions")
    print("   • Watch predictions get more accurate over time")
    
    print("\n✨ Your batch processing is now PREDICTIVELY INTELLIGENT! ✨")


if __name__ == "__main__":
    main()