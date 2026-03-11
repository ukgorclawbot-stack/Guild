"""
RAG Pipeline - Retrieval-Augmented Generation for AAS

This module implements a comprehensive RAG pipeline that enables AAS to learn from
all documentation, code, and historical context. It provides semantic search,
intelligent retrieval, and context augmentation for autonomous development.

Features:
- Multi-format document ingestion (Python, Markdown, JSON, YAML, text)
- Intelligent text chunking with overlap
- Vector embeddings with OpenAI and local fallbacks
- ChromaDB/FAISS vector storage
- Semantic search with relevance ranking
- Context window optimization
- Incremental updates and caching
"""

from typing import List, Dict, Any, Optional, Tuple, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import asyncio
from enum import Enum
import math
import re

from loguru import logger

try:
    import chromadb
    from chromadb.config import Settings

    CHROMADB_AVAILABLE = True
except Exception as e:
    CHROMADB_AVAILABLE = False
    logger.warning(
        f"ChromaDB unavailable ({type(e).__name__}), using fallback storage"
    )

try:
    import openai

    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    logger.warning("OpenAI not available for embeddings")


class DocumentType(Enum):
    """Types of documents that can be ingested"""

    PYTHON = "python"
    MARKDOWN = "markdown"
    JSON = "json"
    YAML = "yaml"
    TEXT = "text"
    CODE = "code"


class ChunkStrategy(Enum):
    """Strategies for chunking documents"""

    FIXED_SIZE = "fixed_size"
    SEMANTIC = "semantic"
    CODE_STRUCTURE = "code_structure"


class RetrievalStrategy(Enum):
    """Strategies for query-time retrieval."""

    VECTOR = "vector"
    HYBRID = "hybrid"
    AUTO = "auto"


@dataclass
class Document:
    """Represents a document in the RAG system"""

    id: str
    content: str
    doc_type: DocumentType
    metadata: Dict[str, Any] = field(default_factory=dict)
    source_path: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    hash: Optional[str] = None

    def __post_init__(self):
        if self.hash is None:
            self.hash = hashlib.sha256(self.content.encode()).hexdigest()


@dataclass
class DocumentChunk:
    """Represents a chunk of a document"""

    chunk_id: str
    document_id: str
    content: str
    chunk_index: int
    start_char: int
    end_char: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None


@dataclass
class RetrievalResult:
    """Result from semantic retrieval"""

    chunk: DocumentChunk
    score: float
    relevance_reason: Optional[str] = None
    rank: int = 0


