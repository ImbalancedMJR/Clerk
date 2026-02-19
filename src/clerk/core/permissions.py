"""
Permissions — Enforcement of Access Rules

This module loads permissions from config/permissions.toml and provides
a centralized way to check if any operation is allowed before executing it.

EVERY tool must call PermissionManager.check() before doing anything.
This is the security boundary of the entire system.

Key concepts:
- Paths are normalized to absolute paths for consistent comparison
- Denied paths override allowed paths (deny always wins)
- File type restrictions are checked by extension
- Operation types are checked by name
"""

from __future__ import annotations

import logging
from pathlib import Path
from fnmatch import fnmatch
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------

class AccessLevel(Enum):
    """
    What level of access is granted to a path.
    
    NONE        — no access at all
    READ        — can list and read files
    READ_WRITE  — can list, read, create, and modify files
    FULL        — can also move and delete files
    """
    NONE = "none"
    READ = "read"
    READ_WRITE = "read_write"
    FULL = "full"

    def allows_read(self) -> bool:
        return self in (AccessLevel.READ, AccessLevel.READ_WRITE, AccessLevel.FULL)

    def allows_write(self) -> bool:
        return self in (AccessLevel.READ_WRITE, AccessLevel.FULL)

    def allows_delete(self) -> bool:
        return self == AccessLevel.FULL

    def allows_move(self) -> bool:
        return self == AccessLevel.FULL


@dataclass
class PermissionCheck:
    """
    Result of a permission check.
    
    allowed: whether the operation is permitted
    reason: human-readable explanation (useful for logging and user feedback)
    """
    allowed: bool
    reason: str


# ---------------------------------------------------------------------------
# Permission Manager
# ---------------------------------------------------------------------------

