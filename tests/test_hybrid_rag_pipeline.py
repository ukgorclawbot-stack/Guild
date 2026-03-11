import pytest

from uaf.rag_pipeline import (
    ChunkStrategy,
    Document,
    DocumentChunker,
    DocumentType,
    EmbeddingsProvider,
    RAGPipeline,
    RetrievalStrategy,
    VectorStore,
)


@pytest.fixture
def hybrid_pipeline(tmp_path):
    embeddings = EmbeddingsProvider(use_local_fallback=True)
    vector_store = VectorStore(
        collection_name="hybrid_rag_test",
        persist_directory=str(tmp_path / "vectors"),
        use_chromadb=False,
    )
    chunker = DocumentChunker(
        chunk_size=160,
        chunk_overlap=20,
        strategy=ChunkStrategy.FIXED_SIZE,
    )
    return RAGPipeline(embeddings, vector_store, chunker)


@pytest.fixture
def hybrid_documents():
    return [
        Document(
            id="merlin_loops",
            content=(
                "Merlin autoresearch runs experiment loops and publishes the winning "
                "retrieval configuration for memory orchestration."
            ),
            doc_type=DocumentType.TEXT,
            source_path="Merlin/loops.txt",
        ),
        Document(
            id="guild_rollout",
            content=(
                "Guild CI triage applies the published winning configuration during "
                "rollout review for federation health checks."
            ),
            doc_type=DocumentType.TEXT,
            source_path="Guild/rollout.txt",
        ),
        Document(
            id="vector_basics",
            content=(
                "Vector similarity search finds semantically related notes for fast "
                "retrieval and ranking."
            ),
            doc_type=DocumentType.TEXT,
            source_path="docs/vector.txt",
        ),
    ]


class TestHybridRAGPipeline:
    def test_select_retrieval_strategy(self, hybrid_pipeline):
        assert (
            hybrid_pipeline.select_retrieval_strategy(
                "What dependency exists between Merlin and Guild?"
            )
            == RetrievalStrategy.HYBRID
        )
        assert (
            hybrid_pipeline.select_retrieval_strategy(
                "Find vector retrieval notes"
            )
            == RetrievalStrategy.VECTOR
        )

    @pytest.mark.asyncio
    async def test_hybrid_retrieval_adds_graph_linked_context(
        self, hybrid_pipeline, hybrid_documents
    ):
        for document in hybrid_documents:
            await hybrid_pipeline.ingest_document(document)

        vector_results = await hybrid_pipeline.retrieve(
            "autoresearch loops in Merlin",
            top_k=1,
            strategy=RetrievalStrategy.VECTOR,
        )
        hybrid_results = await hybrid_pipeline.retrieve(
            "autoresearch loops in Merlin",
            top_k=2,
            strategy=RetrievalStrategy.HYBRID,
            graph_neighbor_limit=2,
        )

        assert [result.chunk.document_id for result in vector_results] == ["merlin_loops"]
        assert any(result.chunk.document_id == "guild_rollout" for result in hybrid_results)
        assert any(
            result.relevance_reason and "graph-linked" in result.relevance_reason
            for result in hybrid_results
        )

    @pytest.mark.asyncio
    async def test_auto_context_uses_hybrid_for_relationship_queries(
        self, hybrid_pipeline, hybrid_documents
    ):
        for document in hybrid_documents:
            await hybrid_pipeline.ingest_document(document)

        context = await hybrid_pipeline.generate_context(
            "What is the dependency between autoresearch and rollout review?",
            top_k=3,
            strategy=RetrievalStrategy.AUTO,
            graph_neighbor_limit=2,
        )

        assert context.metadata["retrieval_strategy"] == RetrievalStrategy.HYBRID.value
        assert context.metadata["graph_related_chunks"] >= 1
        assert "[Related]" in context.context_text

    @pytest.mark.asyncio
    async def test_statistics_include_graph_relationships(
        self, hybrid_pipeline, hybrid_documents
    ):
        for document in hybrid_documents:
            await hybrid_pipeline.ingest_document(document)

        await hybrid_pipeline.retrieve(
            "What dependency exists between Merlin and Guild?",
            top_k=2,
            strategy=RetrievalStrategy.HYBRID,
        )

        stats = hybrid_pipeline.get_statistics()

        assert stats["indexed_chunks"] == 3
        assert stats["relationship_edges"] >= 1
        assert stats["graph_expansions"] >= 1
        assert "hybrid_exploratory" in stats["retrieval_profiles"]
