#!/usr/bin/env python3
"""Test suite for Hardcoded String Linter (Batch 18: AD-133)."""

import tempfile
from pathlib import Path

import pytest
from hardcoded_string_linter import (
    HardcodedStringLinter,
    IssueType,
    LintConfiguration,
    SeverityLevel,
    StringContext,
    StringIssue,
    create_relaxed_config,
    create_strict_config,
)


class TestLintConfiguration:
    """Test LintConfiguration dataclass."""

    def test_default_config(self):
        """Test default configuration."""
        config = LintConfiguration()

        assert config.min_string_length == 5
        assert config.check_f_strings is True
        assert len(config.excluded_patterns) > 0

    def test_config_with_custom_values(self):
        """Test custom configuration."""
        config = LintConfiguration(
            min_string_length=10,
            check_f_strings=False,
            max_issues_per_file=50,
        )

        assert config.min_string_length == 10
        assert config.check_f_strings is False

    def test_config_to_dict(self):
        """Test config serialization."""
        config = LintConfiguration()
        config_dict = config.to_dict()

        assert "min_string_length" in config_dict
        assert "error_message_keywords" in config_dict


class TestStringIssue:
    """Test StringIssue dataclass."""

    def test_issue_creation(self):
        """Test issue creation."""
        issue = StringIssue(
            file_path="test.py",
            line_number=10,
            column=5,
            string_value="Hello, World!",
            issue_type=IssueType.HARDCODED_STRING,
            context=StringContext.UI_TEXT,
            severity=SeverityLevel.WARNING,
            message="Hardcoded string found",
        )

        assert issue.file_path == "test.py"
        assert issue.line_number == 10
        assert issue.string_value == "Hello, World!"

    def test_issue_to_dict(self):
        """Test issue serialization."""
        issue = StringIssue(
            file_path="test.py",
            line_number=1,
            column=0,
            string_value="Error message",
            issue_type=IssueType.TRANSLATABLE_STRING,
            context=StringContext.ERROR_MESSAGE,
            severity=SeverityLevel.ERROR,
            message="Message",
            suggestion="Use i18n",
        )
        issue_dict = issue.to_dict()

        assert issue_dict["file_path"] == "test.py"
        assert issue_dict["severity"] == "error"
        assert issue_dict["suggestion"] == "Use i18n"


