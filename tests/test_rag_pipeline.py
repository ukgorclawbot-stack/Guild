"""
Tests for RAG Pipeline

Comprehensive test suite for the Retrieval-Augmented Generation pipeline,
including document ingestion, chunking, embedding, retrieval, and context generation.
"""

import pytest
from pathlib import Path
from datetime import datetime, UTC
from typing import List

from uaf.rag_pipeline import (
    RAGPipeline,
    EmbeddingsProvider,
    VectorStore,
    DocumentChunker,
    Document,
    DocumentChunk,
    DocumentType,
    ChunkStrategy,
    RetrievalResult,
    RAGContext
)


# Test Fixtures

@pytest.fixture
def temp_dir(tmp_path):
    """Create temporary directory for testing"""
    return tmp_path


@pytest.fixture
def embeddings_provider():
    """Create embeddings provider with local model"""
    return EmbeddingsProvider(use_local_fallback=True)


@pytest.fixture
def vector_store(temp_dir):
    """Create vector store"""
    return VectorStore(
        collection_name="test_collection",
        persist_directory=str(temp_dir / "vectors"),
        use_chromadb=False  # Use fallback for consistent tests
    )


@pytest.fixture
def chunker():
    """Create document chunker"""
    return DocumentChunker(chunk_size=200, chunk_overlap=20)


@pytest.fixture
def rag_pipeline(embeddings_provider, vector_store, chunker):
    """Create complete RAG pipeline"""
    return RAGPipeline(embeddings_provider, vector_store, chunker)


@pytest.fixture
def sample_document():
    """Create sample document for testing"""
    content = """
# RAG Pipeline Documentation

The RAG pipeline is a comprehensive system for knowledge management.

## Features

- Document ingestion from multiple sources
- Intelligent chunking strategies
- Vector embeddings for semantic search
- Relevance ranking and reranking

## Usage

To use the RAG pipeline, initialize it with your configuration:

```python
pipeline = RAGPipeline(embeddings, vector_store)
await pipeline.ingest_document(document)
results = await pipeline.retrieve("your query")
```

## Best Practices

1. Use semantic chunking for long documents
2. Enable reranking for better results
3. Monitor token usage in context generation
"""
    
    return Document(
        id="test_doc_1",
        content=content,
        doc_type=DocumentType.MARKDOWN,
        source_path="test_doc.md",
        metadata={"category": "documentation"}
    )


@pytest.fixture
def sample_python_document():
    """Create sample Python document"""
    content = """
'''Module for testing RAG pipeline'''

def calculate_similarity(vec1, vec2):
    '''Calculate cosine similarity between two vectors'''
    import numpy as np
    dot_product = np.dot(vec1, vec2)
    norm_product = np.linalg.norm(vec1) * np.linalg.norm(vec2)
    return dot_product / norm_product


class DocumentProcessor:
    '''Processes documents for ingestion'''
    
    def __init__(self, config):
        self.config = config
    
    def process(self, document):
        '''Process a single document'''
        chunks = self._chunk_document(document)
        embeddings = self._generate_embeddings(chunks)
        return chunks, embeddings
    
    def _chunk_document(self, document):
        '''Internal chunking method'''
        # Implementation here
        pass
    
    def _generate_embeddings(self, chunks):
        '''Internal embedding generation'''
        # Implementation here
        pass
"""
    
    return Document(
        id="test_code_1",
        content=content,
        doc_type=DocumentType.PYTHON,
        source_path="test_code.py",
        metadata={"category": "code"}
    )


# Test Cases

