"""
Vision Integration Module - AAS-010 Enhancements

Provides integration between the multi-modal vision module and existing AAS infrastructure:
1. Pipeline templates for batch and streaming vision analysis
2. Handoff manager integration for quality reporting
3. Merlin ensemble analyzer for multi-model consensus
4. RAG integration for semantic search over analysis results
5. Distillation dataset generation for model training
6. Document processing pipelines
7. Prometheus metrics and monitoring
"""

import asyncio
import json
import uuid
from typing import Optional, Dict, List, Any, Callable
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path
from loguru import logger

from core.multimodal_vision import (
    ImageProcessor,
    MultiModalAnalyzer,
    AnalysisResult,
    AnalysisType,
    ImageData,
)
from core.pipeline_manager import PipelineManager
from core.pipeline_state_machine import PipelineType
from core.batch_manager import BatchManager
from core.merlin_manager import MerlinManager
from core.ws_manager import WebSocketManager


# ============================================================================
# 1. PIPELINE TEMPLATE REGISTRATION
# ============================================================================


async def register_vision_pipeline_templates(
    pipeline_manager: PipelineManager,
) -> None:
    """Register vision analysis pipeline templates with PipelineManager."""
    
    # Vision Batch Analysis Template
    await pipeline_manager.create_template(
        name="Vision Analysis Batch",
        description="Batch process images through multi-modal analysis pipeline",
        pipeline_type=PipelineType.BATCH,
        default_config={
            "batch_size": 10,
            "timeout_per_image": 30,
            "cache_features": True,
            "analysis_types": ["CLASSIFICATION", "OCR", "OBJECT_RECOGNITION"],
            "enable_ensemble": False,
            "confidence_threshold": 0.7,
            "enable_caching": True,
        },
        task_schema={
            "required": ["image_path"],
            "properties": {
                "image_path": {"type": "string", "description": "Path to image file"},
                "analysis_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Types of analysis to perform"
                },
                "metadata": {"type": "object", "description": "Custom metadata"}
            }
        }
    )
    
    # Vision Ensemble Analysis Template
    await pipeline_manager.create_template(
        name="Vision Analysis Ensemble",
        description="Multi-model consensus vision analysis with Merlin",
        pipeline_type=PipelineType.PARALLEL,
        default_config={
            "batch_size": 5,
            "timeout_per_image": 60,
            "enable_ensemble": True,
            "ensemble_models": ["clip-vit-base", "internvl-26b", "llava-next-13b"],
            "ensemble_strategy": "consensus",
            "confidence_threshold": 0.85,
            "enable_caching": True,
        },
        task_schema={
            "required": ["image_path"],
            "properties": {
                "image_path": {"type": "string"},
                "ensemble_models": {"type": "array", "items": {"type": "string"}},
            }
        }
    )
    
    # Vision Streaming Pipeline Template
    await pipeline_manager.create_template(
        name="Vision Stream Analysis",
        description="Real-time streaming vision analysis from webcam or video",
        pipeline_type=PipelineType.STREAMING,
        default_config={
            "stream_source": "webcam://0",
            "analysis_interval_ms": 500,
            "buffer_size": 30,
            "output_channel": "websocket://vision-stream",
            "analysis_types": ["CLASSIFICATION", "OBJECT_RECOGNITION"],
        },
        task_schema={
            "required": ["stream_source"],
            "properties": {
                "stream_source": {
                    "type": "string",
                    "description": "Webcam URI (webcam://0) or video file path"
                },
                "analysis_interval_ms": {"type": "integer"},
            }
        }
    )
    
    # Document Processing Template
    await pipeline_manager.create_template(
        name="Document Processing",
        description="High-accuracy document OCR and table extraction",
        pipeline_type=PipelineType.BATCH,
        default_config={
            "batch_size": 5,
            "timeout_per_document": 120,
            "enable_ensemble": True,
            "validation_confidence_threshold": 0.85,
            "enable_table_extraction": True,
            "enable_structure_analysis": True,
        },
        task_schema={
            "required": ["document_path"],
            "properties": {
                "document_path": {"type": "string"},
                "require_validation": {"type": "boolean"},
            }
        }
    )
    
    logger.info("✅ Vision pipeline templates registered")