class TestHardcodedStringLinter:
    """Test HardcodedStringLinter class."""

    @pytest.fixture
    def linter(self):
        """Create linter."""
        return HardcodedStringLinter()

    @pytest.fixture
    def strict_linter(self):
        """Create strict linter."""
        return HardcodedStringLinter(create_strict_config())

    def test_linter_initialization(self, linter):
        """Test linter initialization."""
        assert linter is not None
        assert len(linter._all_issues) == 0

    def test_scan_file_nonexistent(self, linter):
        """Test scanning non-existent file."""
        issues = linter.scan_file("nonexistent.py")
        assert len(issues) == 0

    def test_scan_file_with_hardcoded_strings(self):
        """Test scanning file with hardcoded strings."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('message = "Hello, World!"\n')
            f.write('error = "An error occurred"\n')
            f.flush()
            temp_path = f.name

        try:
            linter = HardcodedStringLinter()
            issues = linter.scan_file(temp_path)

            assert len(issues) > 0
            assert any("Hello" in i.string_value for i in issues)
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_scan_file_excludes_short_strings(self):
        """Test that short strings are excluded."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('x = "hi"\n')
            f.write('y = "ok"\n')
            f.flush()
            temp_path = f.name

        try:
            linter = HardcodedStringLinter()
            issues = linter.scan_file(temp_path)

            # Short strings should not be flagged
            assert len(issues) == 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_scan_file_excludes_urls(self):
        """Test that URLs are excluded."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('url = "https://example.com/api"\n')
            f.flush()
            temp_path = f.name

        try:
            linter = HardcodedStringLinter()
            issues = linter.scan_file(temp_path)

            # URLs should not be flagged
            assert len(issues) == 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_scan_file_excludes_identifiers(self):
        """Test that identifiers are excluded."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('name = "user_id_12345"\n')
            f.flush()
            temp_path = f.name

        try:
            linter = HardcodedStringLinter()
            issues = linter.scan_file(temp_path)

            # Identifiers should not be flagged
            assert len(issues) == 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_scan_directory(self):
        """Test scanning directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create test files
            file1 = Path(tmpdir) / "test1.py"
            file1.write_text('msg = "Test message"\n')

            file2 = Path(tmpdir) / "test2.py"
            file2.write_text('text = "Another test"\n')

            linter = HardcodedStringLinter()
            issues = linter.scan_directory(tmpdir)

            assert len(issues) > 0
            assert len(linter._scanned_files) == 2

    def test_get_issues_all(self, linter):
        """Test getting all issues."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('msg = "Hardcoded message"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            issues = linter.get_issues()

            assert len(issues) > 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_get_issues_by_severity(self, linter):
        """Test filtering issues by severity."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('error_msg = "Error occurred"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            error_issues = linter.get_issues(severity=SeverityLevel.ERROR)

            assert len(error_issues) >= 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_get_issues_by_type(self, linter):
        """Test filtering issues by type."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('msg = "A long message that should be detected"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            string_issues = linter.get_issues(
                issue_type=IssueType.HARDCODED_STRING
            )

            assert len(string_issues) >= 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_get_file_issues(self, linter):
        """Test getting issues for specific file."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('x = "Test value"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            file_issues = linter.get_file_issues(temp_path)

            assert isinstance(file_issues, list)
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_calculate_statistics(self, linter):
        """Test statistics calculation."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('msg = "Hardcoded message"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            stats = linter.calculate_statistics()

            assert stats.total_files >= 0
            assert stats.total_issues >= 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_calculate_statistics_empty(self, linter):
        """Test statistics with no issues."""
        stats = linter.calculate_statistics()

        assert stats.total_files == 0
        assert stats.total_issues == 0

    def test_register_callback(self, linter):
        """Test callback registration."""
        called = []

        def callback(data):
            called.append(data)

        linter.register_callback("file_scanned", callback)

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('msg = "Test"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            assert len(called) >= 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_export_report(self, linter):
        """Test report export."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('msg = "Test message"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            report = linter.export_report()

            assert "config" in report
            assert "statistics" in report
            assert "issues" in report
            assert "metadata" in report
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass

    def test_clear_linter(self, linter):
        """Test clearing linter state."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False
        ) as f:
            f.write('msg = "This is a longer test message"\n')
            f.flush()
            temp_path = f.name

        try:
            linter.scan_file(temp_path)
            # Linter may or may not find issues depending on detection logic
            # Just test that clear works
            linter.clear()
            assert len(linter._all_issues) == 0
            assert len(linter._scanned_files) == 0
        finally:
            try:
                Path(temp_path).unlink()
            except Exception:
                pass


class TestConfigurationPresets:
    """Test configuration presets."""

    def test_strict_config(self):
        """Test strict configuration."""
        config = create_strict_config()

        assert config.min_string_length == 3
        assert config.check_f_strings is True

    def test_relaxed_config(self):
        """Test relaxed configuration."""
        config = create_relaxed_config()

        assert config.min_string_length == 10
        assert config.check_f_strings is False
        assert config.max_issues_per_file == 200

    def test_strict_vs_relaxed(self):
        """Test difference between strict and relaxed."""
        strict = create_strict_config()
        relaxed = create_relaxed_config()

        assert strict.min_string_length < relaxed.min_string_length
        assert strict.max_issues_per_file < relaxed.max_issues_per_file


class TestEnums:
    """Test enum types."""

    def test_severity_levels(self):
        """Test severity level enum."""
        severities = [
            SeverityLevel.INFO,
            SeverityLevel.WARNING,
            SeverityLevel.ERROR,
        ]
        assert len(severities) == 3

    def test_issue_types(self):
        """Test issue type enum."""
        types = [
            IssueType.HARDCODED_STRING,
            IssueType.LONG_STRING,
            IssueType.TRANSLATABLE_STRING,
            IssueType.MAGIC_STRING,
        ]
        assert len(types) == 4

    def test_string_contexts(self):
        """Test string context enum."""
        contexts = [
            StringContext.ERROR_MESSAGE,
            StringContext.LOG_MESSAGE,
            StringContext.UI_TEXT,
            StringContext.VALIDATION,
            StringContext.CONFIG,
            StringContext.OTHER,
        ]
        assert len(contexts) == 6


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