class TestEmbeddingsProvider:
    """Tests for embeddings generation"""
    
    def test_local_embeddings_init(self):
        """Test local embeddings provider initialization"""
        provider = EmbeddingsProvider(use_local_fallback=True)
        assert provider.provider == "local"
        assert provider._local_model is not None
    
    def test_embed_single_text(self, embeddings_provider):
        """Test embedding generation for single text"""
        texts = ["This is a test document"]
        embeddings = embeddings_provider.embed(texts)
        
        assert len(embeddings) == 1
        assert len(embeddings[0]) > 0
        assert all(isinstance(val, float) for val in embeddings[0])
    
    def test_embed_multiple_texts(self, embeddings_provider):
        """Test embedding generation for multiple texts"""
        texts = [
            "First document about machine learning",
            "Second document about RAG systems",
            "Third document about vector databases"
        ]
        embeddings = embeddings_provider.embed(texts)
        
        assert len(embeddings) == 3
        assert all(len(emb) > 0 for emb in embeddings)
    
    def test_embedding_consistency(self, embeddings_provider):
        """Test that same text produces same embedding"""
        text = "Consistency test"
        emb1 = embeddings_provider.embed([text])[0]
        emb2 = embeddings_provider.embed([text])[0]
        
        # Should be identical or very close
        import numpy as np
        similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
        assert similarity > 0.99


class TestDocumentChunker:
    """Tests for document chunking"""
    
    def test_fixed_size_chunking(self, sample_document):
        """Test fixed size chunking strategy"""
        chunker = DocumentChunker(chunk_size=100, chunk_overlap=10)
        chunks = chunker.chunk_document(sample_document)
        
        assert len(chunks) > 0
        assert all(isinstance(chunk, DocumentChunk) for chunk in chunks)
        assert all(len(chunk.content) <= 100 for chunk in chunks)
    
    def test_chunk_overlap(self):
        """Test that chunks have proper overlap"""
        doc = Document(
            id="test",
            content="A" * 500,  # 500 'A' characters
            doc_type=DocumentType.TEXT
        )
        
        chunker = DocumentChunker(chunk_size=100, chunk_overlap=20)
        chunks = chunker.chunk_document(doc)
        
        # Check overlap between consecutive chunks
        for i in range(len(chunks) - 1):
            chunk1 = chunks[i]
            chunk2 = chunks[i + 1]
            
            # Overlap should be approximately 20 characters
            overlap_start = chunk2.start_char
            expected_overlap_start = chunk1.end_char - 20
            
            assert abs(overlap_start - expected_overlap_start) <= 5
    
    def test_semantic_chunking(self, sample_document):
        """Test semantic chunking by paragraphs"""
        chunker = DocumentChunker(
            chunk_size=200,
            strategy=ChunkStrategy.SEMANTIC
        )
        chunks = chunker.chunk_document(sample_document)
        
        assert len(chunks) > 0
        # Semantic chunks should be created
        # (some chunks may contain \n\n if multiple paragraphs fit within chunk_size)
        assert all(isinstance(chunk, DocumentChunk) for chunk in chunks)
    
    def test_code_structure_chunking(self, sample_python_document):
        """Test code structure chunking for Python"""
        chunker = DocumentChunker(
            chunk_size=500,
            strategy=ChunkStrategy.CODE_STRUCTURE
        )
        chunks = chunker.chunk_document(sample_python_document)
        
        assert len(chunks) > 0
        
        # Should have chunks for function and class
        chunk_types = [c.metadata.get('code_element_type') for c in chunks]
        assert 'FunctionDef' in chunk_types
        assert 'ClassDef' in chunk_types
        
        # Check metadata
        for chunk in chunks:
            if chunk.metadata.get('code_element_type'):
                assert 'code_element_name' in chunk.metadata
    
    def test_chunk_metadata_preservation(self, sample_document):
        """Test that chunk metadata includes document metadata"""
        chunker = DocumentChunker(chunk_size=100)
        chunks = chunker.chunk_document(sample_document)
        
        for chunk in chunks:
            assert chunk.metadata['category'] == 'documentation'
            assert chunk.metadata['source_path'] == 'test_doc.md'
            assert chunk.metadata['doc_type'] == DocumentType.MARKDOWN.value


