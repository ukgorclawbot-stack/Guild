"""Tests for Batch Result Parser (AAS-238)."""

import pytest
import json
from core.batch_result_parser import (
    BatchResultParser, ResultStatus, IndividualResult, BatchResult
)


class TestBatchResultParser:
    """Test BatchResultParser functionality."""

    @pytest.fixture
    def parser(self):
        """Create parser instance."""
        return BatchResultParser()

    def test_create_batch_result(self, parser):
        """Test creating a batch result."""
        batch = parser.create_batch_result("batch1", 10)
        
        assert batch.batch_id == "batch1"
        assert batch.total_items == 10
        assert batch.successful_items == 0
        assert batch.failed_items == 0

    def test_add_success_result(self, parser):
        """Test adding a successful result."""
        batch = parser.create_batch_result("batch1", 1)
        
        success = parser.add_result(
            "batch1", "item1", ResultStatus.SUCCESS, data={"value": 42}
        )
        
        assert success
        assert batch.successful_items == 1

    def test_add_failed_result(self, parser):
        """Test adding a failed result."""
        batch = parser.create_batch_result("batch1", 1)
        
        success = parser.add_result(
            "batch1", "item1", ResultStatus.FAILED, error="Something failed"
        )
        
        assert success
        assert batch.failed_items == 1
        assert len(batch.errors) == 1

    def test_finalize_batch(self, parser):
        """Test finalizing a batch."""
        batch = parser.create_batch_result("batch1", 2)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.FAILED, error="Error")
        
        finalized = parser.finalize_batch("batch1")
        
        assert finalized is not None
        assert finalized.end_time is not None
        assert finalized.total_duration_ms > 0

    def test_success_rate(self, parser):
        """Test success rate calculation."""
        batch = parser.create_batch_result("batch1", 10)
        
        for i in range(7):
            parser.add_result("batch1", f"item{i}", ResultStatus.SUCCESS)
        for i in range(3):
            parser.add_result("batch1", f"fail{i}", ResultStatus.FAILED)
        
        parser.finalize_batch("batch1")
        
        assert batch.success_rate == 70.0

    def test_batch_status_success(self, parser):
        """Test batch status when all successful."""
        batch = parser.create_batch_result("batch1", 3)
        
        for i in range(3):
            parser.add_result("batch1", f"item{i}", ResultStatus.SUCCESS)
        
        parser.finalize_batch("batch1")
        
        assert batch.status == ResultStatus.SUCCESS

    def test_batch_status_failed(self, parser):
        """Test batch status when all failed."""
        batch = parser.create_batch_result("batch1", 3)
        
        for i in range(3):
            parser.add_result("batch1", f"item{i}", ResultStatus.FAILED)
        
        parser.finalize_batch("batch1")
        
        assert batch.status == ResultStatus.FAILED

    def test_batch_status_partial(self, parser):
        """Test batch status when partially successful."""
        batch = parser.create_batch_result("batch1", 4)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item3", ResultStatus.FAILED)
        parser.add_result("batch1", "item4", ResultStatus.FAILED)
        
        parser.finalize_batch("batch1")
        
        assert batch.status == ResultStatus.PARTIAL

    def test_get_failed_items(self, parser):
        """Test getting failed items."""
        batch = parser.create_batch_result("batch1", 3)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.FAILED)
        parser.add_result("batch1", "item3", ResultStatus.FAILED)
        
        failed = parser.get_failed_items("batch1")
        
        assert len(failed) == 2
        assert all(r.status == ResultStatus.FAILED for r in failed)

    def test_get_successful_items(self, parser):
        """Test getting successful items."""
        batch = parser.create_batch_result("batch1", 3)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item3", ResultStatus.FAILED)
        
        successful = parser.get_successful_items("batch1")
        
        assert len(successful) == 2
        assert all(r.status == ResultStatus.SUCCESS for r in successful)

    def test_get_batch_summary(self, parser):
        """Test getting batch summary."""
        batch = parser.create_batch_result("batch1", 5)
        for i in range(3):
            parser.add_result("batch1", f"item{i}", ResultStatus.SUCCESS)
        for i in range(2):
            parser.add_result("batch1", f"fail{i}", ResultStatus.FAILED, error="Error")
        
        summary = parser.get_batch_summary("batch1")
        
        assert summary is not None
        assert summary["total_items"] == 5
        assert summary["successful_items"] == 3
        assert summary["failed_items"] == 2

    def test_parse_json_results(self, parser):
        """Test parsing JSON results."""
        json_str = json.dumps({
            "results": [
                {"item_id": "item1", "status": "success"},
                {"item_id": "item2", "status": "failed", "error": "Error occurred"}
            ],
            "metadata": {"source": "test"}
        })
        
        batch = parser.parse_json_results("batch1", json_str)
        
        assert batch is not None
        assert batch.total_items == 2
        assert batch.successful_items == 1
        assert batch.failed_items == 1

    def test_parse_invalid_json(self, parser):
        """Test parsing invalid JSON."""
        result = parser.parse_json_results("batch1", "invalid json")
        
        assert result is None

    def test_parse_csv_results(self, parser):
        """Test parsing CSV results."""
        csv_str = """item_id,status,error,duration_ms
item1,success,,100.5
item2,failed,Error occurred,200.0"""
        
        batch = parser.parse_csv_results("batch1", csv_str)
        
        assert batch is not None
        assert batch.total_items == 2
        assert batch.successful_items == 1
        assert batch.failed_items == 1

    def test_parse_csv_with_delimiter(self, parser):
        """Test parsing CSV with custom delimiter."""
        csv_str = """item_id|status|error
item1|success|
item2|failed|Error"""
        
        batch = parser.parse_csv_results("batch1", csv_str, delimiter="|")
        
        assert batch is not None
        assert batch.total_items == 2

    def test_parse_invalid_csv(self, parser):
        """Test parsing invalid CSV (missing headers)."""
        csv_str = "item1,success"
        
        result = parser.parse_csv_results("batch1", csv_str)
        
        assert result is None

    def test_aggregate_batches(self, parser):
        """Test aggregating multiple batches."""
        # Create first batch
        parser.create_batch_result("batch1", 3)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item3", ResultStatus.FAILED)
        parser.finalize_batch("batch1")
        
        # Create second batch
        parser.create_batch_result("batch2", 2)
        parser.add_result("batch2", "item4", ResultStatus.SUCCESS)
        parser.add_result("batch2", "item5", ResultStatus.FAILED)
        parser.finalize_batch("batch2")
        
        agg = parser.aggregate_batches(["batch1", "batch2"])
        
        assert agg["batch_count"] == 2
        assert agg["total_items"] == 5
        assert agg["total_successful"] == 3
        assert agg["total_failed"] == 2

    def test_export_json_format(self, parser):
        """Test exporting results as JSON."""
        batch = parser.create_batch_result("batch1", 2)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS, data={"value": 42})
        parser.add_result("batch1", "item2", ResultStatus.FAILED, error="Error")
        
        exported = parser.export_batch_results("batch1", format="json")
        
        assert exported is not None
        data = json.loads(exported)
        assert data["batch_id"] == "batch1"
        assert len(data["results"]) == 2

    def test_export_csv_format(self, parser):
        """Test exporting results as CSV."""
        batch = parser.create_batch_result("batch1", 2)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.FAILED, error="Error")
        
        exported = parser.export_batch_results("batch1", format="csv")
        
        assert exported is not None
        lines = exported.split('\n')
        assert len(lines) >= 3  # Header + 2 data rows

    def test_get_stats(self, parser):
        """Test getting parser statistics."""
        parser.create_batch_result("batch1", 2)
        parser.add_result("batch1", "item1", ResultStatus.SUCCESS)
        parser.add_result("batch1", "item2", ResultStatus.FAILED)
        
        stats = parser.get_stats()
        
        assert stats["total_batches"] == 1
        assert stats["total_parsed"] == 2
        assert "batch1" in stats["batches"]

    def test_add_result_invalid_batch(self, parser):
        """Test adding result to non-existent batch."""
        success = parser.add_result(
            "nonexistent", "item1", ResultStatus.SUCCESS
        )
        
        assert not success

    def test_finalize_invalid_batch(self, parser):
        """Test finalizing non-existent batch."""
        result = parser.finalize_batch("nonexistent")
        
        assert result is None

    def test_result_metadata(self, parser):
        """Test result metadata."""
        batch = parser.create_batch_result("batch1", 1)
        parser.add_result(
            "batch1", "item1", ResultStatus.SUCCESS,
            metadata={"source": "api", "timestamp": "2026-01-22"}
        )
        
        assert batch.results[0].metadata["source"] == "api"

    def test_batch_metadata(self, parser):
        """Test batch metadata."""
        batch = parser.create_batch_result(
            "batch1", 1,
            metadata={"environment": "test", "version": "1.0"}
        )
        
        assert batch.metadata["environment"] == "test"
