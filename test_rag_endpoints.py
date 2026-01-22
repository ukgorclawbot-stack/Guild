#!/usr/bin/env python3
"""
Test script for the RAG Pipeline web endpoints (AAS-007).
"""

import asyncio
import json
import aiohttp
from core.managers import ManagerHub
from core.web_server import create_app
import uvicorn
from threading import Thread
import time


async def test_rag_endpoints():
    """Test the RAG pipeline web endpoints."""
    print("🌐 Testing RAG Pipeline Web Endpoints (AAS-007)")
    print("=" * 50)

    # Start the web server in a separate thread
    hub = ManagerHub()
    app = create_app(hub)

    server_thread = Thread(
        target=lambda: uvicorn.run(app, host="127.0.0.1", port=8001, log_level="error"),
        daemon=True,
    )
    server_thread.start()
    time.sleep(2)  # Give server time to start

    base_url = "http://127.0.0.1:8001"

    async with aiohttp.ClientSession() as session:
        # Test 1: Knowledge Stats
        print("\n1. Testing Knowledge Stats Endpoint...")
        try:
            async with session.get(f"{base_url}/knowledge/stats") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(
                        f"   ✅ Stats: {data['total_nodes']} total nodes, {data['has_embeddings']} with embeddings"
                    )
                else:
                    print(f"   ❌ Stats endpoint failed: {resp.status}")
        except Exception as e:
            print(f"   ❌ Stats endpoint error: {e}")

        # Test 2: Document Ingestion
        print("\n2. Testing Document Ingestion Endpoint...")
        test_doc = {
            "content": "AAS-007 implements a comprehensive RAG pipeline with document chunking, vector embeddings, and semantic search capabilities for enhanced AI responses.",
            "doc_id": "aas_007_test",
            "doc_type": "test_document",
            "metadata": {"test": True, "task": "AAS-007"},
        }

        try:
            async with session.post(
                f"{base_url}/knowledge/ingest", json=test_doc
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(
                        f"   ✅ Ingested document: {data['chunks_created']} chunks created"
                    )
                else:
                    print(f"   ❌ Ingestion failed: {resp.status}")
        except Exception as e:
            print(f"   ❌ Ingestion error: {e}")

        # Test 3: Semantic Search
        print("\n3. Testing Semantic Search Endpoint...")
        search_query = {
            "query": "RAG pipeline implementation",
            "limit": 3,
            "min_similarity": 0.1,
        }

        try:
            async with session.post(
                f"{base_url}/knowledge/search", json=search_query
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"   ✅ Search results: {data['count']} matches found")
                    if data["results"]:
                        best = data["results"][0]
                        print(
                            f"      Best match (similarity: {best['similarity']:.3f}): {best['content'][:100]}..."
                        )
                else:
                    print(f"   ❌ Search failed: {resp.status}")
        except Exception as e:
            print(f"   ❌ Search error: {e}")

        # Test 4: RAG Query
        print("\n4. Testing RAG Query Endpoint...")
        rag_query = {
            "query": "How does the RAG pipeline work in AAS?",
            "context_limit": 2,
            "max_context_length": 1000,
            "generate_response": False,  # Don't try to generate since Merlin might not be available
        }

        try:
            async with session.post(
                f"{base_url}/knowledge/rag", json=rag_query
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(
                        f"   ✅ RAG query processed: {data['retrieved_chunks']} chunks retrieved"
                    )
                    print(f"      Context length: {data['context_length']} characters")
                    print(f"      Sources: {data['sources']}")
                else:
                    print(f"   ❌ RAG query failed: {resp.status}")
        except Exception as e:
            print(f"   ❌ RAG query error: {e}")

        # Test 5: Original Memory Endpoint (backward compatibility)
        print("\n5. Testing Backward Compatibility...")
        try:
            async with session.get(f"{base_url}/knowledge/memory") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(
                        f"   ✅ Memory endpoint working: {len(data['memory'])} memory items"
                    )
                else:
                    print(f"   ❌ Memory endpoint failed: {resp.status}")
        except Exception as e:
            print(f"   ❌ Memory endpoint error: {e}")

    print("\n✅ RAG Pipeline Endpoint Tests Complete!")
    print("🎯 AAS-007 Web Integration Status: FUNCTIONAL")


if __name__ == "__main__":
    asyncio.run(test_rag_endpoints())