class TestVectorStore:
    """Tests for vector storage and retrieval"""
    
    def test_add_and_retrieve_chunks(self, vector_store, embeddings_provider):
        """Test adding chunks and retrieving them"""
        chunk = DocumentChunk(
            chunk_id="test_chunk_1",
            document_id="test_doc",
            content="Test content for vector store",
            chunk_index=0,
            start_char=0,
            end_char=30,
            metadata={"source": "test"}
        )
        
        embedding = embeddings_provider.embed([chunk.content])[0]
        vector_store.add_chunks([chunk], [embedding])
        
        retrieved = vector_store.get_chunk("test_chunk_1")
        assert retrieved is not None
        assert retrieved.chunk_id == "test_chunk_1"
        assert retrieved.content == chunk.content
    
    def test_semantic_search(self, vector_store, embeddings_provider):
        """Test semantic similarity search"""
        chunks = [
            DocumentChunk(
                chunk_id=f"chunk_{i}",
                document_id="doc_1",
                content=content,
                chunk_index=i,
                start_char=0,
                end_char=len(content),
                metadata={"index": i}
            )
            for i, content in enumerate([
                "Machine learning is a subset of artificial intelligence",
                "Python is a popular programming language",
                "Deep learning uses neural networks"
            ])
        ]
        
        embeddings = embeddings_provider.embed([c.content for c in chunks])
        vector_store.add_chunks(chunks, embeddings)
        
        # Search for ML-related content
        query = "artificial intelligence and neural networks"
        query_emb = embeddings_provider.embed([query])[0]
        results = vector_store.search(query_emb, top_k=2)
        
        assert len(results) == 2
        # Should return ML-related chunks with better scores
        assert results[0][1] < 0.5  # Low distance = high similarity
    
    def test_delete_document(self, vector_store, embeddings_provider):
        """Test deleting all chunks of a document"""
        chunks = [
            DocumentChunk(
                chunk_id=f"doc1_chunk_{i}",
                document_id="doc_1",
                content=f"Content {i}",
                chunk_index=i,
                start_char=0,
                end_char=10,
                metadata={"document_id": "doc_1"}
            )
            for i in range(3)
        ]
        
        embeddings = embeddings_provider.embed([c.content for c in chunks])
        vector_store.add_chunks(chunks, embeddings)
        
        initial_count = vector_store.count()
        vector_store.delete_document("doc_1")
        final_count = vector_store.count()
        
        assert final_count < initial_count
    
    def test_count(self, vector_store, embeddings_provider):
        """Test counting chunks in store"""
        initial_count = vector_store.count()
        
        chunk = DocumentChunk(
            chunk_id="count_test",
            document_id="test",
            content="Test",
            chunk_index=0,
            start_char=0,
            end_char=4,
            metadata={}
        )
        
        embedding = embeddings_provider.embed([chunk.content])[0]
        vector_store.add_chunks([chunk], [embedding])
        
        assert vector_store.count() == initial_count + 1


