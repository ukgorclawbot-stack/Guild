"""Validation Module - Validates generated code and configurations.

Provides schema validation, linting, type checking, and custom validators.
Part of AAS-236 infrastructure enhancement.
"""

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Tuple
from pathlib import Path
import re
from loguru import logger


class ValidationType(Enum):
    """Types of validation."""

    SCHEMA = "schema"
    SYNTAX = "syntax"
    TYPE = "type"
    LINT = "lint"
    CUSTOM = "custom"
    SECURITY = "security"


@dataclass
class ValidationError:
    """Represents a validation error."""

    validation_type: ValidationType
    severity: str  # "error", "warning", "info"
    message: str
    code: Optional[str] = None
    line: Optional[int] = None
    column: Optional[int] = None
    fix_suggestion: Optional[str] = None


@dataclass
class ValidationResult:
    """Result of validation."""

    valid: bool
    validation_type: ValidationType
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationError] = field(default_factory=list)
    duration_ms: float = 0.0


class Validator:
    """Validates generated code and configurations."""

    def __init__(self):
        """Initialize validator."""
        self._custom_validators: Dict[str, Callable] = {}
        self._schema_cache: Dict[str, Dict] = {}

    def validate_json(
        self, content: str, schema: Optional[Dict] = None
    ) -> ValidationResult:
        """Validate JSON content.

        Args:
            content: JSON string to validate
            schema: Optional JSON schema for validation

        Returns:
            Validation result
        """
        errors = []
        warnings = []

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            errors.append(
                ValidationError(
                    validation_type=ValidationType.SYNTAX,
                    severity="error",
                    message=f"Invalid JSON: {e}",
                    line=e.lineno,
                    column=e.colno,
                )
            )
            return ValidationResult(
                valid=False, validation_type=ValidationType.SYNTAX, errors=errors
            )

        # Check schema if provided
        if schema:
            schema_errors = self._validate_schema(data, schema)
            errors.extend(schema_errors)

        return ValidationResult(
            valid=len(errors) == 0,
            validation_type=ValidationType.SCHEMA if schema else ValidationType.SYNTAX,
            errors=errors,
            warnings=warnings,
        )

    def validate_python(self, content: str) -> ValidationResult:
        """Validate Python syntax.

        Args:
            content: Python code to validate

        Returns:
            Validation result
        """
        errors = []
        warnings = []

        try:
            compile(content, "<string>", "exec")
        except SyntaxError as e:
            errors.append(
                ValidationError(
                    validation_type=ValidationType.SYNTAX,
                    severity="error",
                    message=f"Syntax error: {e.msg}",
                    line=e.lineno,
                    column=e.offset,
                )
            )

        # Lint checks
        lint_issues = self._lint_python(content)
        warnings.extend(lint_issues)

        return ValidationResult(
            valid=len(errors) == 0,
            validation_type=ValidationType.SYNTAX,
            errors=errors,
            warnings=warnings,
        )

    def validate_yaml(self, content: str) -> ValidationResult:
        """Validate YAML content.

        Args:
            content: YAML string to validate

        Returns:
            Validation result
        """
        errors = []

        try:
            import yaml

            yaml.safe_load(content)
        except ImportError:
            warnings = [
                ValidationError(
                    validation_type=ValidationType.SYNTAX,
                    severity="warning",
                    message="PyYAML not installed, skipping validation",
                )
            ]
            return ValidationResult(
                valid=True, validation_type=ValidationType.SYNTAX, warnings=warnings
            )
        except Exception as e:
            errors.append(
                ValidationError(
                    validation_type=ValidationType.SYNTAX,
                    severity="error",
                    message=f"Invalid YAML: {e}",
                )
            )

        return ValidationResult(
            valid=len(errors) == 0, validation_type=ValidationType.SYNTAX, errors=errors
        )

    def validate_security(self, content: str) -> ValidationResult:
        """Validate security issues in code.

        Args:
            content: Code to check for security issues

        Returns:
            Validation result
        """
        warnings = []

        # Check for common security issues
        security_checks = [
            (r"eval\s*\(", "Use of eval() is insecure"),
            (r"exec\s*\(", "Use of exec() is insecure"),
            (r"__import__", "Dynamic imports can be unsafe"),
            (r"pickle\.", "Pickle is insecure for untrusted data"),
            (r"os\.system\(", "os.system() can be insecure"),
            (r"subprocess\.call\(\s*shell=True", "Shell=True in subprocess is unsafe"),
            (r'password\s*=\s*["\']', "Hardcoded password in code"),
            (r'api_key\s*=\s*["\']', "Hardcoded API key in code"),
        ]

        for pattern, message in security_checks:
            if re.search(pattern, content, re.IGNORECASE):
                warnings.append(
                    ValidationError(
                        validation_type=ValidationType.SECURITY,
                        severity="warning",
                        message=message,
                        fix_suggestion=f"Review and remove: {message}",
                    )
                )

        return ValidationResult(
            valid=True,  # Security issues are warnings, not errors
            validation_type=ValidationType.SECURITY,
            warnings=warnings,
        )

    def register_custom_validator(
        self, name: str, validator_func: Callable[[str], Tuple[bool, Optional[str]]]
    ) -> None:
        """Register a custom validator.

        Args:
            name: Validator name
            validator_func: Function that takes content and returns (valid, message)
        """
        self._custom_validators[name] = validator_func

    def validate_custom(self, name: str, content: str) -> ValidationResult:
        """Run custom validator.

        Args:
            name: Validator name
            content: Content to validate

        Returns:
            Validation result
        """
        if name not in self._custom_validators:
            return ValidationResult(
                valid=False,
                validation_type=ValidationType.CUSTOM,
                errors=[
                    ValidationError(
                        validation_type=ValidationType.CUSTOM,
                        severity="error",
                        message=f"Unknown validator: {name}",
                    )
                ],
            )

        try:
            valid, message = self._custom_validators[name](content)
            errors = (
                []
                if valid
                else [
                    ValidationError(
                        validation_type=ValidationType.CUSTOM,
                        severity="error",
                        message=message or f"Validation failed: {name}",
                    )
                ]
            )
            return ValidationResult(
                valid=valid, validation_type=ValidationType.CUSTOM, errors=errors
            )
        except Exception as e:
            return ValidationResult(
                valid=False,
                validation_type=ValidationType.CUSTOM,
                errors=[
                    ValidationError(
                        validation_type=ValidationType.CUSTOM,
                        severity="error",
                        message=f"Validator error: {e}",
                    )
                ],
            )

    def _validate_schema(self, data: Any, schema: Dict) -> List[ValidationError]:
        """Validate data against JSON schema.

        Args:
            data: Data to validate
            schema: JSON schema

        Returns:
            List of validation errors
        """
        errors = []

        # Basic schema validation
        if "type" in schema:
            schema_type = schema["type"]
            data_type = type(data).__name__

            type_map = {
                "string": str,
                "number": (int, float),
                "integer": int,
                "boolean": bool,
                "array": list,
                "object": dict,
                "null": type(None),
            }

            if schema_type in type_map:
                expected_type = type_map[schema_type]
                if not isinstance(data, expected_type):
                    errors.append(
                        ValidationError(
                            validation_type=ValidationType.SCHEMA,
                            severity="error",
                            message=f"Type mismatch: expected {schema_type}, got {data_type}",
                        )
                    )

        # Check required fields
        if isinstance(data, dict) and "required" in schema:
            for field in schema["required"]:
                if field not in data:
                    errors.append(
                        ValidationError(
                            validation_type=ValidationType.SCHEMA,
                            severity="error",
                            message=f"Missing required field: {field}",
                        )
                    )

        return errors

    def _lint_python(self, content: str) -> List[ValidationError]:
        """Basic Python linting.

        Args:
            content: Python code

        Returns:
            List of lint warnings
        """
        warnings = []
        lines = content.split("\n")

        for i, line in enumerate(lines, 1):
            # Check for trailing whitespace
            if line != line.rstrip():
                warnings.append(
                    ValidationError(
                        validation_type=ValidationType.LINT,
                        severity="warning",
                        message="Trailing whitespace",
                        line=i,
                        fix_suggestion="Remove trailing whitespace",
                    )
                )

            # Check for long lines
            if len(line) > 100:
                warnings.append(
                    ValidationError(
                        validation_type=ValidationType.LINT,
                        severity="warning",
                        message="Line too long (> 100 characters)",
                        line=i,
                    )
                )

            # Check for multiple statements on one line
            if line.strip().count(";") > 0:
                warnings.append(
                    ValidationError(
                        validation_type=ValidationType.LINT,
                        severity="warning",
                        message="Multiple statements on one line",
                        line=i,
                        fix_suggestion="Split into multiple lines",
                    )
                )

        return warnings

    def validate_all(self, content: str, file_type: str) -> List[ValidationResult]:
        """Run all relevant validations.

        Args:
            content: Content to validate
            file_type: Type of file (json, python, yaml, etc.)

        Returns:
            List of validation results
        """
        results = []

        if file_type == "json":
            results.append(self.validate_json(content))
            results.append(self.validate_security(content))
        elif file_type == "python":
            results.append(self.validate_python(content))
            results.append(self.validate_security(content))
        elif file_type == "yaml":
            results.append(self.validate_yaml(content))

        return results

    def summarize_results(self, results: List[ValidationResult]) -> Dict:
        """Summarize validation results.

        Args:
            results: List of validation results

        Returns:
            Summary dictionary
        """
        total_errors = sum(len(r.errors) for r in results)
        total_warnings = sum(len(r.warnings) for r in results)
        all_valid = all(r.valid for r in results)

        return {
            "all_valid": all_valid,
            "total_results": len(results),
            "total_errors": total_errors,
            "total_warnings": total_warnings,
            "error_details": [
                {"type": e.validation_type.value, "message": e.message, "line": e.line}
                for r in results
                for e in r.errors
            ],
        }
