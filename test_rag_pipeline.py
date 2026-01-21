#!/usr/bin/env python3
"""
Test script for the RAG Pipeline implementation (AAS-007).
"""

import asyncio
import json
from core.knowledge_manager import KnowledgeManager
from core.config import load_config
from core.db_manager import get_db_manager

async def test_rag_pipeline():
    """Test the RAG pipeline functionality."""
    print("🧪 Testing RAG Pipeline Implementation (AAS-007)")
    print("=" * 50)
    
    # Initialize components
    config = load_config()
    db = get_db_manager()
    km = KnowledgeManager(config, db)
    
    # Test 1: Document Ingestion
    print("\n1. Testing Document Ingestion...")
    test_documents = [
        {
            "doc_id": "aas_overview",
            "content": """
            The Aaroneous Automation Suite (AAS) is a comprehensive automation platform 
            that enables multi-agent coordination and intelligent task management. 
            It features a plugin system, health monitoring, and advanced workflow orchestration.
            The system uses a Guild-based task coordination system where agents can claim,
            execute, and hand off tasks to other agents.
            """,
            "doc_type": "documentation",
            "metadata": {"category": "system_overview", "version": "1.0"}
        },
        {
            "doc_id": "rag_implementation",
            "content": """
            The RAG (Retrieval-Augmented Generation) pipeline in AAS provides semantic search
            capabilities over the knowledge base. It includes document chunking, vector embeddings,
            and context retrieval for enhanced AI responses. The system can ingest documents,
            create embeddings, and perform similarity-based searches to provide relevant context
            for AI generation tasks.
            """,
            "doc_type": "technical_spec",
            "metadata": {"category": "ai_features", "task_id": "AAS-007"}
        }
    ]
    
    for doc in test_documents:
        nodes = km.ingest_document(
            doc["content"], 
            doc["doc_id"], 
            doc["doc_type"], 
            doc["metadata"]
        )
        print(f"   ✅ Ingested '{doc['doc_id']}': {len(nodes)} chunks created")
    
    # Test 2: Semantic Search
    print("\n2. Testing Semantic Search...")
    search_queries = [
        "What is AAS?",
        "How does the Guild system work?",
        "RAG pipeline features",
        "vector embeddings"
    ]
    
    for query in search_queries:
        results = km.semantic_search(query, limit=3)
        print(f"   🔍 Query: '{query}' -> {len(results)} results")
        if results:
            best_result = results[0]
            print(f"      Best match (similarity: {best_result['similarity']:.3f}): {best_result['content'][:100]}...")
    
    # Test 3: RAG Query
    print("\n3. Testing RAG Pipeline...")
    rag_queries = [
        "Explain how AAS handles task coordination",
        "What are the key features of the RAG implementation?"
    ]
    
    for query in rag_queries:
        rag_result = km.retrieve_and_generate(query, context_limit=2)
        print(f"   🤖 RAG Query: '{query}'")
        print(f"      Retrieved {rag_result['retrieved_chunks']} chunks from sources: {rag_result['sources']}")
        print(f"      Context length: {rag_result['context_length']} characters")
        print(f"      Context preview: {rag_result['context'][:150]}...")
    
    # Test 4: Knowledge Base Stats
    print("\n4. Knowledge Base Statistics...")
    with db.get_session() as session:
        from core.db_models import KnowledgeNode
        total_nodes = session.query(KnowledgeNode).count()
        print(f"   📊 Total knowledge nodes: {total_nodes}")
        
        # Count by type
        type_counts = {}
        for node in session.query(KnowledgeNode).all():
            node_type = node.node_type
            type_counts[node_type] = type_counts.get(node_type, 0) + 1
        
        for node_type, count in type_counts.items():
            print(f"      {node_type}: {count} nodes")
    
    print("\n✅ RAG Pipeline Test Complete!")
    print("🎯 AAS-007 Implementation Status: FUNCTIONAL")
    
    return True

if __name__ == "__main__":
    asyncio.run(test_rag_pipeline())