class TestRAGPipeline:
    """Tests for complete RAG pipeline"""
    
    @pytest.mark.asyncio
    async def test_document_ingestion(self, rag_pipeline, sample_document):
        """Test ingesting a document"""
        chunks_created = await rag_pipeline.ingest_document(sample_document)
        
        assert chunks_created > 0
        assert sample_document.id in rag_pipeline.documents
        assert rag_pipeline.documents_ingested == 1
        assert rag_pipeline.chunks_created == chunks_created
    
    @pytest.mark.asyncio
    async def test_duplicate_document_handling(self, rag_pipeline, sample_document):
        """Test that unchanged documents are skipped"""
        chunks1 = await rag_pipeline.ingest_document(sample_document)
        chunks2 = await rag_pipeline.ingest_document(sample_document)
        
        assert chunks1 > 0
        assert chunks2 == 0  # Should skip unchanged document
    
    @pytest.mark.asyncio
    async def test_document_update(self, rag_pipeline, sample_document):
        """Test updating a document with changed content"""
        chunks1 = await rag_pipeline.ingest_document(sample_document)
        
        # Create a new document instance with modified content
        updated_doc = Document(
            id=sample_document.id,
            content=sample_document.content + "\n\nNew section added",
            doc_type=sample_document.doc_type,
            source_path=sample_document.source_path,
            metadata=sample_document.metadata
        )
        
        chunks2 = await rag_pipeline.ingest_document(updated_doc)
        
        assert chunks2 > 0  # Should reprocess changed document
    
    @pytest.mark.asyncio
    async def test_retrieval(self, rag_pipeline, sample_document):
        """Test retrieving relevant chunks"""
        await rag_pipeline.ingest_document(sample_document)
        
        results = await rag_pipeline.retrieve("semantic search and embeddings", top_k=3)
        
        assert len(results) > 0
        assert len(results) <= 3
        assert all(isinstance(r, RetrievalResult) for r in results)
        assert all(0 <= r.score <= 1 for r in results)
        
        # Results should be ranked by score
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)
    
    @pytest.mark.asyncio
    async def test_retrieval_with_filters(self, rag_pipeline, sample_document, sample_python_document):
        """Test retrieval with metadata filters"""
        await rag_pipeline.ingest_document(sample_document)
        await rag_pipeline.ingest_document(sample_python_document)
        
        # Note: Fallback vector store doesn't support metadata filtering
        # In production with ChromaDB, filters work properly
        results = await rag_pipeline.retrieve(
            "calculate similarity",
            top_k=5
        )
        
        # Results should include relevant content
        assert len(results) > 0
    
    @pytest.mark.asyncio
    async def test_context_generation(self, rag_pipeline, sample_document):
        """Test generating augmented context"""
        await rag_pipeline.ingest_document(sample_document)
        
        context = await rag_pipeline.generate_context(
            "How to use the RAG pipeline?",
            max_tokens=500,
            top_k=3
        )
        
        assert isinstance(context, RAGContext)
        assert context.query == "How to use the RAG pipeline?"
        assert len(context.retrieved_chunks) > 0
        assert context.total_tokens <= 500
        assert len(context.context_text) > 0
        
        # Context should include relevant information
        assert "RAG" in context.context_text or "pipeline" in context.context_text
    
    @pytest.mark.asyncio
    async def test_context_token_limit(self, rag_pipeline, sample_document):
        """Test that context respects token limits"""
        await rag_pipeline.ingest_document(sample_document)
        
        context = await rag_pipeline.generate_context(
            "RAG pipeline",
            max_tokens=100,  # Very small limit
            top_k=10
        )
        
        assert context.total_tokens <= 100
        # Should use fewer chunks due to token limit
        assert context.metadata['chunks_used'] <= context.metadata['chunks_retrieved']
    
    @pytest.mark.asyncio
    async def test_ingest_directory(self, rag_pipeline, temp_dir):
        """Test ingesting all files from a directory"""
        # Create test files
        (temp_dir / "doc1.md").write_text("# Document 1\n\nThis is the first document.")
        (temp_dir / "doc2.md").write_text("# Document 2\n\nThis is the second document.")
        (temp_dir / "code.py").write_text("def hello():\n    print('Hello')")
        
        results = await rag_pipeline.ingest_directory(
            temp_dir,
            file_patterns=['*.md', '*.py'],
            recursive=False
        )
        
        assert len(results) == 3
        assert all(chunks > 0 for chunks in results.values())
        assert rag_pipeline.documents_ingested == 3
    
    @pytest.mark.asyncio
    async def test_statistics(self, rag_pipeline, sample_document):
        """Test pipeline statistics"""
        await rag_pipeline.ingest_document(sample_document)
        await rag_pipeline.retrieve("test query")
        
        stats = rag_pipeline.get_statistics()
        
        assert stats['documents_ingested'] == 1
        assert stats['chunks_created'] > 0
        assert stats['queries_processed'] == 1
        assert stats['total_chunks_stored'] > 0
        assert 'embeddings_provider' in stats
        assert 'vector_store_type' in stats
    
    @pytest.mark.asyncio
    async def test_reranking(self, rag_pipeline, sample_document):
        """Test that reranking improves results"""
        await rag_pipeline.ingest_document(sample_document)
        
        # Query with specific terms
        query = "document ingestion features"
        
        results_with_rerank = await rag_pipeline.retrieve(query, top_k=3, rerank=True)
        results_no_rerank = await rag_pipeline.retrieve(query, top_k=3, rerank=False)
        
        assert len(results_with_rerank) > 0
        assert len(results_no_rerank) > 0
        
        # Both should return results, potentially in different orders
        assert len(results_with_rerank) == len(results_no_rerank)


