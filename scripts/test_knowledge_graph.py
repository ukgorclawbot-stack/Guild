import asyncio
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.presets import knowledge_bundle
from loguru import logger


async def test_knowledge_graph():
    logger.info("Starting Knowledge Graph Test...")

    context = knowledge_bundle.create_context()

    # 1. Add an error pattern and solution
    error_msg = "ConnectionTimeout: Failed to connect to gRPC server at localhost:50051"
    solution_msg = "Ensure the IPC Bridge is running by executing 'python core/main.py'"

    logger.info("Adding error pattern...")
    error_node = knowledge_bundle.add_error_pattern(
        context,
        error_msg,
        solution=solution_msg,
        task_id="AAS-207",
    )
    logger.info(f"Created error node: {error_node.id}")

    # 2. Search for solutions
    logger.info("Searching for solutions...")
    solutions = knowledge_bundle.find_solutions(context, "connection timeout")

    for sol in solutions:
        logger.info(f"Found Solution: {sol['content']}")

    # 3. Index a task result
    logger.info("Indexing task result...")
    knowledge_bundle.index_task_result(
        context,
        "AAS-201",
        True,
        "Centralized Config Service implemented and verified.",
    )

    logger.success("Knowledge Graph Test Completed Successfully!")


if __name__ == "__main__":
    asyncio.run(test_knowledge_graph())
