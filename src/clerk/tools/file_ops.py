"""
File Operations — Tools for Working with the Filesystem

These are the core tools that Clerk uses to interact with files.
Every operation checks permissions before executing.

Tools registered here:
- list_directory: List contents of a directory
- read_file: Read a file's contents
- create_file: Create a new file with content
- move_file: Move or rename a file
- delete_file: Delete a file (requires explicit permission)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clerk.tools.registry import ToolRegistry

from clerk.core.permissions import AccessLevel

logger = logging.getLogger(__name__)


def register_file_tools(registry: ToolRegistry):
    """
    Register all file operation tools with the tool registry.
    
    This function is called by ToolRegistry._register_builtin_tools().
    Each tool is registered with its name, description, parameter schema,
    and handler function.
    """
    permissions = registry.permissions

    # -------------------------------------------------------------------
    # list_directory
    # -------------------------------------------------------------------
    async def handle_list_directory(args: dict) -> str:
        """List the contents of a directory."""
        path = args.get("path", "")

        # Permission check
        check = permissions.check_path_access(path, AccessLevel.READ)
        if not check.allowed:
            raise PermissionError(check.reason)

        op_check = permissions.check_operation("list_directory")
        if not op_check.allowed:
            raise PermissionError(op_check.reason)

        target = Path(path)
        if not target.exists():
            raise FileNotFoundError(f"Directory does not exist: {path}")
        if not target.is_dir():
            return f"Error: {path} is not a directory"

        entries = []
        for item in sorted(target.iterdir()):
            item_type = "DIR " if item.is_dir() else "FILE"
            size = ""
            if item.is_file():
                size = f" ({item.stat().st_size:,} bytes)"
            entries.append(f"  {item_type}  {item.name}{size}")

        if not entries:
            return f"Directory is empty: {path}"

        header = f"Contents of {path} ({len(entries)} items):"
        return header + "\n" + "\n".join(entries)

    registry.register(
        name="list_directory",
        description="List the contents of a directory. Shows files and subdirectories with sizes.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The absolute path to the directory to list",
                },
            },
            "required": ["path"],
        },
        handler=handle_list_directory,
    )

    # -------------------------------------------------------------------
    # read_file
    # -------------------------------------------------------------------
    async def handle_read_file(args: dict) -> str:
        """Read the contents of a file."""
        path = args.get("path", "")

        # Permission checks
        check = permissions.check_path_access(path, AccessLevel.READ)
        if not check.allowed:
            raise PermissionError(check.reason)

        op_check = permissions.check_operation("read_file")
        if not op_check.allowed:
            raise PermissionError(op_check.reason)

        type_check = permissions.check_file_type(path, for_write=False)
        if not type_check.allowed:
            raise PermissionError(type_check.reason)

        target = Path(path)
        if not target.exists():
            raise FileNotFoundError(f"File does not exist: {path}")
        if not target.is_file():
            return f"Error: {path} is not a file"

        # Size check
        file_size = target.stat().st_size
        size_check = permissions.check_file_size(file_size, for_write=False)
        if not size_check.allowed:
            return f"Error: {size_check.reason}"

        content = target.read_text(encoding="utf-8", errors="replace")
        return f"Contents of {path} ({file_size:,} bytes):\n\n{content}"

    registry.register(
        name="read_file",
        description="Read the text contents of a file. Returns the file content as a string.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The absolute path to the file to read",
                },
            },
            "required": ["path"],
        },
        handler=handle_read_file,
    )

    # -------------------------------------------------------------------
    # create_file
    # -------------------------------------------------------------------
    async def handle_create_file(args: dict) -> str:
        """Create a new file with the given content."""
        path = args.get("path", "")
        content = args.get("content", "")

        # Permission checks
        check = permissions.check_path_access(path, AccessLevel.READ_WRITE)
        if not check.allowed:
            raise PermissionError(check.reason)

        op_check = permissions.check_operation("create_file")
        if not op_check.allowed:
            raise PermissionError(op_check.reason)

        type_check = permissions.check_file_type(path, for_write=True)
        if not type_check.allowed:
            raise PermissionError(type_check.reason)

        # Size check
        content_size = len(content.encode("utf-8"))
        size_check = permissions.check_file_size(content_size, for_write=True)
        if not size_check.allowed:
            return f"Error: {size_check.reason}"

        target = Path(path)

        # Don't overwrite existing files without explicit intent
        if target.exists():
            return f"Error: File already exists: {path}. Use modify or move instead."

        # Create parent directories if needed
        target.parent.mkdir(parents=True, exist_ok=True)

        target.write_text(content, encoding="utf-8")
        logger.info(f"Created file: {path} ({content_size:,} bytes)")
        return f"File created successfully: {path} ({content_size:,} bytes)"

    registry.register(
        name="create_file",
        description="Create a new file with the specified content. Will not overwrite existing files.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The absolute path for the new file",
                },
                "content": {
                    "type": "string",
                    "description": "The text content to write to the file",
                },
            },
            "required": ["path", "content"],
        },
        handler=handle_create_file,
    )

    # -------------------------------------------------------------------
    # move_file
    # -------------------------------------------------------------------
    async def handle_move_file(args: dict) -> str:
        """Move or rename a file."""
        source = args.get("source", "")
        destination = args.get("destination", "")

        # Permission checks — need FULL access on source, WRITE on destination
        src_check = permissions.check_path_access(source, AccessLevel.FULL)
        if not src_check.allowed:
            raise PermissionError(f"Source: {src_check.reason}")

        dst_check = permissions.check_path_access(destination, AccessLevel.READ_WRITE)
        if not dst_check.allowed:
            raise PermissionError(f"Destination: {dst_check.reason}")

        op_check = permissions.check_operation("move_file")
        if not op_check.allowed:
            raise PermissionError(op_check.reason)

        src_path = Path(source)
        dst_path = Path(destination)

        if not src_path.exists():
            raise FileNotFoundError(f"Source does not exist: {source}")

        if dst_path.exists():
            return f"Error: Destination already exists: {destination}"

        # Create destination directory if needed
        dst_path.parent.mkdir(parents=True, exist_ok=True)

        src_path.rename(dst_path)
        logger.info(f"Moved file: {source} → {destination}")
        return f"File moved: {source} → {destination}"

    registry.register(
        name="move_file",
        description="Move or rename a file from source path to destination path.",
        parameters={
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "The current absolute path of the file",
                },
                "destination": {
                    "type": "string",
                    "description": "The new absolute path for the file",
                },
            },
            "required": ["source", "destination"],
        },
        handler=handle_move_file,
    )

    # -------------------------------------------------------------------
    # delete_file
    # -------------------------------------------------------------------
    async def handle_delete_file(args: dict) -> str:
        """Delete a file (requires explicit permission)."""
        path = args.get("path", "")

        # Permission checks — most restrictive
        check = permissions.check_path_access(path, AccessLevel.FULL)
        if not check.allowed:
            raise PermissionError(check.reason)

        op_check = permissions.check_operation("delete_file")
        if not op_check.allowed:
            raise PermissionError(op_check.reason)

        target = Path(path)
        if not target.exists():
            raise FileNotFoundError(f"File does not exist: {path}")

        if target.is_dir():
            return "Error: Cannot delete directories. Only files can be deleted."

        file_size = target.stat().st_size
        target.unlink()
        logger.info(f"Deleted file: {path} ({file_size:,} bytes)")
        return f"File deleted: {path} ({file_size:,} bytes)"

    registry.register(
        name="delete_file",
        description="Delete a file. This operation requires full access permission and delete_file must be enabled in config.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The absolute path to the file to delete",
                },
            },
            "required": ["path"],
        },
        handler=handle_delete_file,
    )
