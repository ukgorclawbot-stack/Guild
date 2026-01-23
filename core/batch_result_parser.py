"""Batch Result Parser - Parses and aggregates batch operation results.

Handles parsing, aggregation, error collection, and result statistics.
Part of AAS-238 infrastructure enhancement.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import json
from loguru import logger


class ResultStatus(Enum):
    """Result status enumeration."""
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    PENDING = "pending"


@dataclass
class IndividualResult:
    """Result of a single batch operation."""
    item_id: str
    status: ResultStatus
    data: Optional[Dict] = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    metadata: Dict = field(default_factory=dict)


@dataclass
class BatchResult:
    """Aggregated result of batch operation."""
    batch_id: str
    total_items: int
    successful_items: int
    failed_items: int
    results: List[IndividualResult] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    total_duration_ms: float = 0.0
    metadata: Dict = field(default_factory=dict)

    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total_items == 0:
            return 0.0
        return (self.successful_items / self.total_items) * 100

    @property
    def status(self) -> ResultStatus:
        """Determine overall batch status."""
        if self.failed_items == 0:
            return ResultStatus.SUCCESS
        elif self.successful_items == 0:
            return ResultStatus.FAILED
        else:
            return ResultStatus.PARTIAL


class BatchResultParser:
    """Parses and aggregates batch operation results."""

    def __init__(self):
        """Initialize batch result parser."""
        self._batch_cache: Dict[str, BatchResult] = {}
        self._parsed_count = 0

    def create_batch_result(
        self,
        batch_id: str,
        total_items: int,
        metadata: Optional[Dict] = None
    ) -> BatchResult:
        """Create a new batch result.
        
        Args:
            batch_id: Unique batch identifier
            total_items: Total number of items in batch
            metadata: Optional batch metadata
            
        Returns:
            Batch result object
        """
        batch_result = BatchResult(
            batch_id=batch_id,
            total_items=total_items,
            successful_items=0,
            failed_items=0,
            start_time=datetime.now(),
            metadata=metadata or {}
        )
        
        self._batch_cache[batch_id] = batch_result
        return batch_result

    def add_result(
        self,
        batch_id: str,
        item_id: str,
        status: ResultStatus,
        data: Optional[Dict] = None,
        error: Optional[str] = None,
        duration_ms: float = 0.0,
        metadata: Optional[Dict] = None
    ) -> bool:
        """Add individual result to batch.
        
        Args:
            batch_id: Batch identifier
            item_id: Item identifier
            status: Result status
            data: Optional result data
            error: Optional error message
            duration_ms: Operation duration
            metadata: Optional metadata
            
        Returns:
            True if added successfully
        """
        if batch_id not in self._batch_cache:
            logger.error(f"Batch {batch_id} not found")
            return False
        
        batch = self._batch_cache[batch_id]
        
        individual_result = IndividualResult(
            item_id=item_id,
            status=status,
            data=data,
            error=error,
            duration_ms=duration_ms,
            metadata=metadata or {}
        )
        
        batch.results.append(individual_result)
        
        # Update counters
        if status == ResultStatus.SUCCESS:
            batch.successful_items += 1
        elif status == ResultStatus.FAILED:
            batch.failed_items += 1
            if error:
                batch.errors.append(f"{item_id}: {error}")
        
        self._parsed_count += 1
        return True

    def finalize_batch(self, batch_id: str) -> Optional[BatchResult]:
        """Finalize batch result.
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            Finalized batch result
        """
        if batch_id not in self._batch_cache:
            logger.error(f"Batch {batch_id} not found")
            return None
        
        batch = self._batch_cache[batch_id]
        batch.end_time = datetime.now()
        
        if batch.start_time and batch.end_time:
            batch.total_duration_ms = (
                batch.end_time - batch.start_time
            ).total_seconds() * 1000
        
        logger.info(f"Finalized batch {batch_id}: "
                   f"{batch.successful_items}/{batch.total_items} successful "
                   f"({batch.success_rate:.1f}%)")
        
        return batch

    def parse_json_results(
        self,
        batch_id: str,
        json_content: str
    ) -> Optional[BatchResult]:
        """Parse JSON-formatted batch results.
        
        Args:
            batch_id: Batch identifier
            json_content: JSON string with results
            
        Returns:
            Parsed batch result
        """
        try:
            data = json.loads(json_content)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}")
            return None
        
        if not isinstance(data, dict):
            logger.error("JSON must be an object")
            return None
        
        # Create batch result
        total_items = len(data.get("results", []))
        batch = self.create_batch_result(
            batch_id,
            total_items,
            metadata=data.get("metadata")
        )
        
        # Parse individual results
        for result_item in data.get("results", []):
            status_str = result_item.get("status", "failed").lower()
            status = ResultStatus[status_str.upper()] if status_str.upper() in ResultStatus.__members__ else ResultStatus.FAILED
            
            self.add_result(
                batch_id,
                result_item.get("item_id", "unknown"),
                status,
                data=result_item.get("data"),
                error=result_item.get("error"),
                duration_ms=result_item.get("duration_ms", 0.0)
            )
        
        return self.finalize_batch(batch_id)

    def parse_csv_results(
        self,
        batch_id: str,
        csv_content: str,
        delimiter: str = ","
    ) -> Optional[BatchResult]:
        """Parse CSV-formatted batch results.
        
        Args:
            batch_id: Batch identifier
            csv_content: CSV string with results
            delimiter: CSV delimiter
            
        Returns:
            Parsed batch result
        """
        lines = csv_content.strip().split('\n')
        
        if len(lines) < 2:
            logger.error("CSV must have header and at least one row")
            return None
        
        # Parse header
        headers = lines[0].split(delimiter)
        header_map = {h.strip(): i for i, h in enumerate(headers)}
        
        required_fields = ["item_id", "status"]
        if not all(f in header_map for f in required_fields):
            logger.error(f"CSV must contain {required_fields}")
            return None
        
        # Create batch
        total_items = len(lines) - 1
        batch = self.create_batch_result(batch_id, total_items)
        
        # Parse rows
        for line in lines[1:]:
            fields = line.split(delimiter)
            
            item_id = fields[header_map["item_id"]].strip()
            status_str = fields[header_map["status"]].strip()
            status = ResultStatus[status_str.upper()] if status_str.upper() in ResultStatus.__members__ else ResultStatus.FAILED
            
            error = None
            if "error" in header_map and len(fields) > header_map["error"]:
                error = fields[header_map["error"]].strip() or None
            
            self.add_result(batch_id, item_id, status, error=error)
        
        return self.finalize_batch(batch_id)

    def get_failed_items(self, batch_id: str) -> List[IndividualResult]:
        """Get all failed items from batch.
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            List of failed results
        """
        if batch_id not in self._batch_cache:
            return []
        
        batch = self._batch_cache[batch_id]
        return [r for r in batch.results if r.status == ResultStatus.FAILED]

    def get_successful_items(self, batch_id: str) -> List[IndividualResult]:
        """Get all successful items from batch.
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            List of successful results
        """
        if batch_id not in self._batch_cache:
            return []
        
        batch = self._batch_cache[batch_id]
        return [r for r in batch.results if r.status == ResultStatus.SUCCESS]

    def get_batch_summary(self, batch_id: str) -> Optional[Dict]:
        """Get summary of batch result.
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            Summary dictionary
        """
        if batch_id not in self._batch_cache:
            return None
        
        batch = self._batch_cache[batch_id]
        
        return {
            "batch_id": batch.batch_id,
            "status": batch.status.value,
            "total_items": batch.total_items,
            "successful_items": batch.successful_items,
            "failed_items": batch.failed_items,
            "success_rate": batch.success_rate,
            "total_duration_ms": batch.total_duration_ms,
            "errors": batch.errors[:5],  # First 5 errors
            "error_count": len(batch.errors)
        }

    def aggregate_batches(
        self,
        batch_ids: List[str]
    ) -> Dict:
        """Aggregate results from multiple batches.
        
        Args:
            batch_ids: List of batch identifiers
            
        Returns:
            Aggregated statistics
        """
        total_items = 0
        total_successful = 0
        total_failed = 0
        total_duration = 0.0
        all_errors = []
        
        for batch_id in batch_ids:
            if batch_id not in self._batch_cache:
                continue
            
            batch = self._batch_cache[batch_id]
            total_items += batch.total_items
            total_successful += batch.successful_items
            total_failed += batch.failed_items
            total_duration += batch.total_duration_ms
            all_errors.extend(batch.errors)
        
        success_rate = (total_successful / total_items * 100) if total_items > 0 else 0.0
        
        return {
            "batch_count": len(batch_ids),
            "total_items": total_items,
            "total_successful": total_successful,
            "total_failed": total_failed,
            "overall_success_rate": success_rate,
            "total_duration_ms": total_duration,
            "unique_errors": len(set(all_errors)),
            "sample_errors": all_errors[:10]
        }

    def export_batch_results(
        self,
        batch_id: str,
        format: str = "json"
    ) -> Optional[str]:
        """Export batch results in specified format.
        
        Args:
            batch_id: Batch identifier
            format: Export format ("json" or "csv")
            
        Returns:
            Exported results string
        """
        if batch_id not in self._batch_cache:
            return None
        
        batch = self._batch_cache[batch_id]
        
        if format == "json":
            return json.dumps({
                "batch_id": batch.batch_id,
                "status": batch.status.value,
                "total_items": batch.total_items,
                "successful_items": batch.successful_items,
                "failed_items": batch.failed_items,
                "success_rate": batch.success_rate,
                "results": [
                    {
                        "item_id": r.item_id,
                        "status": r.status.value,
                        "error": r.error,
                        "duration_ms": r.duration_ms
                    }
                    for r in batch.results
                ]
            }, indent=2)
        
        elif format == "csv":
            lines = ["item_id,status,error,duration_ms"]
            for r in batch.results:
                lines.append(f"{r.item_id},{r.status.value},{r.error or ''},{r.duration_ms}")
            return '\n'.join(lines)
        
        return None

    def get_stats(self) -> Dict:
        """Get parser statistics.
        
        Returns:
            Statistics dictionary
        """
        return {
            "total_batches": len(self._batch_cache),
            "total_parsed": self._parsed_count,
            "batches": {
                bid: {
                    "total": b.total_items,
                    "successful": b.successful_items,
                    "failed": b.failed_items
                }
                for bid, b in self._batch_cache.items()
            }
        }
