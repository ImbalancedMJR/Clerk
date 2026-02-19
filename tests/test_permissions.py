"""
Tests for the Permission System

These tests verify that the permission system correctly:
- Allows access to permitted paths
- Denies access to forbidden paths
- Checks file type restrictions
- Enforces operation permissions
- Handles edge cases (nonexistent paths, boundary sizes)

Run with: pytest tests/test_permissions.py -v
"""

import pytest
from clerk.core.permissions import PermissionManager, AccessLevel, PermissionCheck


# ---------------------------------------------------------------------------
# Test Configuration
# ---------------------------------------------------------------------------

SAMPLE_CONFIG = {
    "paths": {
        "workspace": {
            "path": "D:/workspace",
            "access": "full",
            "description": "Test workspace",
        },
        "readonly": {
            "path": "D:/readonly",
            "access": "read",
            "description": "Read-only area",
        },
    },
    "denied_paths": {
        "paths": ["*/.git", "*/.env"],
    },
    "file_types": {
        "readable": [".txt", ".md", ".py"],
        "writable": [".txt", ".md"],
        "forbidden": [".exe", ".bat"],
    },
    "operations": {
        "list_directory": True,
        "read_file": True,
        "create_file": True,
        "delete_file": False,
        "max_read_size_bytes": 1_000_000,
        "max_write_size_bytes": 500_000,
    },
}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestPathAccess:
    """Test path permission checks."""

    def setup_method(self):
        self.pm = PermissionManager(SAMPLE_CONFIG)

    def test_allowed_path_full_access(self):
        result = self.pm.check_path_access("D:/workspace/file.txt", AccessLevel.FULL)
        assert result.allowed

    def test_allowed_path_read_access(self):
        result = self.pm.check_path_access("D:/readonly/file.txt", AccessLevel.READ)
        assert result.allowed

    def test_readonly_denies_write(self):
        result = self.pm.check_path_access("D:/readonly/file.txt", AccessLevel.READ_WRITE)
        assert not result.allowed

    def test_unknown_path_denied(self):
        result = self.pm.check_path_access("C:/secrets/file.txt", AccessLevel.READ)
        assert not result.allowed

    def test_denied_pattern_overrides(self):
        result = self.pm.check_path_access("D:/workspace/.git/config", AccessLevel.READ)
        assert not result.allowed


class TestFileTypes:
    """Test file type restriction checks."""

    def setup_method(self):
        self.pm = PermissionManager(SAMPLE_CONFIG)

    def test_readable_extension(self):
        result = self.pm.check_file_type("file.txt", for_write=False)
        assert result.allowed

    def test_writable_extension(self):
        result = self.pm.check_file_type("file.md", for_write=True)
        assert result.allowed

    def test_forbidden_extension(self):
        result = self.pm.check_file_type("virus.exe", for_write=False)
        assert not result.allowed

    def test_unrecognized_extension_read(self):
        result = self.pm.check_file_type("data.xlsx", for_write=False)
        assert not result.allowed


class TestOperations:
    """Test operation permission checks."""

    def setup_method(self):
        self.pm = PermissionManager(SAMPLE_CONFIG)

    def test_enabled_operation(self):
        result = self.pm.check_operation("read_file")
        assert result.allowed

    def test_disabled_operation(self):
        result = self.pm.check_operation("delete_file")
        assert not result.allowed

    def test_unknown_operation(self):
        result = self.pm.check_operation("format_disk")
        assert not result.allowed


class TestFileSizes:
    """Test file size limit checks."""

    def setup_method(self):
        self.pm = PermissionManager(SAMPLE_CONFIG)

    def test_within_read_limit(self):
        result = self.pm.check_file_size(500_000, for_write=False)
        assert result.allowed

    def test_exceeds_read_limit(self):
        result = self.pm.check_file_size(2_000_000, for_write=False)
        assert not result.allowed

    def test_within_write_limit(self):
        result = self.pm.check_file_size(100_000, for_write=True)
        assert result.allowed

    def test_exceeds_write_limit(self):
        result = self.pm.check_file_size(600_000, for_write=True)
        assert not result.allowed
