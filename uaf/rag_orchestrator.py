"""
RAG-Enhanced UAF Orchestrator

Extends the base orchestrator with RAG capabilities for context-aware routing
and code-aware completions. Enables AAS to learn from all documentation and code.
"""

from typing import Optional, List, Dict, Any
from pathlib import Path
from loguru import logger

from uaf.orchestrator import UAFOrchestrator
from uaf.rag_pipeline import (
    RAGPipeline,
    EmbeddingsProvider,
    VectorStore,
    DocumentChunker,
    ChunkStrategy,
    RAGContext
)


class RAGEnhancedOrchestrator(UAFOrchestrator):
    """
    Enhanced orchestrator with RAG capabilities
    
    Provides:
    - Code-aware routing based on semantic similarity
    - Context augmentation for agent execution
    - Knowledge base queries for documentation
    - Automatic learning from codebase changes
    """
    
    def __init__(
        self,
        *args,
        rag_enabled: bool = True,
        embeddings_api_key: Optional[str] = None,
        vector_db_path: Optional[str] = None,
        **kwargs
    ):
        super().__init__(*args, **kwargs)
        
        self.rag_enabled = rag_enabled
        self.rag_pipeline: Optional[RAGPipeline] = None
        
        if rag_enabled:
            self._initialize_rag(embeddings_api_key, vector_db_path)
    
    def _initialize_rag(
        self,
        api_key: Optional[str],
        db_path: Optional[str]
    ):
        """Initialize RAG pipeline components"""
        try:
            # Embeddings provider
            embeddings = EmbeddingsProvider(
                openai_api_key=api_key,
                use_local_fallback=True
            )
            
            # Vector store
            vector_store = VectorStore(
                collection_name="aas_knowledge",
                persist_directory=db_path or "./artifacts/rag_vectors",
                use_chromadb=True
            )
            
            # Chunker with code-aware strategy
            chunker = DocumentChunker(
                chunk_size=500,
                chunk_overlap=50,
                strategy=ChunkStrategy.CODE_STRUCTURE
            )
            
            # Create pipeline
            self.rag_pipeline = RAGPipeline(embeddings, vector_store, chunker)
            
            logger.info("✅ RAG pipeline initialized in orchestrator")
            
        except Exception as e:
            logger.error(f"Failed to initialize RAG pipeline: {e}")
            self.rag_enabled = False
    
    async def ingest_codebase(
        self,
        root_path: Path,
        file_patterns: Optional[List[str]] = None
    ) -> Dict[str, int]:
        """
        Ingest entire codebase into RAG system
        
        Args:
            root_path: Root directory of codebase
            file_patterns: File patterns to include (default: common code/doc files)
        
        Returns:
            Dictionary mapping file paths to number of chunks created
        """
        if not self.rag_enabled or not self.rag_pipeline:
            logger.warning("RAG not enabled, skipping codebase ingestion")
            return {}
        
        file_patterns = file_patterns or [
            '*.py', '*.md', '*.txt', '*.json', '*.yaml', '*.yml',
            '*.rst', '*.toml', '*.ini', '*.cfg'
        ]
        
        logger.info(f"Ingesting codebase from {root_path}")
        results = await self.rag_pipeline.ingest_directory(
            root_path,
            file_patterns=file_patterns,
            recursive=True
        )
        
        successful = len([r for r in results.values() if r > 0])
        total_chunks = sum(r for r in results.values() if r > 0)
        
        logger.info(f"✅ Ingested {successful} files, {total_chunks} chunks total")
        return results
    
    async def get_relevant_context(
        self,
        query: str,
        max_tokens: int = 2000,
        top_k: int = 5
    ) -> Optional[RAGContext]:
        """
        Retrieve relevant context for a query
        
        Args:
            query: User query or task description
            max_tokens: Maximum tokens to include in context
            top_k: Number of chunks to retrieve
        
        Returns:
            RAGContext with retrieved chunks and assembled text
        """
        if not self.rag_enabled or not self.rag_pipeline:
            return None
        
        try:
            context = await self.rag_pipeline.generate_context(
                query,
                max_tokens=max_tokens,
                top_k=top_k
            )
            return context
        except Exception as e:
            logger.error(f"Failed to retrieve context: {e}")
            return None
    
    async def execute_with_rag(
        self,
        agent_type: str,
        task: str,
        params: Optional[Dict[str, Any]] = None,
        use_rag: bool = True
    ) -> Dict[str, Any]:
        """
        Execute agent with RAG-augmented context
        
        Args:
            agent_type: Type of agent to execute
            task: Task description
            params: Additional parameters for agent
            use_rag: Whether to augment with RAG context
        
        Returns:
            Execution result with augmented context
        """
        params = params or {}
        
        # Augment with RAG context if enabled
        if use_rag and self.rag_enabled and self.rag_pipeline:
            context = await self.get_relevant_context(task)
            if context:
                params['rag_context'] = context.context_text
                params['rag_sources'] = [
                    chunk.metadata.get('source_path', 'unknown')
                    for chunk in context.retrieved_chunks
                ]
                logger.info(f"Augmented task with {len(context.retrieved_chunks)} relevant chunks")
        
        # Execute using base orchestrator
        result = await self.execute(agent_type, task, params)
        
        return result
    
    async def semantic_agent_routing(
        self,
        task: str,
        candidate_agents: List[str],
        top_k: int = 3
    ) -> List[str]:
        """
        Route task to most relevant agents using semantic similarity
        
        Args:
            task: Task description
            candidate_agents: List of available agent types
            top_k: Number of agents to recommend
        
        Returns:
            List of recommended agent types, ranked by relevance
        """
        if not self.rag_enabled or not self.rag_pipeline:
            return candidate_agents[:top_k]
        
        try:
            # Search for relevant code/docs related to the task
            results = await self.rag_pipeline.retrieve(task, top_k=10)
            
            # Score agents based on how much relevant content mentions them
            agent_scores = {agent: 0.0 for agent in candidate_agents}
            
            for result in results:
                content = result.chunk.content.lower()
                for agent in candidate_agents:
                    if agent.lower() in content:
                        agent_scores[agent] += result.score
            
            # Sort by score and return top_k
            ranked = sorted(
                agent_scores.items(),
                key=lambda x: x[1],
                reverse=True
            )
            
            return [agent for agent, score in ranked[:top_k] if score > 0] or candidate_agents[:top_k]
            
        except Exception as e:
            logger.error(f"Semantic routing failed: {e}")
            return candidate_agents[:top_k]
    
    def get_rag_statistics(self) -> Optional[Dict[str, Any]]:
        """Get RAG pipeline statistics"""
        if not self.rag_enabled or not self.rag_pipeline:
            return None
        
        return self.rag_pipeline.get_statistics()
    
    async def shutdown(self):
        """Graceful shutdown with RAG cleanup"""
        if self.rag_pipeline:
            logger.info("Shutting down RAG pipeline...")
        
        await super().shutdown()