@dataclass
class RAGContext:
    """Context assembled for RAG augmentation"""

    query: str
    retrieved_chunks: List[RetrievalResult]
    total_tokens: int
    context_text: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class EmbeddingsProvider:
    """Manages embedding generation with fallbacks"""

    def __init__(
        self,
        openai_api_key: Optional[str] = None,
        model: str = "text-embedding-3-small",
        use_local_fallback: bool = True,
    ):
        self.openai_api_key = openai_api_key
        self.model = model
        self.use_local_fallback = use_local_fallback
        self._local_model = None

        if OPENAI_AVAILABLE and openai_api_key:
            openai.api_key = openai_api_key
            self.provider = "openai"
        elif use_local_fallback:
            self._init_local_model()
            self.provider = "local"
        else:
            raise ValueError("No embedding provider available")

    def _init_local_model(self):
        """Initialize local sentence transformer model"""
        try:
            from sentence_transformers import SentenceTransformer

            self._local_model = SentenceTransformer("all-MiniLM-L6-v2")
            logger.info("✅ Local embeddings model loaded: all-MiniLM-L6-v2")
        except ImportError:
            self._local_model = _HashEmbeddingModel()
            logger.warning(
                "sentence-transformers not available, using hash-based embeddings"
            )

    def embed(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for texts"""
        if self.provider == "openai":
            return self._embed_openai(texts)
        else:
            return self._embed_local(texts)

    def _embed_openai(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using OpenAI"""
        try:
            response = openai.embeddings.create(model=self.model, input=texts)
            return [item.embedding for item in response.data]
        except Exception as e:
            logger.error(f"OpenAI embedding failed: {e}")
            if self.use_local_fallback and self._local_model is None:
                self._init_local_model()
            return self._embed_local(texts)

    def _embed_local(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using local model"""
        if self._local_model is None:
            self._init_local_model()

        embeddings = self._local_model.encode(texts, show_progress_bar=False)
        return embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings


class _HashEmbeddingModel:
    """Deterministic local embedder when sentence-transformers is unavailable."""

    _stopwords = {
        "and",
        "or",
        "the",
        "is",
        "a",
        "an",
        "of",
        "to",
        "for",
        "in",
        "on",
        "with",
        "uses",
        "use",
        "using",
        "this",
        "that",
        "it",
        "as",
        "by",
        "be",
        "are",
        "was",
        "were",
    }

    def __init__(self, dim: int = 384, weight_power: float = 1.0):
        self.dim = dim
        self.weight_power = weight_power

    def encode(self, texts: List[str], show_progress_bar: bool = False):
        vectors: List[List[float]] = []

        for text in texts:
            tokens = re.findall(r"[a-z0-9]+", text.lower())
            filtered = [t for t in tokens if t not in self._stopwords]
            tokens = filtered if filtered else tokens

            values = [0.0] * self.dim

            if tokens:
                for token in tokens:
                    idx = int(hashlib.sha256(token.encode()).hexdigest(), 16) % self.dim
                    weight = float(len(token)) ** self.weight_power
                    values[idx] += weight
            else:
                idx = int(hashlib.sha256(text.encode()).hexdigest(), 16) % self.dim
                values[idx] = 1.0

            norm = math.sqrt(sum(v * v for v in values)) or 1.0
            vectors.append([v / norm for v in values])

        return vectors


class DocumentChunker:
    """Handles intelligent document chunking"""

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        strategy: ChunkStrategy = ChunkStrategy.FIXED_SIZE,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.strategy = strategy

    def chunk_document(self, document: Document) -> List[DocumentChunk]:
        """Chunk a document based on strategy"""
        if (
            self.strategy == ChunkStrategy.CODE_STRUCTURE
            and document.doc_type == DocumentType.PYTHON
        ):
            return self._chunk_code_structure(document)
        elif self.strategy == ChunkStrategy.SEMANTIC:
            return self._chunk_semantic(document)
        else:
            return self._chunk_fixed_size(document)

    def _chunk_fixed_size(self, document: Document) -> List[DocumentChunk]:
        """Chunk document with fixed size and overlap"""
        chunks = []
        content = document.content

        start = 0
        chunk_index = 0

        while start < len(content):
            end = min(start + self.chunk_size, len(content))
            chunk_content = content[start:end]

            chunk_id = f"{document.id}_chunk_{chunk_index}"
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    document_id=document.id,
                    content=chunk_content,
                    chunk_index=chunk_index,
                    start_char=start,
                    end_char=end,
                    metadata={
                        **document.metadata,
                        "doc_type": document.doc_type.value,
                        "source_path": document.source_path,
                        "document_id": document.id,
                        "chunk_index": chunk_index,
                        "start_char": start,
                        "end_char": end,
                    },
                )
            )

            start += self.chunk_size - self.chunk_overlap
            chunk_index += 1

        return chunks

    def _chunk_semantic(self, document: Document) -> List[DocumentChunk]:
        """Chunk document by semantic boundaries (paragraphs, sections)"""
        # Split by double newlines (paragraphs)
        paragraphs = document.content.split("\n\n")
        chunks = []
        chunk_index = 0
        current_chunk = []
        current_size = 0
        start_char = 0

        for para in paragraphs:
            para_size = len(para)

            if current_size + para_size > self.chunk_size and current_chunk:
                # Create chunk from accumulated paragraphs
                chunk_content = "\n\n".join(current_chunk)
                chunk_id = f"{document.id}_chunk_{chunk_index}"
                chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        document_id=document.id,
                        content=chunk_content,
                        chunk_index=chunk_index,
                        start_char=start_char,
                        end_char=start_char + len(chunk_content),
                        metadata={
                            **document.metadata,
                            "doc_type": document.doc_type.value,
                            "source_path": document.source_path,
                            "document_id": document.id,
                            "chunk_index": chunk_index,
                            "start_char": start_char,
                            "end_char": start_char + len(chunk_content),
                        },
                    )
                )
                chunk_index += 1
                start_char += len(chunk_content) + 2  # +2 for \n\n
                current_chunk = []
                current_size = 0

            current_chunk.append(para)
            current_size += para_size

        # Add remaining paragraphs as final chunk
        if current_chunk:
            chunk_content = "\n\n".join(current_chunk)
            chunk_id = f"{document.id}_chunk_{chunk_index}"
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    document_id=document.id,
                    content=chunk_content,
                    chunk_index=chunk_index,
                    start_char=start_char,
                    end_char=start_char + len(chunk_content),
                    metadata={
                        **document.metadata,
                        "doc_type": document.doc_type.value,
                        "source_path": document.source_path,
                        "document_id": document.id,
                        "chunk_index": chunk_index,
                        "start_char": start_char,
                        "end_char": start_char + len(chunk_content),
                    },
                )
            )

        return chunks

    def _chunk_code_structure(self, document: Document) -> List[DocumentChunk]:
        """Chunk Python code by functions and classes"""
        import ast

        chunks = []
        try:
            tree = ast.parse(document.content)

            chunk_index = 0
            for node in ast.walk(tree):
                if isinstance(
                    node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)
                ):
                    start_line = node.lineno - 1
                    end_line = node.end_lineno

                    lines = document.content.split("\n")
                    chunk_content = "\n".join(lines[start_line:end_line])

                    # Calculate character positions
                    start_char = sum(len(line) + 1 for line in lines[:start_line])
                    end_char = start_char + len(chunk_content)

                    chunk_id = f"{document.id}_chunk_{chunk_index}"
                    chunks.append(
                        DocumentChunk(
                            chunk_id=chunk_id,
                            document_id=document.id,
                            content=chunk_content,
                            chunk_index=chunk_index,
                            start_char=start_char,
                            end_char=end_char,
                            metadata={
                                **document.metadata,
                                "doc_type": document.doc_type.value,
                                "source_path": document.source_path,
                                "document_id": document.id,
                                "chunk_index": chunk_index,
                                "start_char": start_char,
                                "end_char": end_char,
                                "code_element_type": node.__class__.__name__,
                                "code_element_name": node.name,
                            },
                        )
                    )
                    chunk_index += 1

            # If no chunks created (e.g., module-level code), fall back to fixed size
            if not chunks:
                return self._chunk_fixed_size(document)

        except SyntaxError:
            logger.warning(
                f"Failed to parse Python code in {document.id}, using fixed size"
            )
            return self._chunk_fixed_size(document)

        return chunks


class VectorStore:
    """Manages vector storage and retrieval"""

    def __init__(
        self,
        collection_name: str = "aas_knowledge",
        persist_directory: Optional[str] = None,
        use_chromadb: bool = True,
    ):
        self.collection_name = collection_name
        self.use_chromadb = use_chromadb and CHROMADB_AVAILABLE

        if self.use_chromadb:
            self._init_chromadb(persist_directory)
        else:
            self._init_fallback()

    def _init_chromadb(self, persist_directory: Optional[str]):
        """Initialize ChromaDB"""
        settings = Settings(
            persist_directory=persist_directory or "./artifacts/rag_vectors",
            anonymized_telemetry=False,
        )
        self.client = chromadb.Client(settings)

        try:
            self.collection = self.client.get_collection(name=self.collection_name)
            logger.info(f"✅ Loaded existing collection: {self.collection_name}")
        except Exception:
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"description": "AAS knowledge base"},
            )
            logger.info(f"✅ Created new collection: {self.collection_name}")

    def _init_fallback(self):
        """Initialize in-memory fallback storage"""
        self.chunks: Dict[str, Tuple[DocumentChunk, List[float]]] = {}
        logger.warning("Using in-memory fallback storage (not persistent)")

    def add_chunks(self, chunks: List[DocumentChunk], embeddings: List[List[float]]):
        """Add chunks with embeddings to vector store"""
        if self.use_chromadb:
            self.collection.add(
                ids=[chunk.chunk_id for chunk in chunks],
                embeddings=embeddings,
                documents=[chunk.content for chunk in chunks],
                metadatas=[chunk.metadata for chunk in chunks],
            )
        else:
            for chunk, embedding in zip(chunks, embeddings):
                self.chunks[chunk.chunk_id] = (chunk, embedding)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """Search for similar chunks"""
        if self.use_chromadb:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=filter_metadata,
            )

            # Format results: (chunk_id, distance, metadata)
            return [
                (
                    results["ids"][0][i],
                    results["distances"][0][i],
                    results["metadatas"][0][i],
                )
                for i in range(len(results["ids"][0]))
            ]
        else:
            # Fallback: compute cosine similarity
            import numpy as np

            similarities = []
            for chunk_id, (chunk, emb) in self.chunks.items():
                similarity = np.dot(query_embedding, emb) / (
                    np.linalg.norm(query_embedding) * np.linalg.norm(emb)
                )
                similarities.append((chunk_id, 1 - similarity, chunk.metadata))

            # Sort by distance (lower is better)
            similarities.sort(key=lambda x: x[1])
            return similarities[:top_k]

    def get_chunk(self, chunk_id: str) -> Optional[DocumentChunk]:
        """Retrieve a specific chunk"""
        if self.use_chromadb:
            results = self.collection.get(ids=[chunk_id])
            if results["ids"]:
                return DocumentChunk(
                    chunk_id=chunk_id,
                    document_id=results["metadatas"][0].get("document_id", ""),
                    content=results["documents"][0],
                    chunk_index=results["metadatas"][0].get("chunk_index", 0),
                    start_char=results["metadatas"][0].get("start_char", 0),
                    end_char=results["metadatas"][0].get("end_char", 0),
                    metadata=results["metadatas"][0],
                )
        else:
            if chunk_id in self.chunks:
                return self.chunks[chunk_id][0]

        return None

    def delete_document(self, document_id: str):
        """Delete all chunks of a document"""
        if self.use_chromadb:
            self.collection.delete(where={"document_id": document_id})
        else:
            to_delete = [
                chunk_id
                for chunk_id, (chunk, _) in self.chunks.items()
                if chunk.document_id == document_id
            ]
            for chunk_id in to_delete:
                del self.chunks[chunk_id]

    def count(self) -> int:
        """Get total number of chunks in store"""
        if self.use_chromadb:
            return self.collection.count()
        else:
            return len(self.chunks)


class RAGPipeline:
    """Complete RAG pipeline for AAS knowledge management."""

    def __init__(
        self,
        embeddings_provider: EmbeddingsProvider,
        vector_store: VectorStore,
        chunker: Optional[DocumentChunker] = None,
    ):
        self.embeddings = embeddings_provider
        self.vector_store = vector_store
        self.chunker = chunker or DocumentChunker()

        # Document tracking
        self.documents: Dict[str, Document] = {}
        self.chunk_map: Dict[str, str] = {}  # chunk_id -> document_id
        self.chunk_index: Dict[str, DocumentChunk] = {}
        self.document_chunks: Dict[str, List[str]] = {}

        # Lightweight graph-style relationship indexes for hybrid retrieval
        self.term_index: Dict[str, Set[str]] = {}
        self.graph_edges: Dict[str, Dict[str, float]] = {}

        # Statistics
        self.documents_ingested = 0
        self.chunks_created = 0
        self.queries_processed = 0
        self.graph_expansions = 0

        logger.info("✅ RAG Pipeline initialized")

    def get_retrieval_profiles(self) -> Dict[str, Dict[str, Any]]:
        """Return experiment-ready retrieval profiles for A/B testing."""
        return {
            "vector_baseline": {
                "strategy": RetrievalStrategy.VECTOR.value,
                "top_k": 5,
                "rerank": True,
                "graph_neighbor_limit": 0,
            },
            "hybrid_relationship": {
                "strategy": RetrievalStrategy.HYBRID.value,
                "top_k": 5,
                "rerank": True,
                "graph_neighbor_limit": 2,
            },
            "hybrid_exploratory": {
                "strategy": RetrievalStrategy.HYBRID.value,
                "top_k": 7,
                "rerank": True,
                "graph_neighbor_limit": 4,
            },
        }

    def select_retrieval_strategy(self, query: str) -> RetrievalStrategy:
        """Choose vector or hybrid retrieval based on query intent."""
        lowered = query.lower()
        relationship_markers = (
            "relationship",
            "related",
            "between",
            "dependency",
            "dependencies",
            "depends on",
            "impact",
            "influence",
            "linked",
            "connect",
            "flow",
            "compare",
            "versus",
            " vs ",
            "why",
        )

        if any(marker in lowered for marker in relationship_markers):
            return RetrievalStrategy.HYBRID

        if "how" in lowered and any(
            marker in lowered for marker in ("work", "works", "interact", "propagate")
        ):
            return RetrievalStrategy.HYBRID

        return RetrievalStrategy.VECTOR

    def _normalize_retrieval_strategy(
        self, query: str, strategy: RetrievalStrategy | str
    ) -> RetrievalStrategy:
        if isinstance(strategy, RetrievalStrategy):
            normalized = strategy
        else:
            try:
                normalized = RetrievalStrategy(str(strategy))
            except ValueError:
                logger.warning(
                    f"Unknown retrieval strategy '{strategy}', defaulting to auto"
                )
                normalized = RetrievalStrategy.AUTO

        if normalized == RetrievalStrategy.AUTO:
            return self.select_retrieval_strategy(query)

        return normalized

    def _extract_terms(self, text: str) -> Set[str]:
        tokens = {
            token
            for token in re.findall(r"[a-zA-Z0-9_]+", text.lower())
            if len(token) >= 4 and token not in _HashEmbeddingModel._stopwords
        }
        return tokens

    def _add_graph_edge(self, source_id: str, target_id: str, weight: float):
        if source_id == target_id:
            return

        self.graph_edges.setdefault(source_id, {})
        self.graph_edges.setdefault(target_id, {})

        current_forward = self.graph_edges[source_id].get(target_id, 0.0)
        current_reverse = self.graph_edges[target_id].get(source_id, 0.0)
        new_weight = max(weight, current_forward, current_reverse)

        self.graph_edges[source_id][target_id] = new_weight
        self.graph_edges[target_id][source_id] = new_weight

    def _clear_document_indexes(self, document_id: str):
        chunk_ids = self.document_chunks.pop(document_id, [])
        if not chunk_ids:
            return

        chunk_id_set = set(chunk_ids)

        for term, indexed_chunk_ids in list(self.term_index.items()):
            indexed_chunk_ids.difference_update(chunk_id_set)
            if not indexed_chunk_ids:
                del self.term_index[term]

        for chunk_id in chunk_ids:
            self.chunk_map.pop(chunk_id, None)
            self.chunk_index.pop(chunk_id, None)

            for neighbor_id in list(self.graph_edges.get(chunk_id, {})):
                neighbor_edges = self.graph_edges.get(neighbor_id)
                if neighbor_edges is not None:
                    neighbor_edges.pop(chunk_id, None)
                    if not neighbor_edges:
                        self.graph_edges.pop(neighbor_id, None)

            self.graph_edges.pop(chunk_id, None)

    def _index_chunk_graph(self, chunks: List[DocumentChunk]):
        if not chunks:
            return

        self.document_chunks[chunks[0].document_id] = []

        for chunk in chunks:
            self.chunk_index[chunk.chunk_id] = chunk
            self.chunk_map[chunk.chunk_id] = chunk.document_id
            self.document_chunks.setdefault(chunk.document_id, []).append(chunk.chunk_id)

        for left, right in zip(chunks, chunks[1:]):
            self._add_graph_edge(left.chunk_id, right.chunk_id, 0.18)

        for chunk in chunks:
            terms = self._extract_terms(chunk.content)
            code_name = chunk.metadata.get("code_element_name")
            if code_name:
                terms.update(self._extract_terms(str(code_name).replace("_", " ")))

            overlap_counts: Dict[str, int] = {}
            for term in terms:
                for other_chunk_id in self.term_index.get(term, set()):
                    overlap_counts[other_chunk_id] = (
                        overlap_counts.get(other_chunk_id, 0) + 1
                    )

            for other_chunk_id, overlap in overlap_counts.items():
                if overlap >= 2:
                    self._add_graph_edge(
                        chunk.chunk_id,
                        other_chunk_id,
                        min(0.45, 0.12 + overlap * 0.06),
                    )

            for term in terms:
                self.term_index.setdefault(term, set()).add(chunk.chunk_id)

    async def ingest_document(self, document: Document) -> int:
        """Ingest a document into the RAG system."""
        try:
            if document.hash is None:
                document.__post_init__()

            if document.id in self.documents:
                old_doc = self.documents[document.id]
                if old_doc.hash == document.hash:
                    logger.debug(f"Document {document.id} unchanged, skipping")
                    return 0

                self._clear_document_indexes(document.id)
                self.vector_store.delete_document(document.id)

            chunks = self.chunker.chunk_document(document)

            if not chunks:
                logger.warning(f"No chunks created for document {document.id}")
                return 0

            texts = [chunk.content for chunk in chunks]
            embeddings = self.embeddings.embed(texts)

            for chunk, embedding in zip(chunks, embeddings):
                chunk.embedding = embedding

            self.vector_store.add_chunks(chunks, embeddings)

            self.documents[document.id] = document
            self._index_chunk_graph(chunks)

            self.documents_ingested += 1
            self.chunks_created += len(chunks)

            logger.info(f"✅ Ingested document {document.id}: {len(chunks)} chunks")
            return len(chunks)

        except Exception as e:
            logger.error(f"Failed to ingest document {document.id}: {e}")
            raise

    async def ingest_directory(
        self,
        directory: Path,
        file_patterns: Optional[List[str]] = None,
        recursive: bool = True,
    ) -> Dict[str, int]:
        """Ingest all documents from a directory."""
        file_patterns = file_patterns or ["*.py", "*.md", "*.txt", "*.json", "*.yaml"]

        results = {}
        files_to_process = []

        for pattern in file_patterns:
            if recursive:
                files_to_process.extend(directory.rglob(pattern))
            else:
                files_to_process.extend(directory.glob(pattern))

        logger.info(f"Found {len(files_to_process)} files to ingest from {directory}")

        for file_path in files_to_process:
            try:
                doc = await self._load_file_as_document(file_path)
                chunks = await self.ingest_document(doc)
                results[str(file_path)] = chunks
            except Exception as e:
                logger.error(f"Failed to process {file_path}: {e}")
                results[str(file_path)] = -1

        logger.info(
            f"✅ Ingested {len([r for r in results.values() if r > 0])} documents"
        )
        return results

    async def _load_file_as_document(self, file_path: Path) -> Document:
        """Load a file as a document."""
        content = file_path.read_text(encoding="utf-8")

        suffix = file_path.suffix.lower()
        doc_type_map = {
            ".py": DocumentType.PYTHON,
            ".md": DocumentType.MARKDOWN,
            ".json": DocumentType.JSON,
            ".yaml": DocumentType.YAML,
            ".yml": DocumentType.YAML,
            ".txt": DocumentType.TEXT,
        }
        doc_type = doc_type_map.get(suffix, DocumentType.TEXT)

        return Document(
            id=str(file_path.relative_to(file_path.parent.parent)),
            content=content,
            doc_type=doc_type,
            source_path=str(file_path),
            metadata={
                "file_name": file_path.name,
                "file_size": len(content),
                "file_extension": suffix,
            },
        )

    def _expand_with_graph(
        self,
        query: str,
        results: List[RetrievalResult],
        graph_neighbor_limit: int,
    ) -> List[RetrievalResult]:
        if graph_neighbor_limit <= 0 or not results:
            return results

        query_terms = self._extract_terms(query)
        expanded: Dict[str, RetrievalResult] = {
            result.chunk.chunk_id: RetrievalResult(
                chunk=result.chunk,
                score=result.score,
                relevance_reason=result.relevance_reason,
                rank=result.rank,
            )
            for result in results
        }

        for seed in results[: min(3, len(results))]:
            neighbors = sorted(
                self.graph_edges.get(seed.chunk.chunk_id, {}).items(),
                key=lambda item: item[1],
                reverse=True,
            )

            for neighbor_id, edge_weight in neighbors[:graph_neighbor_limit]:
                neighbor_chunk = self.chunk_index.get(neighbor_id) or self.vector_store.get_chunk(
                    neighbor_id
                )
                if neighbor_chunk is None:
                    continue

                overlap = len(query_terms & self._extract_terms(neighbor_chunk.content))
                candidate_score = (seed.score * 0.55) + edge_weight + (overlap * 0.05)
                reason = (
                    "graph-linked via "
                    f"{seed.chunk.metadata.get('source_path', seed.chunk.document_id)}"
                )

                if neighbor_id in expanded:
                    expanded[neighbor_id].score = max(
                        expanded[neighbor_id].score, candidate_score
                    )
                    if not expanded[neighbor_id].relevance_reason:
                        expanded[neighbor_id].relevance_reason = reason
                    elif "graph" not in expanded[neighbor_id].relevance_reason.lower():
                        expanded[neighbor_id].relevance_reason = (
                            f"{expanded[neighbor_id].relevance_reason}; {reason}"
                        )
                    continue

                expanded[neighbor_id] = RetrievalResult(
                    chunk=neighbor_chunk,
                    score=candidate_score,
                    relevance_reason=reason,
                )

        return list(expanded.values())

    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        rerank: bool = True,
        strategy: RetrievalStrategy | str = RetrievalStrategy.AUTO,
        graph_neighbor_limit: int = 2,
    ) -> List[RetrievalResult]:
        """Retrieve relevant chunks for a query."""
        try:
            resolved_strategy = self._normalize_retrieval_strategy(query, strategy)
            query_embedding = self.embeddings.embed([query])[0]

            search_results = self.vector_store.search(
                query_embedding,
                top_k=max(top_k * 2, top_k + graph_neighbor_limit),
                filter_metadata=filters,
            )

            results: List[RetrievalResult] = []
            for i, (chunk_id, distance, metadata) in enumerate(search_results):
                chunk = self.chunk_index.get(chunk_id) or self.vector_store.get_chunk(chunk_id)
                if chunk:
                    score = 1 - distance
                    results.append(
                        RetrievalResult(
                            chunk=chunk,
                            score=score,
                            relevance_reason="vector similarity",
                            rank=i,
                        )
                    )

            if rerank and results:
                results = self._rerank_results(query, results)

            if resolved_strategy == RetrievalStrategy.HYBRID and results:
                self.graph_expansions += 1
                results = self._expand_with_graph(query, results, graph_neighbor_limit)
                if rerank and results:
                    results = self._rerank_results(query, results)

            self.queries_processed += 1
            return results[:top_k]

        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            raise

    def _rerank_results(
        self, query: str, results: List[RetrievalResult]
    ) -> List[RetrievalResult]:
        """Rerank results using simple heuristics."""
        query_terms = self._extract_terms(query)

        for result in results:
            content_terms = self._extract_terms(result.chunk.content)
            overlap = len(query_terms & content_terms)
            boost = 1.0 + (overlap / max(len(query_terms), 1)) * 0.2
            result.score *= boost

        results.sort(key=lambda r: r.score, reverse=True)

        for i, result in enumerate(results):
            result.rank = i

        return results

    async def generate_context(
        self,
        query: str,
        max_tokens: int = 2000,
        top_k: int = 5,
        strategy: RetrievalStrategy | str = RetrievalStrategy.AUTO,
        graph_neighbor_limit: int = 2,
    ) -> RAGContext:
        """Generate augmented context for a query."""
        resolved_strategy = self._normalize_retrieval_strategy(query, strategy)
        results = await self.retrieve(
            query,
            top_k=top_k,
            strategy=resolved_strategy,
            graph_neighbor_limit=graph_neighbor_limit,
        )

        context_parts = []
        total_tokens = 0
        graph_related_chunks = 0

        for result in results:
            chunk_text = result.chunk.content
            chunk_tokens = len(chunk_text) // 4

            if total_tokens + chunk_tokens > max_tokens:
                break

            header = f"[Source: {result.chunk.metadata.get('source_path', 'unknown')}]"
            if result.relevance_reason and "graph" in result.relevance_reason.lower():
                header += " [Related]"
                graph_related_chunks += 1

            context_parts.append(f"{header}\n{chunk_text}")
            total_tokens += chunk_tokens

        context_text = "\n\n---\n\n".join(context_parts)

        return RAGContext(
            query=query,
            retrieved_chunks=results,
            total_tokens=total_tokens,
            context_text=context_text,
            metadata={
                "chunks_used": len(context_parts),
                "chunks_retrieved": len(results),
                "retrieval_strategy": resolved_strategy.value,
                "graph_related_chunks": graph_related_chunks,
                "graph_neighbor_limit": graph_neighbor_limit,
            },
        )

    def get_statistics(self) -> Dict[str, Any]:
        """Get pipeline statistics."""
        relationship_edges = sum(len(neighbors) for neighbors in self.graph_edges.values()) // 2
        return {
            "documents_ingested": self.documents_ingested,
            "chunks_created": self.chunks_created,
            "queries_processed": self.queries_processed,
            "graph_expansions": self.graph_expansions,
            "indexed_chunks": len(self.chunk_index),
            "relationship_edges": relationship_edges,
            "total_chunks_stored": self.vector_store.count(),
            "embeddings_provider": self.embeddings.provider,
            "vector_store_type": (
                "chromadb" if self.vector_store.use_chromadb else "fallback"
            ),
            "retrieval_profiles": self.get_retrieval_profiles(),
        }
