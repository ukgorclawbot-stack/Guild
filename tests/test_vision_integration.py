"""
Integration Tests for Vision Module Enhancements (AAS-010)

Comprehensive test suite covering:
1. Pipeline template registration
2. Handoff manager integration
3. Merlin ensemble analysis
4. RAG integration
5. Document processing
6. Distillation dataset generation
7. Metrics and monitoring
"""

import pytest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
import tempfile
import json

from core.multimodal_vision import (
    ImageProcessor,
    MultiModalAnalyzer,
    AnalysisResult,
    AnalysisType,
    ImageFormat,
)
from core.vision_integration import (
    register_vision_pipeline_templates,
    VisionAnalysisEvent,
    VisionHandoffReporter,
    MultiModelVisionAnalyzer,
    VisionRAGIntegration,
    VisionDocument,
    VisionDistillationDatasetGenerator,
    DocumentProcessingPipeline,
    VisionMetrics,
    setup_vision_integration,
)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def pipeline_manager_mock():
    """Mock PipelineManager."""
    mock = AsyncMock()
    mock.create_template = AsyncMock()
    return mock


@pytest.fixture
def merlin_manager_mock():
    """Mock MerlinManager."""
    mock = AsyncMock()
    mock.process_task = AsyncMock(return_value={
        "label": "test_label",
        "confidence": 0.95
    })
    return mock


@pytest.fixture
def image_processor():
    """Real ImageProcessor instance."""
    return ImageProcessor()


@pytest.fixture
def multi_modal_analyzer():
    """Real MultiModalAnalyzer instance."""
    return MultiModalAnalyzer()


@pytest.fixture
def guild_manager_mock():
    """Mock GuildManager."""
    mock = AsyncMock()
    mock.create_issue = AsyncMock(return_value="ISSUE-123")
    return mock


@pytest.fixture
def vector_store_mock():
    """Mock VectorStore."""
    mock = AsyncMock()
    mock.add_document = AsyncMock()
    mock.search = AsyncMock(return_value=[
        {"doc_id": "doc1", "similarity": 0.95}
    ])
    return mock


# ============================================================================
# TEST SUITE 1: PIPELINE TEMPLATES
# ============================================================================


class TestVisionPipelineTemplates:
    """Test vision pipeline template registration."""
    
    @pytest.mark.asyncio
    async def test_register_vision_templates(self, pipeline_manager_mock):
        """Test that all vision templates are registered."""
        await register_vision_pipeline_templates(pipeline_manager_mock)
        
        # Should create 4 templates
        assert pipeline_manager_mock.create_template.call_count == 4
        
        # Verify template names
        call_args = [call[1]['name'] for call in pipeline_manager_mock.create_template.call_args_list]
        assert "Vision Analysis Batch" in call_args
        assert "Vision Analysis Ensemble" in call_args
        assert "Vision Stream Analysis" in call_args
        assert "Document Processing" in call_args
    
    @pytest.mark.asyncio
    async def test_batch_template_config(self, pipeline_manager_mock):
        """Test batch template has correct configuration."""
        await register_vision_pipeline_templates(pipeline_manager_mock)
        
        # Extract batch template call
        batch_calls = [
            call for call in pipeline_manager_mock.create_template.call_args_list
            if call[1]['name'] == "Vision Analysis Batch"
        ]
        
        assert len(batch_calls) == 1
        config = batch_calls[0][1]['default_config']
        assert config['batch_size'] == 10
        assert config['cache_features'] is True
        assert 'CLASSIFICATION' in config['analysis_types']


# ============================================================================
# TEST SUITE 2: HANDOFF REPORTING
# ============================================================================


class TestVisionHandoffReporter:
    """Test vision analysis handoff reporting."""
    
    @pytest.mark.asyncio
    async def test_report_analysis_success(self, guild_manager_mock):
        """Test reporting successful analysis."""
        reporter = VisionHandoffReporter(guild_manager=guild_manager_mock)
        
        event = VisionAnalysisEvent(
            analysis_id="test-001",
            image_path="/path/to/image.png",
            analysis_types=["CLASSIFICATION"],
            confidence=0.95,
            status="success",
            message="Analysis completed"
        )
        
        await reporter.report_analysis(event)
        
        assert len(reporter.event_queue) == 1
        assert reporter.event_queue[0].analysis_id == "test-001"
    
    @pytest.mark.asyncio
    async def test_report_analysis_creates_linear_issue(self, guild_manager_mock):
        """Test that low confidence triggers Linear issue creation."""
        reporter = VisionHandoffReporter(guild_manager=guild_manager_mock)
        
        event = VisionAnalysisEvent(
            analysis_id="test-002",
            image_path="/path/to/image.png",
            analysis_types=["OCR"],
            confidence=0.45,  # Low confidence
            status="warning",
            message="Low confidence OCR"
        )
        
        await reporter.report_analysis(event)
        
        # Should attempt to create Linear issue
        guild_manager_mock.create_issue.assert_called_once()
        call_args = guild_manager_mock.create_issue.call_args
        assert "Low confidence" in call_args[1]['title']


