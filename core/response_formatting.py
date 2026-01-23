"""
Response Formatting - Format API responses consistently.
"""

from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum


class ResponseFormat(Enum):
    """Response format types."""

    JSON = "json"
    XML = "xml"
    CSV = "csv"


@dataclass
class ResponseMetadata:
    """Metadata for response."""

    timestamp: datetime = field(default_factory=datetime.now)
    request_id: str = ""
    version: str = "1.0"
    format: ResponseFormat = ResponseFormat.JSON


@dataclass
class ResponseError:
    """Error in response."""

    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


@dataclass
class FormattedResponse:
    """Formatted API response."""

    status: int
    data: Any = None
    error: Optional[ResponseError] = None
    metadata: Optional[ResponseMetadata] = None
    headers: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        result = {
            "status": self.status,
            "data": self.data,
            "metadata": asdict(self.metadata) if self.metadata else None,
        }
        if self.error:
            result["error"] = asdict(self.error)
        return result


class ResponseFormatter:
    """Format API responses."""

    def __init__(self, default_format: ResponseFormat = ResponseFormat.JSON):
        """Initialize formatter."""
        self.default_format = default_format
        self._formatters: Dict[ResponseFormat, Callable[[Dict[str, Any]], str]] = {
            ResponseFormat.JSON: self._format_json,
            ResponseFormat.XML: self._format_xml,
            ResponseFormat.CSV: self._format_csv,
        }

    def format_success(
        self,
        data: Any,
        status: int = 200,
        request_id: str = "",
        headers: Optional[Dict[str, str]] = None,
    ) -> FormattedResponse:
        """Format successful response."""
        metadata = ResponseMetadata(
            request_id=request_id,
            format=self.default_format,
        )
        return FormattedResponse(
            status=status,
            data=data,
            metadata=metadata,
            headers=headers or {},
        )

    def format_error(
        self,
        code: str,
        message: str,
        status: int = 400,
        details: Optional[Dict[str, Any]] = None,
        request_id: str = "",
        headers: Optional[Dict[str, str]] = None,
    ) -> FormattedResponse:
        """Format error response."""
        error = ResponseError(code=code, message=message, details=details)
        metadata = ResponseMetadata(
            request_id=request_id,
            format=self.default_format,
        )
        return FormattedResponse(
            status=status,
            error=error,
            metadata=metadata,
            headers=headers or {"Content-Type": "application/json"},
        )

    def format_paginated(
        self,
        items: List[Any],
        total: int,
        page: int,
        page_size: int,
        request_id: str = "",
    ) -> FormattedResponse:
        """Format paginated response."""
        data = {
            "items": items,
            "pagination": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "pages": (total + page_size - 1) // page_size,
            },
        }
        return self.format_success(data, request_id=request_id)

    def format_list(
        self,
        items: List[Any],
        count: int = -1,
        request_id: str = "",
    ) -> FormattedResponse:
        """Format list response."""
        data = {
            "items": items,
            "count": count if count >= 0 else len(items),
        }
        return self.format_success(data, request_id=request_id)

    def format_response(
        self, response: FormattedResponse, format_type: Optional[ResponseFormat] = None
    ) -> str:
        """Format response to string."""
        fmt = format_type or self.default_format
        if fmt in self._formatters:
            return self._formatters[fmt](response.to_dict())
        return self._format_json(response.to_dict())

    def _format_json(self, data: Dict[str, Any]) -> str:
        """Format as JSON."""
        import json

        return json.dumps(data, default=str)

    def _format_xml(self, data: Dict[str, Any]) -> str:
        """Format as XML (simplified)."""
        xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
        xml_lines.append("<response>")
        for key, value in data.items():
            xml_lines.append(f"  <{key}>{value}</{key}>")
        xml_lines.append("</response>")
        return "\n".join(xml_lines)

    def _format_csv(self, data: Dict[str, Any]) -> str:
        """Format as CSV (simplified)."""
        lines = []
        if isinstance(data.get("data"), list):
            items = data["data"]
            if items:
                headers = list(items[0].keys())
                lines.append(",".join(headers))
                for item in items:
                    values = [str(item.get(h, "")) for h in headers]
                    lines.append(",".join(values))
        return "\n".join(lines)

    def set_default_format(self, format_type: ResponseFormat) -> None:
        """Set default response format."""
        self.default_format = format_type
