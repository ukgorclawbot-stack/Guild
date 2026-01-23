"""
Example usage of the RAG Pipeline

Demonstrates how to:
1. Initialize the RAG pipeline
2. Ingest documentation and code
3. Perform semantic search
4. Generate augmented context for queries
"""

import asyncio
from pathlib import Path
from uaf.rag_pipeline import (
    RAGPipeline,
    EmbeddingsProvider,
    VectorStore,
    DocumentChunker,
    Document,
    DocumentType,
    ChunkStrategy
)
from loguru import logger


async def main():
    """Example RAG pipeline usage"""
    
    # 1. Initialize components
    logger.info("🚀 Initializing RAG Pipeline...")
    
    # Embeddings provider (using local model for demo)
    embeddings = EmbeddingsProvider(
        use_local_fallback=True
    )
    
    # Vector store (using fallback for demo - can use ChromaDB in production)
    vector_store = VectorStore(
        collection_name="aas_knowledge",
        persist_directory="./artifacts/rag_vectors",
        use_chromadb=False  # Set to True for production
    )
    
    # Document chunker with semantic strategy
    chunker = DocumentChunker(
        chunk_size=500,
        chunk_overlap=50,
        strategy=ChunkStrategy.SEMANTIC
    )
    
    # Create pipeline
    pipeline = RAGPipeline(embeddings, vector_store, chunker)
    
    logger.info("✅ RAG Pipeline initialized")
    
    # 2. Ingest sample documents
    logger.info("📚 Ingesting documents...")
    
    # Example 1: Ingest a single document
    doc1 = Document(
        id="rag_intro",
        content="""
# Retrieval-Augmented Generation (RAG)

RAG is a technique that enhances large language models by providing them with 
relevant context from a knowledge base. This approach combines the benefits of 
retrieval systems and generative models.

## How RAG Works

1. **Document Ingestion**: Documents are chunked and embedded into vectors
2. **Vector Storage**: Embeddings are stored in a vector database
3. **Semantic Search**: User queries are embedded and matched against stored vectors
4. **Context Assembly**: Relevant chunks are retrieved and assembled
5. **Augmented Generation**: LLM generates response using the provided context

## Benefits

- Reduces hallucinations by grounding responses in factual data
- Enables up-to-date information without retraining
- Provides source attribution for transparency
- Scales to large knowledge bases efficiently
""",
        doc_type=DocumentType.MARKDOWN,
        source_path="rag_intro.md",
        metadata={"category": "documentation", "topic": "RAG"}
    )
    
    chunks1 = await pipeline.ingest_document(doc1)
    logger.info(f"✅ Ingested 'rag_intro': {chunks1} chunks")
    
    # Example 2: Ingest Python code
    doc2 = Document(
        id="embeddings_example",
        content="""
from sentence_transformers import SentenceTransformer

def generate_embeddings(texts: list[str]) -> list[list[float]]:
    '''Generate embeddings for a list of texts using sentence transformers'''
    model = SentenceTransformer('all-MiniLM-L6-v2')
    embeddings = model.encode(texts, show_progress_bar=False)
    return embeddings.tolist()


def compute_similarity(emb1: list[float], emb2: list[float]) -> float:
    '''Compute cosine similarity between two embeddings'''
    import numpy as np
    dot_product = np.dot(emb1, emb2)
    norm_product = np.linalg.norm(emb1) * np.linalg.norm(emb2)
    return dot_product / norm_product


class EmbeddingsCache:
    '''Simple cache for embeddings to avoid recomputation'''
    
    def __init__(self):
        self.cache = {}
    
    def get(self, text: str) -> list[float] | None:
        '''Retrieve cached embedding'''
        return self.cache.get(text)
    
    def set(self, text: str, embedding: list[float]):
        '''Store embedding in cache'''
        self.cache[text] = embedding
""",
        doc_type=DocumentType.PYTHON,
        source_path="embeddings_example.py",
        metadata={"category": "code", "topic": "embeddings"}
    )
    
    chunks2 = await pipeline.ingest_document(doc2)
    logger.info(f"✅ Ingested 'embeddings_example': {chunks2} chunks")
    
    # Example 3: Ingest from a directory (if docs exist)
    docs_dir = Path("./docs")
    if docs_dir.exists():
        results = await pipeline.ingest_directory(
            docs_dir,
            file_patterns=['*.md', '*.py'],
            recursive=True
        )
        successful = len([r for r in results.values() if r > 0])
        logger.info(f"✅ Ingested {successful} documents from {docs_dir}")
    
    # 3. Perform semantic search
    logger.info("\n🔍 Performing semantic searches...")
    
    # Query 1: How does RAG work?
    query1 = "How does RAG combine retrieval and generation?"
    results1 = await pipeline.retrieve(query1, top_k=3)
    
    logger.info(f"\n📝 Query: {query1}")
    logger.info(f"Found {len(results1)} relevant chunks:")
    for i, result in enumerate(results1, 1):
        logger.info(f"\n{i}. Score: {result.score:.3f}")
        logger.info(f"   Source: {result.chunk.metadata.get('source_path', 'unknown')}")
        logger.info(f"   Preview: {result.chunk.content[:150]}...")
    
    # Query 2: Code-related query
    query2 = "How to compute similarity between embeddings?"
    results2 = await pipeline.retrieve(query2, top_k=2)
    
    logger.info(f"\n📝 Query: {query2}")
    logger.info(f"Found {len(results2)} relevant chunks:")
    for i, result in enumerate(results2, 1):
        logger.info(f"\n{i}. Score: {result.score:.3f}")
        logger.info(f"   Source: {result.chunk.metadata.get('source_path', 'unknown')}")
        logger.info(f"   Preview: {result.chunk.content[:150]}...")
    
    # 4. Generate augmented context for LLM
    logger.info("\n🤖 Generating augmented context...")
    
    query3 = "What are the benefits of using RAG?"
    context = await pipeline.generate_context(query3, max_tokens=1000, top_k=5)
    
    logger.info(f"\n📝 Query: {query3}")
    logger.info(f"Context tokens: {context.total_tokens}")
    logger.info(f"Chunks used: {context.metadata['chunks_used']}")
    logger.info(f"\n📄 Assembled Context:\n{'-' * 80}")
    logger.info(context.context_text[:500])
    logger.info(f"... ({len(context.context_text)} characters total)")
    
    # 5. Show statistics
    logger.info("\n📊 Pipeline Statistics:")
    stats = pipeline.get_statistics()
    for key, value in stats.items():
        logger.info(f"  {key}: {value}")
    
    logger.info("\n✅ Example complete!")


if __name__ == "__main__":
    asyncio.run(main())