# ============================================================================
# TEST SUITE 3: ENSEMBLE ANALYZER
# ============================================================================


class TestMultiModelVisionAnalyzer:
    """Test multi-model ensemble analysis."""
    
    @pytest.mark.asyncio
    async def test_ensemble_analysis_without_merlin(self, image_processor):
        """Test ensemble analysis without Merlin (fallback mode)."""
        analyzer = MultiModelVisionAnalyzer(
            image_processor=image_processor,
            merlin_manager=None
        )
        
        # Create mock result
        with patch.object(
            image_processor,
            'analyze_image',
            new_callable=AsyncMock
        ) as mock_analyze:
            mock_analyze.return_value = AnalysisResult(
                analysis_id="test-001",
                analysis_type=AnalysisType.CLASSIFICATION,
                content={"classification": "cat"},
                confidence=0.92,
                entities=["animal"],
                text_content=""
            )
            
            result = await analyzer.analyze_with_ensemble("/path/to/image.png")
            
            assert result['consensus_label'] == "cat"
            assert result['confidence'] == 0.92
            assert result['model_agreement'] == 1.0
            assert result['models_run'] == 1
    
    @pytest.mark.asyncio
    async def test_ensemble_caching(self, image_processor, merlin_manager_mock):
        """Test that ensemble results are cached."""
        analyzer = MultiModelVisionAnalyzer(
            image_processor=image_processor,
            merlin_manager=merlin_manager_mock,
            models=["model1", "model2"]
        )
        
        with patch.object(
            image_processor,
            'analyze_image',
            new_callable=AsyncMock
        ) as mock_analyze:
            mock_analyze.return_value = AnalysisResult(
                analysis_id="test-001",
                analysis_type=AnalysisType.CLASSIFICATION,
                content={"classification": "dog"},
                confidence=0.88,
                entities=["animal"],
                text_content=""
            )
            
            # First call
            result1 = await analyzer.analyze_with_ensemble("/path/to/image.png", use_cache=True)
            
            # Second call (should use cache)
            result2 = await analyzer.analyze_with_ensemble("/path/to/image.png", use_cache=True)
            
            # Results should be identical
            assert result1 == result2
            
            # Image processor should only be called once
            assert mock_analyze.call_count == 1


# ============================================================================
# TEST SUITE 4: RAG INTEGRATION
# ============================================================================


class TestVisionRAGIntegration:
    """Test vision RAG integration."""
    
    @pytest.mark.asyncio
    async def test_index_analysis(self, vector_store_mock):
        """Test indexing vision analysis."""
        rag = VisionRAGIntegration(vector_store=vector_store_mock)
        
        result = AnalysisResult(
            analysis_id="test-001",
            analysis_type=AnalysisType.CLASSIFICATION,
            content={"classification": "landscape", "labels": ["mountain", "forest"]},
            confidence=0.91,
            entities=["mountain", "forest"],
            text_content="A scenic mountain landscape"
        )
        
        doc_id = await rag.index_analysis(result, "/path/to/image.png")
        
        assert doc_id is not None
        assert doc_id in rag.indexed_documents
        vector_store_mock.add_document.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_search_similar_images(self, vector_store_mock):
        """Test searching for similar images."""
        rag = VisionRAGIntegration(vector_store=vector_store_mock)
        
        # Add a document to index
        result = AnalysisResult(
            analysis_id="test-001",
            analysis_type=AnalysisType.CLASSIFICATION,
            content={"classification": "landscape"},
            confidence=0.91,
            entities=["mountain"],
            text_content="A scenic mountain landscape"
        )
        
        doc_id = await rag.index_analysis(result, "/path/to/image.png")
        
        # Search
        results = await rag.search_similar_images("mountain landscape", top_k=5)
        
        vector_store_mock.search.assert_called_once_with("mountain landscape", top_k=5)
    
    @pytest.mark.asyncio
    async def test_flush_index_queue(self, vector_store_mock):
        """Test flushing pending documents to vector store."""
        rag = VisionRAGIntegration(vector_store=vector_store_mock)
        
        # Add multiple documents
        for i in range(3):
            result = AnalysisResult(
                analysis_id=f"test-{i:03d}",
                analysis_type=AnalysisType.CLASSIFICATION,
                content={"classification": f"class_{i}"},
                confidence=0.9,
                entities=[],
                text_content=""
            )
            await rag.index_analysis(result, f"/path/to/image_{i}.png")
        
        # Flush queue
        flushed = await rag.flush_index_queue()
        
        assert flushed == 3
        assert vector_store_mock.add_document.call_count >= 3