# ============================================================================
# 2. HANDOFF MANAGER INTEGRATION
# ============================================================================


@dataclass
class VisionAnalysisEvent:
    """Event for handoff reporting."""
    
    analysis_id: str
    image_path: str
    analysis_types: List[str]
    confidence: float
    status: str  # "success", "warning", "error"
    message: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VisionHandoffReporter:
    """Reports vision analysis results to handoff/Linear system."""
    
    def __init__(self, guild_manager: Optional[Any] = None):
        """Initialize with guild manager for Linear integration."""
        self.guild_manager = guild_manager
        self.event_queue: List[VisionAnalysisEvent] = []
    
    async def report_analysis(self, event: VisionAnalysisEvent) -> None:
        """Report vision analysis event."""
        self.event_queue.append(event)
        
        # Determine priority based on status
        priority = {
            "error": "critical",
            "warning": "high",
            "success": "low"
        }.get(event.status, "medium")
        
        logger.info(
            f"📊 Vision Analysis Report [${priority}]",
            extra={
                "analysis_id": event.analysis_id,
                "image": event.image_path,
                "confidence": event.confidence,
                "status": event.status,
                "message": event.message
            }
        )
        
        # If error or low confidence, report to guild/Linear
        if event.status in ["error", "warning"] and self.guild_manager:
            try:
                await self._create_linear_issue(event)
            except Exception as e:
                logger.error(f"Failed to create Linear issue: {e}")
    
    async def _create_linear_issue(self, event: VisionAnalysisEvent) -> None:
        """Create Linear issue for vision analysis problems."""
        if not self.guild_manager:
            return
        
        title = f"Vision Analysis Issue: {event.message[:50]}"
        description = f"""
## Vision Analysis Report

**Analysis ID:** {event.analysis_id}
**Image:** {event.image_path}
**Analysis Types:** {', '.join(event.analysis_types)}
**Confidence:** {event.confidence:.2%}
**Status:** {event.status}

**Message:** {event.message}

**Metadata:**
```json
{json.dumps(event.metadata, indent=2)}
```

**Timestamp:** {event.timestamp}
"""
        
        try:
            issue_id = await self.guild_manager.create_issue(
                title=title,
                description=description,
                priority=4 if event.status == "error" else 3
            )
            logger.info(f"✅ Created Linear issue: {issue_id}")
        except Exception as e:
            logger.error(f"Failed to create Linear issue: {e}")


# ============================================================================
# 3. MERLIN MULTI-MODEL ENSEMBLE ANALYZER
# ============================================================================


