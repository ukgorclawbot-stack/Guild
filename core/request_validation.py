"""
Request Validation - Validate API requests against schemas.
"""

from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from enum import Enum
import re


class ValidationRule(Enum):
    """Validation rule types."""

    REQUIRED = "required"
    TYPE = "type"
    MIN_LENGTH = "min_length"
    MAX_LENGTH = "max_length"
    PATTERN = "pattern"
    MIN_VALUE = "min_value"
    MAX_VALUE = "max_value"
    ENUM = "enum"
    CUSTOM = "custom"


@dataclass
class ValidationError:
    """Single validation error."""

    field: str
    rule: ValidationRule
    message: str
    value: Any = None


class RequestValidator:
    """Validate requests against schema."""

    def __init__(self):
        """Initialize validator."""
        self._schemas: Dict[str, Dict[str, Any]] = {}
        self._custom_validators: Dict[str, Callable[[Any], bool]] = {}

    def register_schema(self, name: str, schema: Dict[str, Any]) -> None:
        """Register validation schema."""
        self._schemas[name] = schema

    def register_custom_validator(
        self, name: str, validator: Callable[[Any], bool]
    ) -> None:
        """Register custom validator."""
        self._custom_validators[name] = validator

    def validate(
        self, request: Dict[str, Any], schema_name: str
    ) -> tuple[bool, List[ValidationError]]:
        """Validate request against schema."""
        if schema_name not in self._schemas:
            return False, [
                ValidationError(
                    "schema", ValidationRule.REQUIRED, f"Schema {schema_name} not found"
                )
            ]

        schema = self._schemas[schema_name]
        errors = []

        for field_name, field_schema in schema.items():
            field_errors = self._validate_field(
                field_name, request.get(field_name), field_schema
            )
            errors.extend(field_errors)

        return len(errors) == 0, errors

    def _validate_field(
        self, field_name: str, value: Any, schema: Dict[str, Any]
    ) -> List[ValidationError]:
        """Validate single field."""
        errors = []

        # Check required
        if schema.get("required", False) and value is None:
            errors.append(
                ValidationError(
                    field_name,
                    ValidationRule.REQUIRED,
                    f"Field {field_name} is required",
                    value,
                )
            )
            return errors

        if value is None:
            return errors

        # Check type
        expected_type = schema.get("type")
        if expected_type and not isinstance(value, expected_type):
            errors.append(
                ValidationError(
                    field_name,
                    ValidationRule.TYPE,
                    f"Field {field_name} must be {expected_type.__name__}, got {type(value).__name__}",
                    value,
                )
            )
            return errors

        # Check string constraints
        if isinstance(value, str):
            min_len = schema.get("min_length")
            if min_len is not None and len(value) < min_len:
                errors.append(
                    ValidationError(
                        field_name,
                        ValidationRule.MIN_LENGTH,
                        f"Field {field_name} must be at least {min_len} characters",
                        value,
                    )
                )

            max_len = schema.get("max_length")
            if max_len is not None and len(value) > max_len:
                errors.append(
                    ValidationError(
                        field_name,
                        ValidationRule.MAX_LENGTH,
                        f"Field {field_name} must be at most {max_len} characters",
                        value,
                    )
                )

            pattern = schema.get("pattern")
            if pattern and not re.match(pattern, value):
                errors.append(
                    ValidationError(
                        field_name,
                        ValidationRule.PATTERN,
                        f"Field {field_name} does not match pattern {pattern}",
                        value,
                    )
                )

        # Check numeric constraints
        if isinstance(value, (int, float)):
            min_val = schema.get("min_value")
            if min_val is not None and value < min_val:
                errors.append(
                    ValidationError(
                        field_name,
                        ValidationRule.MIN_VALUE,
                        f"Field {field_name} must be at least {min_val}",
                        value,
                    )
                )

            max_val = schema.get("max_value")
            if max_val is not None and value > max_val:
                errors.append(
                    ValidationError(
                        field_name,
                        ValidationRule.MAX_VALUE,
                        f"Field {field_name} must be at most {max_val}",
                        value,
                    )
                )

        # Check enum
        enum_values = schema.get("enum")
        if enum_values and value not in enum_values:
            errors.append(
                ValidationError(
                    field_name,
                    ValidationRule.ENUM,
                    f"Field {field_name} must be one of {enum_values}",
                    value,
                )
            )

        # Check custom validator
        custom_validator = schema.get("custom_validator")
        if custom_validator and custom_validator in self._custom_validators:
            validator = self._custom_validators[custom_validator]
            if not validator(value):
                errors.append(
                    ValidationError(
                        field_name,
                        ValidationRule.CUSTOM,
                        f"Field {field_name} failed custom validation",
                        value,
                    )
                )

        return errors

    def get_schema(self, name: str) -> Optional[Dict[str, Any]]:
        """Get registered schema."""
        return self._schemas.get(name)

    def list_schemas(self) -> List[str]:
        """List all registered schemas."""
        return list(self._schemas.keys())