# Example usage
async def example_rag_orchestrator():
    """Example of using RAG-enhanced orchestrator"""
    from pathlib import Path
    
    # Initialize RAG-enhanced orchestrator
    orchestrator = RAGEnhancedOrchestrator(
        rag_enabled=True,
        vector_db_path="./artifacts/rag_vectors"
    )
    
    # Ingest AAS codebase
    aas_root = Path("./")
    await orchestrator.ingest_codebase(aas_root)
    
    # Execute task with RAG context
    result = await orchestrator.execute_with_rag(
        agent_type="code_generator",
        task="Create a new monitoring plugin for database connections",
        use_rag=True
    )
    
    # Get relevant context for a query
    context = await orchestrator.get_relevant_context(
        "How to implement custom agents in the meta-learning system?"
    )
    
    if context:
        print(f"Retrieved {len(context.retrieved_chunks)} relevant chunks")
        print(f"Context: {context.context_text[:500]}...")
    
    # Semantic routing
    candidates = ["code_agent", "documentation_agent", "test_agent", "refactoring_agent"]
    recommended = await orchestrator.semantic_agent_routing(
        "Write unit tests for the RAG pipeline",
        candidates
    )
    print(f"Recommended agents: {recommended}")
    
    # Statistics
    stats = orchestrator.get_rag_statistics()
    print(f"RAG stats: {stats}")
    
    await orchestrator.shutdown()


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_rag_orchestrator())