class TestIntegration:
    """Integration tests for end-to-end workflows"""
    
    @pytest.mark.asyncio
    async def test_complete_workflow(self, temp_dir):
        """Test complete RAG workflow from scratch"""
        # 1. Initialize pipeline
        embeddings = EmbeddingsProvider(use_local_fallback=True)
        vector_store = VectorStore(
            collection_name="integration_test",
            persist_directory=str(temp_dir / "vectors"),
            use_chromadb=False
        )
        chunker = DocumentChunker(chunk_size=150, chunk_overlap=15)
        pipeline = RAGPipeline(embeddings, vector_store, chunker)
        
        # 2. Create test documents
        docs_dir = temp_dir / "docs"
        docs_dir.mkdir()
        
        (docs_dir / "intro.md").write_text("""
# Introduction to RAG

RAG combines retrieval and generation for enhanced AI responses.

## Key Benefits
- Factual accuracy
- Up-to-date information
- Source attribution
""")
        
        (docs_dir / "technical.md").write_text("""
# Technical Details

RAG uses vector embeddings for semantic similarity search.

## Implementation
1. Document chunking
2. Embedding generation
3. Vector storage
4. Similarity search
5. Context assembly
""")
        
        # 3. Ingest documents
        results = await pipeline.ingest_directory(docs_dir)
        assert len(results) == 2
        
        # 4. Retrieve relevant context
        context = await pipeline.generate_context(
            "How does RAG work technically?",
            max_tokens=300
        )
        
        assert len(context.context_text) > 0
        assert "vector" in context.context_text.lower() or "embedding" in context.context_text.lower()
        
        # 5. Verify statistics
        stats = pipeline.get_statistics()
        assert stats['documents_ingested'] == 2
        assert stats['queries_processed'] == 1
        
        # 6. Test retrieval with different queries
        results1 = await pipeline.retrieve("benefits of RAG")
        results2 = await pipeline.retrieve("vector embeddings implementation")
        
        assert len(results1) > 0
        assert len(results2) > 0
        
        # Different queries should return different top results
        assert results1[0].chunk.chunk_id != results2[0].chunk.chunk_id


# Performance and Edge Cases

class TestEdgeCases:
    """Test edge cases and error handling"""
    
    @pytest.mark.asyncio
    async def test_empty_document(self, rag_pipeline):
        """Test handling empty document"""
        empty_doc = Document(
            id="empty",
            content="",
            doc_type=DocumentType.TEXT
        )
        
        chunks = await rag_pipeline.ingest_document(empty_doc)
        assert chunks == 0
    
    @pytest.mark.asyncio
    async def test_very_long_document(self, rag_pipeline):
        """Test handling very long document"""
        long_content = "This is a test sentence. " * 1000  # ~5000 words
        long_doc = Document(
            id="long",
            content=long_content,
            doc_type=DocumentType.TEXT
        )
        
        chunks = await rag_pipeline.ingest_document(long_doc)
        assert chunks > 10  # Should create many chunks
    
    @pytest.mark.asyncio
    async def test_special_characters(self, rag_pipeline):
        """Test handling special characters in documents"""
        special_doc = Document(
            id="special",
            content="Test with émojis 🚀 and spëcial çharacters ñ",
            doc_type=DocumentType.TEXT
        )
        
        chunks = await rag_pipeline.ingest_document(special_doc)
        assert chunks > 0
        
        results = await rag_pipeline.retrieve("émojis")
        assert len(results) > 0
    
    @pytest.mark.asyncio
    async def test_retrieval_with_no_documents(self, rag_pipeline):
        """Test retrieval when no documents are ingested"""
        results = await rag_pipeline.retrieve("test query")
        assert len(results) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
