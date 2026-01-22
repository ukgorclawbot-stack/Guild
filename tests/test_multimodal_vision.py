"""
Tests for Multi-Modal Vision Research (AAS-010).

Covers image processing, analysis, cross-modal fusion,
and integration with agent workflows.
"""

import pytest
from typing import Dict, Any
from datetime import datetime
import asyncio

from core.multimodal_vision import (
    ImageData, AnalysisResult, ImageProcessor, MultiModalAnalyzer,
    ImageFormat, AnalysisType
)


class TestImageFormat:
    """Test ImageFormat enum."""
    
    def test_image_formats_defined(self):
        """All required image formats are defined."""
        formats = [f.value for f in ImageFormat]
        assert "png" in formats
        assert "jpeg" in formats
        assert "webp" in formats
        assert "gif" in formats
        assert "bmp" in formats


class TestAnalysisType:
    """Test AnalysisType enum."""
    
    def test_analysis_types_defined(self):
        """All required analysis types are defined."""
        types = [t.value for t in AnalysisType]
        assert "classification" in types
        assert "detection" in types
        assert "ocr" in types
        assert "document_analysis" in types
        assert "scene_understanding" in types


class TestImageData:
    """Test ImageData structure."""
    
    def test_image_data_initialization(self):
        """ImageData initializes with required fields."""
        content = b"fake_image_content"
        image = ImageData(
            content=content,
            format=ImageFormat.PNG,
            source="test.png"
        )
        
        assert image.content == content
        assert image.format == ImageFormat.PNG
        assert image.source == "test.png"
        assert image.width is None
        assert image.height is None
    
    def test_image_data_with_dimensions(self):
        """ImageData can store dimensions."""
        image = ImageData(
            content=b"content",
            format=ImageFormat.JPEG,
            source="photo.jpg",
            width=1920,
            height=1080
        )
        
        assert image.width == 1920
        assert image.height == 1080
    
    def test_image_data_to_base64(self):
        """ImageData can convert to base64."""
        content = b"test_content"
        image = ImageData(
            content=content,
            format=ImageFormat.PNG,
            source="test.png"
        )
        
        base64_str = image.to_base64()
        assert isinstance(base64_str, str)
        assert len(base64_str) > 0
    
    def test_image_data_from_base64(self):
        """ImageData can be created from base64."""
        import base64
        content_bytes = b"test_content"
        base64_str = base64.b64encode(content_bytes).decode('utf-8')
        
        image = ImageData(
            content=base64_str,
            format=ImageFormat.PNG,
            source="base64"
        )
        
        assert image.to_base64() == base64_str
    
    def test_image_data_metadata(self):
        """ImageData can store metadata."""
        image = ImageData(
            content=b"content",
            format=ImageFormat.JPEG,
            source="photo.jpg",
            metadata={"camera": "test_camera", "iso": 400}
        )
        
        assert image.metadata["camera"] == "test_camera"
        assert image.metadata["iso"] == 400


class TestAnalysisResult:
    """Test AnalysisResult structure."""
    
    def test_analysis_result_initialization(self):
        """AnalysisResult initializes with defaults."""
        result = AnalysisResult()
        
        assert result.analysis_id
        assert result.analysis_type == AnalysisType.CLASSIFICATION
        assert result.confidence == 0.0
        assert result.entities == []
        assert result.timestamp
    
    def test_analysis_result_with_content(self):
        """AnalysisResult can store analysis content."""
        result = AnalysisResult(
            analysis_type=AnalysisType.OCR,
            content={"extracted_text": "Hello World"},
            confidence=0.95,
            text_content="Hello World"
        )
        
        assert result.content["extracted_text"] == "Hello World"
        assert result.confidence == 0.95
        assert result.text_content == "Hello World"
    
    def test_analysis_result_to_dict(self):
        """AnalysisResult can be converted to dict."""
        result = AnalysisResult(
            analysis_type=AnalysisType.CLASSIFICATION,
            content={"category": "photo"},
            confidence=0.85,
            entities=["photo", "outdoor"]
        )
        
        result_dict = result.to_dict()
        
        assert "analysis_id" in result_dict
        assert result_dict["analysis_type"] == "classification"
        assert result_dict["confidence"] == 0.85
        assert "photo" in result_dict["entities"]
    
    def test_analysis_result_processing_time(self):
        """AnalysisResult tracks processing time."""
        result = AnalysisResult(processing_time_ms=125.5)
        assert result.processing_time_ms == 125.5