class PermissionManager:
    """
    Centralized permission enforcement.
    
    Loads rules from config and provides check methods that tools use
    before executing any operation.
    
    Usage:
        pm = PermissionManager(config["permissions"])
        result = pm.check_path_access("/some/path", AccessLevel.READ)
        if not result.allowed:
            return f"Permission denied: {result.reason}"
    
    Parameters
    ----------
    config : dict
        The parsed permissions.toml configuration
    """

    def __init__(self, config: dict):
        self.config = config
        self._allowed_paths: dict[str, AccessLevel] = {}
        self._denied_patterns: list[str] = []
        self._readable_extensions: set[str] = set()
        self._writable_extensions: set[str] = set()
        self._forbidden_extensions: set[str] = set()
        self._operations: dict[str, bool] = {}
        self._max_read_size: int = 1_048_576   # 1 MB default
        self._max_write_size: int = 524_288    # 512 KB default

        self._load_config()
        logger.info(
            f"Permissions loaded: {len(self._allowed_paths)} allowed paths, "
            f"{len(self._denied_patterns)} denied patterns"
        )

    def _load_config(self):
        """Parse the permissions config into internal structures."""
        # Load allowed paths
        for key, path_config in self.config.get("paths", {}).items():
            if isinstance(path_config, dict) and "path" in path_config:
                resolved = str(Path(path_config["path"]).resolve())
                access = AccessLevel(path_config.get("access", "read"))
                self._allowed_paths[resolved] = access

        # Load denied patterns
        denied = self.config.get("denied_paths", {})
        self._denied_patterns = denied.get("paths", [])

        # Load file type restrictions
        ft = self.config.get("file_types", {})
        self._readable_extensions = set(ft.get("readable", []))
        self._writable_extensions = set(ft.get("writable", []))
        self._forbidden_extensions = set(ft.get("forbidden", []))

        # Load operation permissions
        self._operations = self.config.get("operations", {})
        self._max_read_size = self._operations.get("max_read_size_bytes", 1_048_576)
        self._max_write_size = self._operations.get("max_write_size_bytes", 524_288)

    # -------------------------------------------------------------------
    # Public Check Methods
    # -------------------------------------------------------------------

    def check_path_access(self, path: str | Path, required: AccessLevel) -> PermissionCheck:
        """
        Check if accessing a path is allowed at the given access level.
        
        Checks in order:
        1. Is the path in a denied pattern? → DENIED
        2. Is the path under an allowed directory? → check access level
        3. Not in any allowed directory? → DENIED
        
        Parameters
        ----------
        path : str or Path
            The filesystem path to check
        required : AccessLevel
            The minimum access level needed (READ, READ_WRITE, or FULL)
            
        Returns
        -------
        PermissionCheck
            Whether the access is allowed and why/why not
        """
        resolved = Path(path).resolve()
        resolved_str = str(resolved)

        # Check denied patterns first (deny always wins)
        for pattern in self._denied_patterns:
            if fnmatch(resolved_str, pattern) or fnmatch(resolved.name, pattern):
                return PermissionCheck(
                    allowed=False,
                    reason=f"Path matches denied pattern: {pattern}",
                )

        # Check if path is under any allowed directory
        for allowed_path, access_level in self._allowed_paths.items():
            if resolved_str.startswith(allowed_path) or resolved_str == allowed_path:
                # Path is under an allowed directory — check access level
                if required == AccessLevel.READ and access_level.allows_read():
                    return PermissionCheck(allowed=True, reason="Read access granted")
                elif required == AccessLevel.READ_WRITE and access_level.allows_write():
                    return PermissionCheck(allowed=True, reason="Write access granted")
                elif required == AccessLevel.FULL and access_level.allows_delete():
                    return PermissionCheck(allowed=True, reason="Full access granted")
                else:
                    return PermissionCheck(
                        allowed=False,
                        reason=f"Path has {access_level.value} access, "
                               f"but {required.value} was requested",
                    )

        return PermissionCheck(
            allowed=False,
            reason=f"Path is not in any allowed directory: {resolved_str}",
        )

    def check_file_type(self, path: str | Path, for_write: bool = False) -> PermissionCheck:
        """
        Check if a file's extension is allowed for the requested operation.
        
        Parameters
        ----------
        path : str or Path
            File path to check
        for_write : bool
            True if writing, False if reading
        """
        ext = Path(path).suffix.lower()

        if ext in self._forbidden_extensions:
            return PermissionCheck(
                allowed=False,
                reason=f"File type {ext} is forbidden",
            )

        if for_write:
            if ext in self._writable_extensions:
                return PermissionCheck(allowed=True, reason=f"Extension {ext} is writable")
            return PermissionCheck(
                allowed=False,
                reason=f"Extension {ext} is not in the writable list",
            )
        else:
            if ext in self._readable_extensions:
                return PermissionCheck(allowed=True, reason=f"Extension {ext} is readable")
            return PermissionCheck(
                allowed=False,
                reason=f"Extension {ext} is not in the readable list",
            )

    def check_operation(self, operation: str) -> PermissionCheck:
        """
        Check if a specific operation type is enabled.
        
        Parameters
        ----------
        operation : str
            Operation name matching keys in permissions.toml [operations],
            e.g. "read_file", "delete_file", "create_directory"
        """
        allowed = self._operations.get(operation, False)
        if allowed:
            return PermissionCheck(allowed=True, reason=f"Operation '{operation}' is enabled")
        return PermissionCheck(
            allowed=False,
            reason=f"Operation '{operation}' is disabled in configuration",
        )

    def check_file_size(self, size_bytes: int, for_write: bool = False) -> PermissionCheck:
        """
        Check if a file size is within limits.
        
        Parameters
        ----------
        size_bytes : int
            Size of the file in bytes
        for_write : bool
            True if writing, False if reading
        """
        limit = self._max_write_size if for_write else self._max_read_size
        if size_bytes <= limit:
            return PermissionCheck(allowed=True, reason="File size within limits")
        return PermissionCheck(
            allowed=False,
            reason=f"File size ({size_bytes:,} bytes) exceeds limit ({limit:,} bytes)",
        )

    def get_allowed_paths_summary(self) -> str:
        """Return a human-readable summary of allowed paths for the system prompt."""
        lines = ["Allowed paths:"]
        for path, access in self._allowed_paths.items():
            lines.append(f"  - {path} ({access.value})")
        return "\n".join(lines)
