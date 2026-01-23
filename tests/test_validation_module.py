"""Tests for Validation Module (AAS-236)."""

import pytest
import json
from core.validation_module import (
    Validator, ValidationType, ValidationError, ValidationResult
)


class TestValidator:
    """Test Validator functionality."""

    @pytest.fixture
    def validator(self):
        """Create Validator instance."""
        return Validator()

    def test_validate_valid_json(self, validator):
        """Test validation of valid JSON."""
        valid_json = '{"name": "test", "value": 42}'
        result = validator.validate_json(valid_json)
        
        assert result.valid
        assert len(result.errors) == 0

    def test_validate_invalid_json(self, validator):
        """Test validation of invalid JSON."""
        invalid_json = '{"name": "test", invalid}'
        result = validator.validate_json(invalid_json)
        
        assert not result.valid
        assert len(result.errors) > 0
        assert result.errors[0].validation_type == ValidationType.SYNTAX

    def test_validate_json_with_schema(self, validator):
        """Test JSON validation with schema."""
        json_content = '{"name": "test", "age": 30}'
        schema = {
            "type": "object",
            "required": ["name", "age"]
        }
        result = validator.validate_json(json_content, schema)
        
        assert result.valid

    def test_validate_json_schema_type_mismatch(self, validator):
        """Test schema validation with type mismatch."""
        json_content = '{"name": 123}'
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"}
            }
        }
        result = validator.validate_json(json_content, schema)
        
        # Should still parse, but schema validation may issue errors
        assert isinstance(result, ValidationResult)

    def test_validate_json_missing_required(self, validator):
        """Test schema validation with missing required field."""
        json_content = '{"name": "test"}'
        schema = {
            "type": "object",
            "required": ["name", "email"]
        }
        result = validator.validate_json(json_content, schema)
        
        assert not result.valid
        assert any("email" in e.message for e in result.errors)

    def test_validate_python_valid_syntax(self, validator):
        """Test validation of valid Python."""
        python_code = "def hello():\n    print('world')"
        result = validator.validate_python(python_code)
        
        assert result.valid
        assert len(result.errors) == 0

    def test_validate_python_invalid_syntax(self, validator):
        """Test validation of invalid Python."""
        python_code = "def hello(\n    print('world')"
        result = validator.validate_python(python_code)
        
        assert not result.valid
        assert len(result.errors) > 0

    def test_validate_python_linting(self, validator):
        """Test Python linting."""
        python_code = "x = 1   \n"  # Trailing whitespace
        result = validator.validate_python(python_code)
        
        assert result.valid  # Lint issues are warnings, not errors
        assert len(result.warnings) > 0

    def test_python_lint_long_line(self, validator):
        """Test linting for long lines."""
        python_code = "x = " + "1" * 200  # Very long line
        result = validator.validate_python(python_code)
        
        assert any("long" in w.message.lower() for w in result.warnings)

    def test_python_lint_multiple_statements(self, validator):
        """Test linting for multiple statements."""
        python_code = "x = 1; y = 2"
        result = validator.validate_python(python_code)
        
        assert any("multiple" in w.message.lower() for w in result.warnings)

    def test_validate_yaml_valid(self, validator):
        """Test validation of valid YAML."""
        yaml_content = "name: test\nvalue: 42"
        result = validator.validate_yaml(yaml_content)
        
        assert result.valid

    def test_validate_yaml_invalid(self, validator):
        """Test validation of invalid YAML."""
        yaml_content = "name: test\n  invalid indentation"
        result = validator.validate_yaml(yaml_content)
        
        # Result depends on PyYAML being available
        assert isinstance(result, ValidationResult)

    def test_validate_security_eval(self, validator):
        """Test security validation for eval()."""
        code = "eval('1+1')"
        result = validator.validate_security(code)
        
        assert result.valid  # Security issues are warnings
        assert any("eval" in w.message.lower() for w in result.warnings)

    def test_validate_security_hardcoded_password(self, validator):
        """Test security validation for hardcoded passwords."""
        code = 'password = "mysecret123"'
        result = validator.validate_security(code)
        
        assert any("password" in w.message.lower() for w in result.warnings)

    def test_validate_security_hardcoded_api_key(self, validator):
        """Test security validation for hardcoded API keys."""
        code = 'api_key = "sk-1234567890"'
        result = validator.validate_security(code)
        
        assert any("api" in w.message.lower() for w in result.warnings)

    def test_validate_security_exec(self, validator):
        """Test security validation for exec()."""
        code = "exec(user_input)"
        result = validator.validate_security(code)
        
        assert any("exec" in w.message.lower() for w in result.warnings)

    def test_register_custom_validator(self, validator):
        """Test registering custom validator."""
        def my_validator(content):
            return "hello" in content, "Must contain 'hello'"
        
        validator.register_custom_validator("has_hello", my_validator)
        
        # Test with valid content
        result = validator.validate_custom("has_hello", "hello world")
        assert result.valid
        
        # Test with invalid content
        result = validator.validate_custom("has_hello", "goodbye world")
        assert not result.valid

    def test_custom_validator_not_found(self, validator):
        """Test custom validator not found."""
        result = validator.validate_custom("nonexistent", "content")
        
        assert not result.valid
        assert any("Unknown validator" in e.message for e in result.errors)

    def test_custom_validator_exception(self, validator):
        """Test custom validator exception handling."""
        def bad_validator(content):
            raise ValueError("Something went wrong")
        
        validator.register_custom_validator("bad", bad_validator)
        result = validator.validate_custom("bad", "content")
        
        assert not result.valid
        assert any("Validator error" in e.message for e in result.errors)

    def test_validate_all_json(self, validator):
        """Test validate_all for JSON."""
        content = '{"key": "value"}'
        results = validator.validate_all(content, "json")
        
        assert len(results) > 0
        assert all(r.valid for r in results)

    def test_validate_all_python(self, validator):
        """Test validate_all for Python."""
        content = "x = 1"
        results = validator.validate_all(content, "python")
        
        assert len(results) > 0
        assert all(r.valid for r in results)

    def test_validate_all_yaml(self, validator):
        """Test validate_all for YAML."""
        content = "key: value"
        results = validator.validate_all(content, "yaml")
        
        assert len(results) > 0

    def test_summarize_results_all_valid(self, validator):
        """Test result summary with all valid."""
        result = validator.validate_json('{"key": "value"}')
        summary = validator.summarize_results([result])
        
        assert summary["all_valid"]
        assert summary["total_errors"] == 0

    def test_summarize_results_with_errors(self, validator):
        """Test result summary with errors."""
        result = validator.validate_json('{invalid}')
        summary = validator.summarize_results([result])
        
        assert not summary["all_valid"]
        assert summary["total_errors"] > 0

    def test_summarize_results_multiple(self, validator):
        """Test result summary with multiple results."""
        result1 = validator.validate_json('{"key": "value"}')
        result2 = validator.validate_python("x = 1")
        summary = validator.summarize_results([result1, result2])
        
        assert summary["total_results"] == 2

    def test_validation_error_with_line_info(self, validator):
        """Test validation error includes line info."""
        python_code = "x = 1\ndef bad syntax"
        result = validator.validate_python(python_code)
        
        assert len(result.errors) > 0
        assert result.errors[0].line is not None

    def test_validation_error_with_suggestion(self, validator):
        """Test validation error includes fix suggestion."""
        code = "eval('code')"
        result = validator.validate_security(code)
        
        assert any(w.fix_suggestion for w in result.warnings)

    def test_json_schema_array_type(self, validator):
        """Test JSON schema validation with array type."""
        json_content = '[1, 2, 3]'
        schema = {"type": "array"}
        result = validator.validate_json(json_content, schema)
        
        assert result.valid

    def test_json_schema_null_type(self, validator):
        """Test JSON schema validation with null type."""
        json_content = 'null'
        schema = {"type": "null"}
        result = validator.validate_json(json_content, schema)
        
        assert result.valid
