"""
Index Tools — Managing the Knowledge Index

These tools allow the Brain to interact with Clerk's growing
file index. The index stores metadata, summaries, and embeddings
for files that Clerk works with.

Tools registered here:
- index_file: Add or update a file in the index
- search_index: Semantic search across indexed files
- get_file_summary: Get the stored summary of a file
- index_stats: Show index statistics
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clerk.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


def register_index_tools(registry: ToolRegistry):
    """
    Register all index operation tools with the tool registry.
    """
    index = registry.index

    # -------------------------------------------------------------------
    # index_file
    # -------------------------------------------------------------------
    async def handle_index_file(args: dict) -> str:
        """Add or update a file in the knowledge index."""
        path = args.get("path", "")

        target = Path(path)
        if not target.exists():
            return f"Error: File does not exist: {path}"
        if not target.is_file():
            return f"Error: Not a file: {path}"

        # TODO: Read file, generate summary (via local LLM),
        #       generate embedding, store in index
        result = await index.add_file(path)
        return result

    registry.register(
        name="index_file",
        description="Add or update a file in the knowledge index. Creates a summary and embedding for semantic search.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The absolute path to the file to index",
                },
            },
            "required": ["path"],
        },
        handler=handle_index_file,
    )

    # -------------------------------------------------------------------
    # search_index
    # -------------------------------------------------------------------
    async def handle_search_index(args: dict) -> str:
        """Search the index for relevant files."""
        query = args.get("query", "")
        max_results = args.get("max_results", 5)

        results = await index.search(query, max_results=max_results)
        return results

    registry.register(
        name="search_index",
        description="Search the file index for documents relevant to a query. Uses semantic search (meaning-based, not just keywords).",
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query — what kind of content you're looking for",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default: 5)",
                },
            },
            "required": ["query"],
        },
        handler=handle_search_index,
    )

    # -------------------------------------------------------------------
    # get_file_summary
    # -------------------------------------------------------------------
    async def handle_get_file_summary(args: dict) -> str:
        """Get the stored summary of a file from the index."""
        path = args.get("path", "")
        summary = await index.get_summary(path)
        return summary

    registry.register(
        name="get_file_summary",
        description="Get the stored summary of a file from the knowledge index. Returns the summary if the file has been indexed.",
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The absolute path to the file to get the summary for",
                },
            },
            "required": ["path"],
        },
        handler=handle_get_file_summary,
    )

    # -------------------------------------------------------------------
    # index_stats
    # -------------------------------------------------------------------
    async def handle_index_stats(args: dict) -> str:
        """Show statistics about the knowledge index."""
        stats = await index.get_stats()
        return stats

    registry.register(
        name="index_stats",
        description="Show statistics about the knowledge index: number of files indexed, total size, last update time.",
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
        handler=handle_index_stats,
    )