class TestImageProcessor:
    """Test ImageProcessor."""
    
    def test_processor_initialization(self):
        """ImageProcessor initializes correctly."""
        processor = ImageProcessor()
        
        assert processor.cache_enabled is True
        assert processor.processed_count == 0
        assert len(processor.analysis_cache) == 0
    
    def test_processor_without_cache(self):
        """ImageProcessor can be initialized without cache."""
        processor = ImageProcessor(cache_enabled=False)
        assert processor.cache_enabled is False
    
    @pytest.mark.asyncio
    async def test_analyze_image_classification(self):
        """ImageProcessor can classify images."""
        processor = ImageProcessor()
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="test.jpg"
        )
        
        results = await processor.analyze_image(
            image,
            [AnalysisType.CLASSIFICATION]
        )
        
        assert AnalysisType.CLASSIFICATION.value in results
        result = results[AnalysisType.CLASSIFICATION.value]
        assert isinstance(result, AnalysisResult)
        assert result.analysis_type == AnalysisType.CLASSIFICATION
    
    @pytest.mark.asyncio
    async def test_analyze_image_multiple_types(self):
        """ImageProcessor can perform multiple analyses."""
        processor = ImageProcessor()
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="test.jpg"
        )
        
        results = await processor.analyze_image(
            image,
            [
                AnalysisType.CLASSIFICATION,
                AnalysisType.OBJECT_RECOGNITION
            ]
        )
        
        assert len(results) == 2
        assert AnalysisType.CLASSIFICATION.value in results
        assert AnalysisType.OBJECT_RECOGNITION.value in results
    
    @pytest.mark.asyncio
    async def test_analyze_image_caching(self):
        """ImageProcessor caches analysis results."""
        processor = ImageProcessor(cache_enabled=True)
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="test.jpg"
        )
        
        # First analysis
        results1 = await processor.analyze_image(
            image,
            [AnalysisType.CLASSIFICATION]
        )
        cache_size_1 = len(processor.analysis_cache)
        
        # Second analysis (should use cache)
        results2 = await processor.analyze_image(
            image,
            [AnalysisType.CLASSIFICATION]
        )
        cache_size_2 = len(processor.analysis_cache)
        
        assert cache_size_1 == cache_size_2
        assert results1 == results2
    
    @pytest.mark.asyncio
    async def test_extract_text_functionality(self):
        """ImageProcessor can perform OCR (if available)."""
        processor = ImageProcessor(enable_ocr=True)
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.PNG,
            source="document.png"
        )
        
        result = await processor._extract_text(
            image,
            AnalysisResult(analysis_type=AnalysisType.OCR)
        )
        
        assert result.analysis_type == AnalysisType.OCR
        # OCR may not work without actual image, but should not crash
        assert isinstance(result.to_dict(), dict)


class TestMultiModalAnalyzer:
    """Test MultiModalAnalyzer."""
    
    def test_analyzer_initialization(self):
        """MultiModalAnalyzer initializes correctly."""
        analyzer = MultiModalAnalyzer()
        
        assert analyzer.image_processor is not None
        assert len(analyzer.analysis_history) == 0
        assert len(analyzer.cross_modal_cache) == 0
    
    @pytest.mark.asyncio
    async def test_analyze_multimodal(self):
        """MultiModalAnalyzer performs comprehensive analysis."""
        analyzer = MultiModalAnalyzer()
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="test.jpg"
        )
        
        results = await analyzer.analyze_multimodal(image)
        
        assert "analysis_id" in results
        assert "timestamp" in results
        assert "visual_analysis" in results
        assert "text_extraction" in results
        assert "cross_modal_insights" in results
        assert "confidence" in results
    
    @pytest.mark.asyncio
    async def test_analyze_multimodal_with_context(self):
        """MultiModalAnalyzer uses context for better analysis."""
        analyzer = MultiModalAnalyzer()
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="document.jpg"
        )
        
        results = await analyzer.analyze_multimodal(
            image,
            context="This is a business document",
            expected_content=["header", "text", "logo"]
        )
        
        assert results["confidence"] > 0
        insights = results["cross_modal_insights"]
        assert insights["alignment_with_context"] is True
    
    @pytest.mark.asyncio
    async def test_multimodal_history(self):
        """MultiModalAnalyzer tracks analysis history."""
        analyzer = MultiModalAnalyzer()
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="test.jpg"
        )
        
        # Perform multiple analyses
        await analyzer.analyze_multimodal(image)
        await analyzer.analyze_multimodal(image)
        
        assert len(analyzer.analysis_history) == 2
    
    def test_get_analysis_summary(self):
        """MultiModalAnalyzer can generate summary."""
        analyzer = MultiModalAnalyzer()
        
        summary = analyzer.get_analysis_summary()
        
        assert "total_analyses" in summary
        assert "average_confidence" in summary
        assert "recent_analyses" in summary
        assert "processor_stats" in summary
        
        assert summary["total_analyses"] == 0
        assert summary["average_confidence"] == 0.0
    
    @pytest.mark.asyncio
    async def test_get_analysis_summary_with_data(self):
        """MultiModalAnalyzer summary includes analysis data."""
        analyzer = MultiModalAnalyzer()
        image = ImageData(
            content=b"fake_image",
            format=ImageFormat.JPEG,
            source="test.jpg"
        )
        
        await analyzer.analyze_multimodal(image)
        
        summary = analyzer.get_analysis_summary()
        
        assert summary["total_analyses"] == 1
        assert summary["average_confidence"] >= 0


class TestIntegration:
    """Integration tests for multimodal vision."""
    
    @pytest.mark.asyncio
    async def test_full_analysis_pipeline(self):
        """Complete analysis pipeline works end-to-end."""
        analyzer = MultiModalAnalyzer()
        
        # Create test image
        image = ImageData(
            content=b"test_image_content",
            format=ImageFormat.JPEG,
            source="https://example.com/image.jpg",
            width=800,
            height=600,
            metadata={"source_type": "url"}
        )
        
        # Perform analysis
        results = await analyzer.analyze_multimodal(
            image,
            context="Product image from e-commerce",
            expected_content=["product", "background"]
        )
        
        # Validate results
        assert results["analysis_id"]
        assert results["timestamp"]
        assert results["confidence"] >= 0.0
        assert results["confidence"] <= 1.0
        
        # Check history
        assert len(analyzer.analysis_history) == 1
        
        # Get summary
        summary = analyzer.get_analysis_summary()
        assert summary["total_analyses"] == 1
    
    @pytest.mark.asyncio
    async def test_multiple_image_analysis(self):
        """Multiple images can be analyzed in sequence."""
        analyzer = MultiModalAnalyzer()
        
        images = [
            ImageData(
                content=b"image_1",
                format=ImageFormat.JPEG,
                source=f"image_{i}.jpg"
            )
            for i in range(3)
        ]
        
        for image in images:
            await analyzer.analyze_multimodal(image)
        
        summary = analyzer.get_analysis_summary()
        assert summary["total_analyses"] == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