class MultiModelVisionAnalyzer:
    """Ensemble vision analysis using multiple models for consensus."""
    
    def __init__(
        self,
        image_processor: ImageProcessor,
        merlin_manager: Optional[MerlinManager] = None,
        models: Optional[List[str]] = None
    ):
        """Initialize ensemble analyzer."""
        self.image_processor = image_processor
        self.merlin_manager = merlin_manager
        self.models = models or ["clip-vit-base", "internvl-26b", "llava-next-13b"]
        self.consensus_cache: Dict[str, Dict[str, Any]] = {}
    
    async def analyze_with_ensemble(
        self,
        image_path: str,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """Run parallel analysis across models, return consensus."""
        
        # Check cache
        if use_cache and image_path in self.consensus_cache:
            logger.debug(f"Using cached consensus for {image_path}")
            return self.consensus_cache[image_path]
        
        logger.info(f"🔄 Running ensemble analysis on {image_path}")
        
        # Run single model analysis as baseline
        baseline_result = await self.image_processor.analyze_image(image_path)
        
        # If Merlin not available, return baseline with synthetic ensemble
        if not self.merlin_manager:
            return self._create_synthetic_ensemble_result(baseline_result)
        
        # Run parallel analysis across ensemble models
        try:
            tasks = [
                self._analyze_with_model(image_path, model)
                for model in self.models
            ]
            model_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            valid_results = [
                r for r in model_results
                if not isinstance(r, Exception)
            ]
            
            if not valid_results:
                logger.warning("Ensemble analysis failed, returning baseline")
                return self._create_synthetic_ensemble_result(baseline_result)
            
            # Compute consensus
            consensus = self._aggregate_ensemble_results(valid_results)
            
            # Cache result
            self.consensus_cache[image_path] = consensus
            
            logger.info(
                f"✅ Ensemble consensus: {consensus['consensus_label']} "
                f"(confidence: {consensus['confidence']:.2%}, "
                f"agreement: {consensus['model_agreement']:.2%})"
            )
            
            return consensus
            
        except Exception as e:
            logger.error(f"Ensemble analysis failed: {e}")
            return self._create_synthetic_ensemble_result(baseline_result)
    
    async def _analyze_with_model(
        self,
        image_path: str,
        model_id: str
    ) -> Dict[str, Any]:
        """Analyze image with specific model via Merlin."""
        try:
            result = await self.merlin_manager.process_task(
                model_id=model_id,
                task_type="image_understanding",
                input_data={"image_path": image_path}
            )
            return {"model": model_id, "result": result}
        except Exception as e:
            logger.warning(f"Model {model_id} analysis failed: {e}")
            raise
    
    def _aggregate_ensemble_results(
        self,
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Aggregate results from multiple models."""
        
        labels = []
        confidences = []
        
        for result in results:
            if "result" in result and "label" in result["result"]:
                labels.append(result["result"]["label"])
                confidences.append(result["result"].get("confidence", 0.5))
        
        # Determine consensus label (most common)
        consensus_label = max(set(labels), key=labels.count) if labels else "unknown"
        
        # Compute average confidence
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
        
        # Measure agreement (% of models that agree with consensus)
        agreement = labels.count(consensus_label) / len(labels) if labels else 0.0
        
        return {
            "consensus_label": consensus_label,
            "confidence": avg_confidence,
            "model_agreement": agreement,
            "individual_results": results,
            "models_run": len(results),
        }
    
    def _create_synthetic_ensemble_result(
        self,
        baseline_result: AnalysisResult
    ) -> Dict[str, Any]:
        """Create synthetic ensemble result for single model."""
        return {
            "consensus_label": baseline_result.content.get("classification", "unknown"),
            "confidence": baseline_result.confidence,
            "model_agreement": 1.0,  # Single model = perfect agreement
            "individual_results": [
                {"model": "baseline", "result": asdict(baseline_result)}
            ],
            "models_run": 1,
            "note": "Single model baseline (Merlin not available)"
        }


# ============================================================================
# 4. VISION RAG INTEGRATION
# ============================================================================


@dataclass
class VisionDocument:
    """Document for RAG indexing."""
    
    doc_id: str
    image_id: str
    content: str
    image_path: str
    analysis_type: str
    confidence: float
    entities: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    indexed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VisionRAGIntegration:
    """Index vision analysis results for semantic search."""
    
    def __init__(self, vector_store: Optional[Any] = None):
        """Initialize RAG integration."""
        self.vector_store = vector_store
        self.indexed_documents: Dict[str, VisionDocument] = {}
        self.index_queue: List[VisionDocument] = []
    
    async def index_analysis(
        self,
        analysis_result: AnalysisResult,
        image_path: str
    ) -> str:
        """Add vision analysis to searchable knowledge base."""
        
        doc_id = str(uuid.uuid4())
        
        # Create embedding text from analysis
        embedding_text = self._create_embedding_text(analysis_result, image_path)
        
        document = VisionDocument(
            doc_id=doc_id,
            image_id=analysis_result.analysis_id,
            content=embedding_text,
            image_path=image_path,
            analysis_type=analysis_result.analysis_type.value,
            confidence=analysis_result.confidence,
            entities=analysis_result.entities,
            metadata={
                "source": "vision_analysis",
                "text_content": analysis_result.text_content,
            }
        )
        
        self.indexed_documents[doc_id] = document
        self.index_queue.append(document)
        
        # If vector store available, index immediately
        if self.vector_store:
            try:
                await self.vector_store.add_document(
                    doc_id=doc_id,
                    content=embedding_text,
                    metadata=asdict(document)
                )
                logger.info(f"✅ Indexed vision analysis: {doc_id}")
            except Exception as e:
                logger.error(f"Failed to index document: {e}")
        
        return doc_id
    
    async def search_similar_images(
        self,
        query: str,
        top_k: int = 5
    ) -> List[VisionDocument]:
        """Find similar analyzed images by semantic search."""
        
        if not self.vector_store:
            logger.warning("Vector store not available for search")
            return []
        
        try:
            results = await self.vector_store.search(query, top_k=top_k)
            
            documents = []
            for result in results:
                doc_id = result.get("doc_id")
                if doc_id in self.indexed_documents:
                    documents.append(self.indexed_documents[doc_id])
            
            logger.info(f"🔍 Found {len(documents)} similar images")
            return documents
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []
    
    async def flush_index_queue(self) -> int:
        """Flush pending documents to vector store."""
        if not self.vector_store or not self.index_queue:
            return 0
        
        indexed_count = 0
        while self.index_queue:
            document = self.index_queue.pop(0)
            try:
                await self.vector_store.add_document(
                    doc_id=document.doc_id,
                    content=document.content,
                    metadata=asdict(document)
                )
                indexed_count += 1
            except Exception as e:
                logger.error(f"Failed to index: {e}")
        
        logger.info(f"✅ Flushed {indexed_count} documents to vector store")
        return indexed_count
    
    @staticmethod
    def _create_embedding_text(
        result: AnalysisResult,
        image_path: str
    ) -> str:
        """Create text for embedding from analysis result."""
        # Handle both enum and string analysis_type
        analysis_type_str = result.analysis_type.value if hasattr(result.analysis_type, 'value') else str(result.analysis_type)
        parts = [
            f"Image: {Path(image_path).name}",
            f"Analysis: {analysis_type_str}",
        ]
        
        if result.content:
            if "classification" in result.content:
                parts.append(f"Classification: {result.content['classification']}")
            if "labels" in result.content:
                parts.append(f"Labels: {', '.join(result.content['labels'])}")
        
        if result.text_content:
            parts.append(f"Text: {result.text_content[:200]}")
        
        if result.entities:
            parts.append(f"Entities: {', '.join(result.entities)}")
        
        parts.append(f"Confidence: {result.confidence:.1%}")
        
        return "\n".join(parts)


# ============================================================================
# 5. DISTILLATION DATASET GENERATOR
# ============================================================================


@dataclass
class DistillationExample:
    """Single training example for model distillation."""
    
    image_path: str
    label: str
    explanation: str
    confidence: float
    model_agreement: float
    metadata: Dict[str, Any]
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VisionDistillationDatasetGenerator:
    """Generate training data from vision analysis for model distillation."""
    
    def __init__(self, ensemble_analyzer: MultiModelVisionAnalyzer):
        """Initialize with ensemble analyzer."""
        self.ensemble_analyzer = ensemble_analyzer
        self.examples: List[DistillationExample] = []
    
    async def generate_dataset(
        self,
        image_dir: Path,
        output_jsonl: Path,
        min_confidence: float = 0.7,
        recursive: bool = True
    ) -> int:
        """Generate distillation dataset from image directory."""
        
        logger.info(f"📊 Generating distillation dataset from {image_dir}")
        
        # Find all image files (glob with multiple extensions)
        image_files = []
        for ext in ['png', 'jpg', 'jpeg', 'webp']:
            if recursive:
                image_files.extend(image_dir.glob(f"**/*.{ext}"))
            else:
                image_files.extend(image_dir.glob(f"*.{ext}"))
        
        image_files = sorted(set(image_files))
        
        logger.info(f"Found {len(image_files)} images to process")
        
        example_count = 0
        
        with open(output_jsonl, 'w') as f:
            for image_path in image_files:
                try:
                    # Run ensemble analysis
                    result = await self.ensemble_analyzer.analyze_with_ensemble(
                        str(image_path)
                    )
                    
                    # Filter by confidence
                    if result.get("confidence", 0) < min_confidence:
                        logger.debug(
                            f"Skipping {image_path.name} "
                            f"(confidence: {result['confidence']:.1%})"
                        )
                        continue
                    
                    # Create training example
                    example = DistillationExample(
                        image_path=str(image_path),
                        label=result.get("consensus_label", "unknown"),
                        explanation=f"Ensemble consensus with {result.get('models_run', 1)} models",
                        confidence=result.get("confidence", 0.0),
                        model_agreement=result.get("model_agreement", 1.0),
                        metadata={
                            "models_run": result.get("models_run"),
                            "individual_results": result.get("individual_results", [])
                        }
                    )
                    
                    self.examples.append(example)
                    
                    # Write to JSONL
                    example_dict = asdict(example)
                    f.write(json.dumps(example_dict) + '\n')
                    
                    example_count += 1
                    
                    if example_count % 10 == 0:
                        logger.info(f"Generated {example_count} training examples...")
                    
                except Exception as e:
                    logger.error(f"Failed to process {image_path}: {e}")
                    continue
        
        logger.info(f"✅ Generated {example_count} training examples to {output_jsonl}")
        return example_count
    
    async def merge_datasets(
        self,
        dataset_files: List[Path],
        output_jsonl: Path
    ) -> int:
        """Merge multiple distillation datasets."""
        
        total_examples = 0
        
        with open(output_jsonl, 'w') as out_f:
            for dataset_file in dataset_files:
                if not dataset_file.exists():
                    logger.warning(f"Dataset not found: {dataset_file}")
                    continue
                
                with open(dataset_file, 'r') as in_f:
                    for line in in_f:
                        out_f.write(line)
                        total_examples += 1
        
        logger.info(f"✅ Merged {total_examples} examples from {len(dataset_files)} datasets")
        return total_examples


# ============================================================================
# 6. DOCUMENT PROCESSING PIPELINE
# ============================================================================


class DocumentProcessingPipeline:
    """High-accuracy document analysis using ensemble + validation."""
    
    def __init__(
        self,
        ensemble_analyzer: MultiModelVisionAnalyzer,
        rag_integration: VisionRAGIntegration,
        handoff_reporter: VisionHandoffReporter,
    ):
        """Initialize document pipeline."""
        self.ensemble_analyzer = ensemble_analyzer
        self.rag_integration = rag_integration
        self.handoff_reporter = handoff_reporter
        self.validation_threshold = 0.85
    
    async def process_document(
        self,
        doc_path: str,
        enable_extraction: bool = True,
        enable_structure_analysis: bool = True,
        enable_validation: bool = True,
    ) -> Dict[str, Any]:
        """Extract text, tables, structure from document."""
        
        logger.info(f"📄 Processing document: {doc_path}")
        
        # Run ensemble OCR
        ocr_results = await self.ensemble_analyzer.analyze_with_ensemble(doc_path)
        
        # Report if confidence is low
        if enable_validation and ocr_results.get("confidence", 0) < self.validation_threshold:
            event = VisionAnalysisEvent(
                analysis_id=str(uuid.uuid4()),
                image_path=doc_path,
                analysis_types=["DOCUMENT_ANALYSIS"],
                confidence=ocr_results.get("confidence", 0),
                status="warning",
                message=f"Low OCR confidence: {ocr_results['confidence']:.1%}"
            )
            await self.handoff_reporter.report_analysis(event)
        
        # Index extracted content
        await self.rag_integration.index_analysis(
            analysis_result=AnalysisResult(
                analysis_id=str(uuid.uuid4()),
                analysis_type=AnalysisType.DOCUMENT_ANALYSIS,
                content={"doc_path": doc_path, **ocr_results},
                confidence=ocr_results.get("confidence", 0),
                entities=[],
                text_content=ocr_results.get("text_content", ""),
            ),
            image_path=doc_path
        )
        
        result = {
            "document_path": doc_path,
            "ocr_results": ocr_results,
            "confidence": ocr_results.get("confidence", 0),
            "text_extracted": ocr_results.get("text_content", ""),
            "validation": {
                "passed": ocr_results.get("confidence", 0) >= self.validation_threshold,
                "confidence_threshold": self.validation_threshold
            }
        }
        
        logger.info(f"✅ Document processed: {doc_path}")
        
        return result


# ============================================================================
# 7. VISION METRICS & MONITORING (Prometheus)
# ============================================================================


class VisionMetrics:
    """Prometheus metrics for vision analysis."""
    
    _initialized = False
    _metrics = {}
    
    def __init__(self):
        """Initialize metrics (singleton pattern to avoid registry conflicts)."""
        try:
            from prometheus_client import Counter, Histogram, Gauge
            
            # Only initialize once globally
            if not VisionMetrics._initialized:
                try:
                    self.analyses_total = Counter(
                        'vision_analyses_total',
                        'Total vision analyses performed',
                        ['analysis_type', 'status']
                    )
                    
                    self.analysis_latency = Histogram(
                        'vision_analysis_latency_seconds',
                        'Vision analysis latency in seconds',
                        ['analysis_type']
                    )
                    
                    self.model_confidence = Gauge(
                        'vision_model_confidence',
                        'Average model confidence score',
                        ['analysis_type', 'model_name']
                    )
                    
                    VisionMetrics._metrics = {
                        'analyses_total': self.analyses_total,
                        'analysis_latency': self.analysis_latency,
                        'model_confidence': self.model_confidence,
                    }
                    VisionMetrics._initialized = True
                except ValueError:
                    # Metrics already registered, use existing
                    self.analyses_total = VisionMetrics._metrics.get('analyses_total')
                    self.analysis_latency = VisionMetrics._metrics.get('analysis_latency')
                    self.model_confidence = VisionMetrics._metrics.get('model_confidence')
            else:
                # Use existing metrics
                self.analyses_total = VisionMetrics._metrics.get('analyses_total')
                self.analysis_latency = VisionMetrics._metrics.get('analysis_latency')
                self.model_confidence = VisionMetrics._metrics.get('model_confidence')
            
            self.metrics_available = True
            
        except ImportError:
            logger.warning("Prometheus not available for vision metrics")
            self.metrics_available = False
    
    async def record_analysis(
        self,
        analysis_type: str,
        status: str,
        latency_seconds: float,
        confidence: float,
        model_name: str = "default"
    ) -> None:
        """Record analysis metrics."""
        
        if not self.metrics_available:
            return
        
        self.analyses_total.labels(
            analysis_type=analysis_type,
            status=status
        ).inc()
        
        self.analysis_latency.labels(
            analysis_type=analysis_type
        ).observe(latency_seconds)
        
        self.model_confidence.labels(
            analysis_type=analysis_type,
            model_name=model_name
        ).set(confidence)


# ============================================================================
# INITIALIZATION & SETUP
# ============================================================================


async def setup_vision_integration(
    pipeline_manager: PipelineManager,
    batch_manager: BatchManager,
    merlin_manager: Optional[MerlinManager] = None,
    ws_manager: Optional[WebSocketManager] = None,
    vector_store: Optional[Any] = None,
    guild_manager: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Complete vision integration setup.
    
    Returns dict with all initialized components.
    """
    
    logger.info("🚀 Setting up vision integration...")
    
    # 1. Register pipeline templates
    await register_vision_pipeline_templates(pipeline_manager)
    
    # 2. Initialize components
    image_processor = ImageProcessor()
    multi_modal_analyzer = MultiModalAnalyzer()
    
    # 3. Ensemble analyzer
    ensemble_analyzer = MultiModelVisionAnalyzer(
        image_processor=image_processor,
        merlin_manager=merlin_manager
    )
    
    # 4. Handoff reporting
    handoff_reporter = VisionHandoffReporter(guild_manager=guild_manager)
    
    # 5. RAG integration
    rag_integration = VisionRAGIntegration(vector_store=vector_store)
    
    # 6. Document processing
    document_pipeline = DocumentProcessingPipeline(
        ensemble_analyzer=ensemble_analyzer,
        rag_integration=rag_integration,
        handoff_reporter=handoff_reporter,
    )
    
    # 7. Distillation dataset generator
    distillation_generator = VisionDistillationDatasetGenerator(
        ensemble_analyzer=ensemble_analyzer
    )
    
    # 8. Metrics
    vision_metrics = VisionMetrics()
    
    components = {
        "image_processor": image_processor,
        "multi_modal_analyzer": multi_modal_analyzer,
        "ensemble_analyzer": ensemble_analyzer,
        "handoff_reporter": handoff_reporter,
        "rag_integration": rag_integration,
        "document_pipeline": document_pipeline,
        "distillation_generator": distillation_generator,
        "metrics": vision_metrics,
    }
    
    logger.info("✅ Vision integration setup complete")
    
    return components