# ============================================================================
# TEST SUITE 5: DOCUMENT PROCESSING
# ============================================================================


class TestDocumentProcessingPipeline:
    """Test document processing pipeline."""
    
    @pytest.mark.asyncio
    async def test_process_document(
        self,
        image_processor,
        merlin_manager_mock,
        vector_store_mock,
        guild_manager_mock
    ):
        """Test document processing pipeline."""
        ensemble = MultiModelVisionAnalyzer(
            image_processor=image_processor,
            merlin_manager=merlin_manager_mock
        )
        rag = VisionRAGIntegration(vector_store=vector_store_mock)
        reporter = VisionHandoffReporter(guild_manager=guild_manager_mock)
        
        pipeline = DocumentProcessingPipeline(
            ensemble_analyzer=ensemble,
            rag_integration=rag,
            handoff_reporter=reporter
        )
        
        with patch.object(
            ensemble,
            'analyze_with_ensemble',
            new_callable=AsyncMock
        ) as mock_analyze:
            mock_analyze.return_value = {
                "consensus_label": "document",
                "confidence": 0.92,
                "text_content": "Extracted document text",
                "model_agreement": 0.95
            }
            
            result = await pipeline.process_document(
                "/path/to/document.pdf",
                enable_validation=True
            )
            
            assert result['confidence'] == 0.92
            assert "Extracted document text" in result['text_extracted']


# ============================================================================
# TEST SUITE 6: DISTILLATION DATASET
# ============================================================================


class TestVisionDistillationDatasetGenerator:
    """Test distillation dataset generation."""
    
    @pytest.mark.asyncio
    async def test_generate_dataset(self, image_processor, merlin_manager_mock):
        """Test generating distillation dataset."""
        ensemble = MultiModelVisionAnalyzer(
            image_processor=image_processor,
            merlin_manager=merlin_manager_mock
        )
        generator = VisionDistillationDatasetGenerator(ensemble_analyzer=ensemble)
        
        # Create temporary directory with test images
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            output_file = tmpdir_path / "dataset.jsonl"
            
            # Create mock image files
            for i in range(3):
                img_path = tmpdir_path / f"test_{i}.png"
                img_path.touch()
            
            # Mock the analyze_with_ensemble method
            with patch.object(
                generator.ensemble_analyzer,
                'analyze_with_ensemble',
                new_callable=AsyncMock
            ) as mock_analyze:
                mock_analyze.return_value = {
                    "consensus_label": "test_class",
                    "confidence": 0.90,
                    "model_agreement": 0.95,
                    "models_run": 3
                }
                
                count = await generator.generate_dataset(
                    tmpdir_path,
                    output_file,
                    min_confidence=0.85,
                    recursive=False
                )
                
                # Should generate dataset
                assert count == 3
                assert output_file.exists()
                
                # Verify JSONL format
                with open(output_file) as f:
                    lines = f.readlines()
                    assert len(lines) == 3
                    
                    example = json.loads(lines[0])
                    assert example['label'] == "test_class"
                    assert example['confidence'] == 0.90


# ============================================================================
# TEST SUITE 7: METRICS
# ============================================================================


class TestVisionMetrics:
    """Test vision metrics."""
    
    def test_metrics_initialization(self):
        """Test metrics initialization."""
        # Reset singleton state
        VisionMetrics._initialized = False
        VisionMetrics._metrics = {}
        
        metrics = VisionMetrics()
        
        # Should initialize without errors
        assert metrics.metrics_available is not None
    
    @pytest.mark.asyncio
    async def test_record_analysis(self):
        """Test recording analysis metrics."""
        metrics = VisionMetrics()
        
        # Record metric
        await metrics.record_analysis(
            analysis_type="CLASSIFICATION",
            status="success",
            latency_seconds=0.5,
            confidence=0.92,
            model_name="test_model"
        )
        
        # Test passes if no exception raised


# ============================================================================
# TEST SUITE 8: FULL INTEGRATION
# ============================================================================


class TestFullVisionIntegration:
    """Test complete vision integration setup."""
    
    @pytest.mark.asyncio
    async def test_setup_vision_integration(
        self,
        pipeline_manager_mock,
        merlin_manager_mock
    ):
        """Test complete vision integration setup."""
        components = await setup_vision_integration(
            pipeline_manager=pipeline_manager_mock,
            batch_manager=AsyncMock(),
            merlin_manager=merlin_manager_mock
        )
        
        # Verify all components initialized
        assert 'image_processor' in components
        assert 'multi_modal_analyzer' in components
        assert 'ensemble_analyzer' in components
        assert 'handoff_reporter' in components
        assert 'rag_integration' in components
        assert 'document_pipeline' in components
        assert 'distillation_generator' in components
        assert 'metrics' in components


# ============================================================================
# RUN TESTS
# ============================================================================


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
