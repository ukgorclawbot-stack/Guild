"""Tests for Request Validation."""

import pytest
from core.request_validation import RequestValidator, ValidationRule, ValidationError


def test_register_schema():
    """Test registering schema."""
    validator = RequestValidator()
    schema = {"email": {"type": str, "required": True}}
    validator.register_schema("user", schema)
    assert validator.get_schema("user") is not None


def test_required_field():
    """Test required field validation."""
    validator = RequestValidator()
    schema = {"name": {"type": str, "required": True}}
    validator.register_schema("user", schema)

    valid, errors = validator.validate({}, "user")
    assert not valid
    assert len(errors) == 1
    assert errors[0].rule == ValidationRule.REQUIRED


def test_type_validation():
    """Test type validation."""
    validator = RequestValidator()
    schema = {"age": {"type": int}}
    validator.register_schema("user", schema)

    valid, errors = validator.validate({"age": "not_a_number"}, "user")
    assert not valid
    assert errors[0].rule == ValidationRule.TYPE


def test_string_length_validation():
    """Test string length validation."""
    validator = RequestValidator()
    schema = {"password": {"type": str, "min_length": 8, "max_length": 20}}
    validator.register_schema("auth", schema)

    valid, errors = validator.validate({"password": "short"}, "auth")
    assert not valid

    valid, _ = validator.validate({"password": "validpassword123"}, "auth")
    assert valid


def test_pattern_validation():
    """Test regex pattern validation."""
    validator = RequestValidator()
    schema = {"email": {"type": str, "pattern": r"^[a-zA-Z0-9+_.-]+@[a-zA-Z0-9.-]+$"}}
    validator.register_schema("contact", schema)

    valid, _ = validator.validate({"email": "test@example.com"}, "contact")
    assert valid

    valid, errors = validator.validate({"email": "invalid-email"}, "contact")
    assert not valid


def test_numeric_constraints():
    """Test numeric constraints."""
    validator = RequestValidator()
    schema = {"score": {"type": int, "min_value": 0, "max_value": 100}}
    validator.register_schema("test", schema)

    valid, _ = validator.validate({"score": 75}, "test")
    assert valid

    valid, errors = validator.validate({"score": 150}, "test")
    assert not valid


def test_enum_validation():
    """Test enum validation."""
    validator = RequestValidator()
    schema = {"status": {"type": str, "enum": ["active", "inactive", "pending"]}}
    validator.register_schema("order", schema)

    valid, _ = validator.validate({"status": "active"}, "order")
    assert valid

    valid, errors = validator.validate({"status": "unknown"}, "order")
    assert not valid


def test_optional_field():
    """Test optional field."""
    validator = RequestValidator()
    schema = {"nickname": {"type": str, "required": False}}
    validator.register_schema("user", schema)

    valid, _ = validator.validate({}, "user")
    assert valid


def test_multiple_fields():
    """Test validating multiple fields."""
    validator = RequestValidator()
    schema = {
        "email": {"type": str, "required": True},
        "age": {"type": int, "min_value": 0},
        "name": {"type": str, "max_length": 50},
    }
    validator.register_schema("user", schema)

    valid, _ = validator.validate(
        {"email": "test@example.com", "age": 25, "name": "John"},
        "user",
    )
    assert valid


def test_schema_not_found():
    """Test schema not found."""
    validator = RequestValidator()
    valid, errors = validator.validate({}, "nonexistent")
    assert not valid
    assert len(errors) == 1


def test_list_schemas():
    """Test listing schemas."""
    validator = RequestValidator()
    validator.register_schema("user", {})
    validator.register_schema("order", {})
    schemas = validator.list_schemas()
    assert "user" in schemas
    assert "order" in schemas


def test_custom_validator():
    """Test custom validator."""
    validator = RequestValidator()

    def is_even(value):
        return isinstance(value, int) and value % 2 == 0

    validator.register_custom_validator("even", is_even)
    schema = {"number": {"type": int, "custom_validator": "even"}}
    validator.register_schema("math", schema)

    valid, _ = validator.validate({"number": 4}, "math")
    assert valid

    valid, errors = validator.validate({"number": 3}, "math")
    assert not valid


def test_complex_schema():
    """Test complex schema validation."""
    validator = RequestValidator()
    schema = {
        "username": {"type": str, "required": True, "min_length": 3, "max_length": 20},
        "email": {"type": str, "required": True, "pattern": r"^[a-z0-9@.]+$"},
        "age": {"type": int, "min_value": 13, "max_value": 120},
        "role": {"type": str, "enum": ["user", "admin", "moderator"]},
    }
    validator.register_schema("user_registration", schema)

    valid, _ = validator.validate(
        {
            "username": "johndoe",
            "email": "john@example.com",
            "age": 25,
            "role": "user",
        },
        "user_registration",
    )
    assert valid
