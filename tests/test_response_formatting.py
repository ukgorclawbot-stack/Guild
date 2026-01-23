"""Tests for Response Formatting."""

import pytest
from core.response_formatting import (
    ResponseFormatter,
    ResponseFormat,
    FormattedResponse,
)


def test_format_success():
    """Test formatting success response."""
    formatter = ResponseFormatter()
    response = formatter.format_success({"id": 1, "name": "Alice"})
    assert response.status == 200
    assert response.data == {"id": 1, "name": "Alice"}


def test_format_error():
    """Test formatting error response."""
    formatter = ResponseFormatter()
    response = formatter.format_error(
        "VALIDATION_ERROR", "Email is invalid", status=400
    )
    assert response.status == 400
    assert response.error.code == "VALIDATION_ERROR"


def test_format_paginated():
    """Test formatting paginated response."""
    formatter = ResponseFormatter()
    items = [{"id": 1}, {"id": 2}, {"id": 3}]
    response = formatter.format_paginated(items, total=100, page=1, page_size=3)

    assert response.status == 200
    assert response.data["pagination"]["total"] == 100
    assert response.data["pagination"]["pages"] == 34


def test_format_list():
    """Test formatting list response."""
    formatter = ResponseFormatter()
    items = [{"id": 1}, {"id": 2}]
    response = formatter.format_list(items)

    assert response.data["count"] == 2
    assert len(response.data["items"]) == 2


def test_response_to_dict():
    """Test response to dictionary conversion."""
    formatter = ResponseFormatter()
    response = formatter.format_success({"data": "value"}, request_id="req-123")
    data = response.to_dict()

    assert data["status"] == 200
    assert data["metadata"]["request_id"] == "req-123"


def test_json_formatting():
    """Test JSON formatting."""
    formatter = ResponseFormatter(ResponseFormat.JSON)
    response = formatter.format_success({"key": "value"})
    formatted = formatter.format_response(response, ResponseFormat.JSON)

    assert '"status": 200' in formatted or '"status":200' in formatted


def test_xml_formatting():
    """Test XML formatting."""
    formatter = ResponseFormatter()
    response = formatter.format_success({"key": "value"})
    formatted = formatter.format_response(response, ResponseFormat.XML)

    assert "<?xml" in formatted
    assert "<response>" in formatted


def test_set_default_format():
    """Test setting default format."""
    formatter = ResponseFormatter()
    formatter.set_default_format(ResponseFormat.XML)
    assert formatter.default_format == ResponseFormat.XML


def test_error_with_details():
    """Test error with details."""
    formatter = ResponseFormatter()
    details = {"field": "email", "reason": "Already registered"}
    response = formatter.format_error("DUPLICATE", "Duplicate user", details=details)

    assert response.error.details == details


def test_response_headers():
    """Test response headers."""
    formatter = ResponseFormatter()
    headers = {"X-Custom": "value"}
    response = formatter.format_success({"data": "test"}, headers=headers)

    assert response.headers == headers


def test_format_with_custom_status():
    """Test formatting with custom status code."""
    formatter = ResponseFormatter()
    response = formatter.format_success({"data": "created"}, status=201)
    assert response.status == 201


def test_paginated_calculation():
    """Test pagination calculation."""
    formatter = ResponseFormatter()
    response = formatter.format_paginated([], total=25, page=2, page_size=10)

    pagination = response.data["pagination"]
    assert pagination["pages"] == 3
    assert pagination["page"] == 2


def test_csv_formatting():
    """Test CSV formatting."""
    formatter = ResponseFormatter()
    data = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]
    response = formatter.format_success(data)
    formatted = formatter.format_response(response, ResponseFormat.CSV)

    assert "id" in formatted
    assert "name" in formatted
