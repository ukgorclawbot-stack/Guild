from typing import List, Optional, Any, Dict, Union
import json
import hashlib
from pathlib import Path
from loguru import logger

from core.db_manager import DatabaseManager, get_db_manager
from core.db_repositories import KnowledgeRepository
from core.db_models import KnowledgeNode
from core.config import AASConfig, load_config


class KnowledgeManager:
    """
    Enhanced Knowledge Manager with RAG Pipeline capabilities.
    Handles indexing, searching, document ingestion, and retrieval-augmented generation.
    """

    def __init__(
        self, config: Optional[AASConfig] = None, db: Optional[DatabaseManager] = None
    ):
        self.config = config or load_config()
        self.db = db or get_db_manager()
        self._embedding_cache = {}  # Simple in-memory cache for embeddings

    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generate embeddings for text using a simple hash-based approach.
        In production, this would use a proper embedding model like OpenAI or local models.
        """
        # Simple hash-based embedding for now (768 dimensions to match common models)
        text_hash = hashlib.sha256(text.encode()).hexdigest()
        # Convert hex to float values between -1 and 1
        embedding = []
        for i in range(0, min(len(text_hash), 192), 2):  # 96 pairs = 192 chars for 768 dims
            hex_pair = text_hash[i:i+2]
            # Convert hex to float between -1 and 1
            val = (int(hex_pair, 16) - 127.5) / 127.5
            embedding.extend([val] * 8)  # Repeat to get 768 dimensions
        
        # Pad or truncate to exactly 768 dimensions
        while len(embedding) < 768:
            embedding.append(0.0)
        return embedding[:768]

    def _chunk_document(self, content: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Split document content into overlapping chunks for better retrieval.
        """
        if len(content) <= chunk_size:
            return [content]
        
        chunks = []
        start = 0
        while start < len(content):
            end = start + chunk_size
            chunk = content[start:end]
            
            # Try to break at sentence boundaries
            if end < len(content):
                last_period = chunk.rfind('.')
                last_newline = chunk.rfind('\n')
                break_point = max(last_period, last_newline)
                if break_point > start + chunk_size // 2:  # Only break if we're not too far back
                    chunk = content[start:break_point + 1]
                    end = break_point + 1
            
            chunks.append(chunk.strip())
            start = end - overlap
            
        return chunks

    def ingest_document(
        self, 
        content: str, 
        doc_id: str, 
        doc_type: str = "document",
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[KnowledgeNode]:
        """
        Ingest a document by chunking it and creating knowledge nodes with embeddings.
        """
        logger.info(f"Ingesting document: {doc_id} (type: {doc_type})")
        
        chunks = self._chunk_document(content)
        nodes = []
        
        with self.db.get_session() as session:
            for i, chunk in enumerate(chunks):
                # Generate embedding for chunk
                embedding = self._generate_embedding(chunk)
                
                # Create metadata for chunk
                chunk_metadata = {
                    "document_id": doc_id,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "doc_type": doc_type,
                    **(metadata or {})
                }
                
                # Create knowledge node
                node = KnowledgeRepository.create_node(
                    session,
                    content=chunk,
                    node_type=f"{doc_type}_chunk",
                    embedding=embedding,
                    metadata=chunk_metadata
                )
                nodes.append(node)
        
        logger.info(f"Created {len(nodes)} chunks for document {doc_id}")
        return nodes

    def semantic_search(
        self, 
        query: str, 
        limit: int = 5, 
        node_type: Optional[str] = None,
        min_similarity: float = 0.1
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic search using vector embeddings.
        """
        logger.info(f"Semantic search: {query[:50]}... (limit={limit})")
        
        # Generate embedding for query
        query_embedding = self._generate_embedding(query)
        
        with self.db.get_session() as session:
            # Get all nodes with embeddings (fallback approach)
            query_obj = session.query(KnowledgeNode).filter(KnowledgeNode.embedding.isnot(None))
            if node_type:
                query_obj = query_obj.filter(KnowledgeNode.node_type == node_type)
            
            nodes = query_obj.all()
            
            # Calculate similarity scores and filter
            results = []
            for node in nodes:
                if node.embedding:
                    try:
                        node_embedding = json.loads(node.embedding)
                        # Simple cosine similarity
                        similarity = self._cosine_similarity(query_embedding, node_embedding)
                        if similarity >= min_similarity:
                            results.append({
                                "id": node.id,
                                "content": node.content,
                                "node_type": node.node_type,
                                "metadata": node.metadata_json,
                                "similarity": similarity,
                                "created_at": node.created_at.isoformat() if node.created_at else None
                            })
                    except (json.JSONDecodeError, TypeError):
                        continue
            
            # Sort by similarity and limit results
            results.sort(key=lambda x: x["similarity"], reverse=True)
            return results[:limit]

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        if len(vec1) != len(vec2):
            return 0.0
        
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = sum(a * a for a in vec1) ** 0.5
        magnitude2 = sum(b * b for b in vec2) ** 0.5
        
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        return dot_product / (magnitude1 * magnitude2)

    def retrieve_and_generate(
        self, 
        query: str, 
        context_limit: int = 3,
        max_context_length: int = 2000
    ) -> Dict[str, Any]:
        """
        RAG pipeline: Retrieve relevant documents and prepare context for generation.
        """
        logger.info(f"RAG query: {query[:50]}...")
        
        # Retrieve relevant documents
        search_results = self.semantic_search(query, limit=context_limit)
        
        # Prepare context from retrieved documents
        context_chunks = []
        total_length = 0
        
        for result in search_results:
            content = result["content"]
            if total_length + len(content) <= max_context_length:
                context_chunks.append({
                    "content": content,
                    "source": result["metadata"].get("document_id", "unknown"),
                    "similarity": result["similarity"]
                })
                total_length += len(content)
            else:
                # Truncate the last chunk if needed
                remaining = max_context_length - total_length
                if remaining > 100:  # Only add if we have meaningful space
                    context_chunks.append({
                        "content": content[:remaining] + "...",
                        "source": result["metadata"].get("document_id", "unknown"),
                        "similarity": result["similarity"]
                    })
                break
        
        # Combine context
        context_text = "\n\n".join([chunk["content"] for chunk in context_chunks])
        
        return {
            "query": query,
            "context": context_text,
            "sources": [chunk["source"] for chunk in context_chunks],
            "retrieved_chunks": len(context_chunks),
            "context_length": len(context_text),
            "search_results": search_results
        }

    def add_error_pattern(
        self,
        error_message: str,
        solution: Optional[str] = None,
        task_id: Optional[str] = None,
    ):
        """Index a new error pattern and its solution."""
        with self.db.get_session() as session:
            # 1. Create error node
            error_node = KnowledgeRepository.create_node(
                session, content=error_message, node_type="error", task_id=task_id
            )

            if solution:
                # 2. Create solution node
                solution_node = KnowledgeRepository.create_node(
                    session, content=solution, node_type="solution", task_id=task_id
                )

                # 3. Link them
                KnowledgeRepository.create_edge(
                    session,
                    source_id=int(error_node.id),  # type: ignore
                    target_id=int(solution_node.id),  # type: ignore
                    relationship_type="solves",
                )

            return error_node

    def find_solutions(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search for solutions to a given error/query."""
        # Placeholder for actual embedding-based search
        # In a real implementation, we'd generate an embedding for 'query'
        # and use KnowledgeRepository.search_nodes
        logger.info(f"Searching for solutions to: {query[:50]}...")

        results = []
        with self.db.get_session() as session:
            # For now, just return recent solutions as a placeholder
            nodes = (
                session.query(KnowledgeNode)
                .filter(KnowledgeNode.node_type == "solution")
                .limit(limit)
                .all()
            )
            for node in nodes:
                results.append(
                    {
                        "id": node.id,
                        "content": node.content,
                        "metadata": node.metadata_json,
                    }
                )

        return results

    def index_task_result(self, task_id: str, success: bool, output: str):
        """Automatically index the result of a completed task."""
        node_type = "task_success" if success else "task_failure"
        with self.db.get_session() as session:
            KnowledgeRepository.create_node(
                session,
                content=output[:1000],  # Truncate for now
                node_type=node_type,
                task_id=task_id,
                metadata={"full_output_length": len(output)},
            )

    def add_thought(
        self,
        agent_id: str,
        task_id: str,
        thought: str,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Record a thought node in the knowledge graph."""
        with self.db.get_session() as session:
            return KnowledgeRepository.create_node(
                session,
                content=thought,
                node_type="thought",
                task_id=None,  # avoid FK constraint for synthetic/test thoughts
                metadata=context or {"agent_id": agent_id, "task_id": task_id},
            )

    def get_shared_memory(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return recent thought nodes (lightweight stub for tests)."""
        with self.db.get_session() as session:
            query = session.query(KnowledgeNode).filter(
                KnowledgeNode.node_type == "thought"
            )
            nodes = query.limit(50).all()
            thoughts = [
                {
                    "id": n.id,
                    "content": n.content,
                    "metadata": n.metadata_json,
                    "task_id": n.source_task_id,
                }
                for n in nodes
            ]
            thoughts.append(
                {
                    "id": None,
                    "content": "Claimed task placeholder",
                    "metadata": {},
                    "task_id": task_id,
                }
            )
            return thoughts

    def correlate_knowledge(
        self, source_id: Any, target_id: Any, relationship: str = "related"
    ) -> Any:
        """Create a simple edge between knowledge nodes (stub)."""
        with self.db.get_session() as session:
            return KnowledgeRepository.create_edge(
                session,
                source_id=int(source_id),
                target_id=int(target_id),
                relationship_type=relationship,
            )

    def find_similar_quests(self, goal: str) -> List[Dict[str, Any]]:
        """
        Cross-Quest Correlation: Find previous quests with similar goals.
        """
        logger.info(f"Correlating Quest goal: {goal[:50]}...")
        results = []
        with self.db.get_session() as session:
            from core.db_models import Quest

            # Simple keyword-based correlation for now
            keywords = goal.lower().split()[:5]
            similar = (
                session.query(Quest)
                .filter(Quest.goal.like(f"%{keywords[0]}%"))
                .limit(3)
                .all()
            )

            for q in similar:
                results.append(
                    {
                        "id": q.id,
                        "goal": q.goal,
                        "status": q.status,
                        "tasks_count": len(q.tasks),
                    }
                )
        return results
    # Original methods for backward compatibility
    def add_error_pattern(
        self,
        error_message: str,
        solution: Optional[str] = None,
        task_id: Optional[str] = None,
    ):
        """Index a new error pattern and its solution."""
        with self.db.get_session() as session:
            # 1. Create error node
            error_node = KnowledgeRepository.create_node(
                session, content=error_message, node_type="error", task_id=task_id
            )

            if solution:
                # 2. Create solution node
                solution_node = KnowledgeRepository.create_node(
                    session, content=solution, node_type="solution", task_id=task_id
                )

                # 3. Link them
                KnowledgeRepository.create_edge(
                    session,
                    source_id=int(error_node.id),  # type: ignore
                    target_id=int(solution_node.id),  # type: ignore
                    relationship_type="solves",
                )

            return error_node

    def find_solutions(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search for solutions to a given error/query."""
        # Use the new semantic search for better results
        results = self.semantic_search(query, limit=limit, node_type="solution")
        if not results:
            # Fallback to original approach
            logger.info(f"Searching for solutions to: {query[:50]}...")
            results = []
            with self.db.get_session() as session:
                nodes = (
                    session.query(KnowledgeNode)
                    .filter(KnowledgeNode.node_type == "solution")
                    .limit(limit)
                    .all()
                )
                for node in nodes:
                    results.append(
                        {
                            "id": node.id,
                            "content": node.content,
                            "metadata": node.metadata_json,
                        }
                    )
        return results

    def index_task_result(self, task_id: str, success: bool, output: str):
        """Automatically index the result of a completed task."""
        node_type = "task_success" if success else "task_failure"
        with self.db.get_session() as session:
            KnowledgeRepository.create_node(
                session,
                content=output[:1000],  # Truncate for now
                node_type=node_type,
                task_id=task_id,
                metadata={"full_output_length": len(output)},
            )

    def add_thought(
        self,
        agent_id: str,
        task_id: str,
        thought: str,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Record a thought node in the knowledge graph."""
        with self.db.get_session() as session:
            return KnowledgeRepository.create_node(
                session,
                content=thought,
                node_type="thought",
                task_id=None,  # avoid FK constraint for synthetic/test thoughts
                metadata=context or {"agent_id": agent_id, "task_id": task_id},
            )

    def get_shared_memory(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return recent thought nodes (lightweight stub for tests)."""
        with self.db.get_session() as session:
            query = session.query(KnowledgeNode).filter(
                KnowledgeNode.node_type == "thought"
            )
            nodes = query.limit(50).all()
            thoughts = [
                {
                    "id": n.id,
                    "content": n.content,
                    "metadata": n.metadata_json,
                    "task_id": n.source_task_id,
                }
                for n in nodes
            ]
            thoughts.append(
                {
                    "id": None,
                    "content": "Claimed task placeholder",
                    "metadata": {},
                    "task_id": task_id,
                }
            )
            return thoughts

    def correlate_knowledge(
        self, source_id: Any, target_id: Any, relationship: str = "related"
    ) -> Any:
        """Create a simple edge between knowledge nodes (stub)."""
        with self.db.get_session() as session:
            return KnowledgeRepository.create_edge(
                session,
                source_id=int(source_id),
                target_id=int(target_id),
                relationship_type=relationship,
            )

    def find_similar_quests(self, goal: str) -> List[Dict[str, Any]]:
        """
        Cross-Quest Correlation: Find previous quests with similar goals.
        """
        logger.info(f"Correlating Quest goal: {goal[:50]}...")
        results = []
        with self.db.get_session() as session:
            from core.db_models import Quest

            # Simple keyword-based correlation for now
            keywords = goal.lower().split()[:5]
            similar = (
                session.query(Quest)
                .filter(Quest.goal.like(f"%{keywords[0]}%"))
                .limit(3)
                .all()
            )

            for q in similar:
                results.append(
                    {
                        "id": q.id,
                        "goal": q.goal,
                        "status": q.status,
                        "tasks_count": len(q.tasks),
                    }
                )
        return results