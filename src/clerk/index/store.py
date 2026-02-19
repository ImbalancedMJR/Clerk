"""
Index Store — SQLite + ChromaDB Storage

This module manages Clerk's growing knowledge index.
It combines two storage backends:

1. SQLite — structured metadata (file paths, summaries, dates, tags)
   Fast, reliable, built into Python. Used for exact lookups.

2. ChromaDB — vector embeddings for semantic search
   Finds files by meaning, not just keywords.

The index grows passively: every time Clerk reads or creates a file,
it gets added to the index automatically (if auto_index is enabled).

Database Schema (SQLite):
    files:
        - id:           INTEGER PRIMARY KEY
        - path:         TEXT UNIQUE      (absolute file path)
        - filename:     TEXT             (just the name)
        - extension:    TEXT             (file extension)
        - size_bytes:   INTEGER          (file size)
        - modified_at:  TEXT             (file modification time, ISO format)
        - indexed_at:   TEXT             (when we indexed it, ISO format)
        - summary:      TEXT             (short description of contents)
        - content_hash: TEXT             (SHA-256 of content, to detect changes)
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)


class IndexStore:
    """
    Manages the file knowledge index.
    
    Combines SQLite for structured data and ChromaDB for semantic search.
    
    Parameters
    ----------
    config : dict
        The [settings] section from settings.toml
    """

    def __init__(self, config: dict):
        self.config = config
        self.data_dir = Path(config.get("app", {}).get("data_dir", "./data"))
        self.db_path = self.data_dir / "index.db"

        # Ensure data directory exists
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Initialize SQLite
        self._init_db()

        # ChromaDB will be initialized lazily (on first semantic search)
        self._chroma_collection = None

        logger.info(f"Index store initialized at {self.db_path}")

    def _init_db(self):
        """Create the SQLite database and tables if they don't exist."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS files (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                path         TEXT UNIQUE NOT NULL,
                filename     TEXT NOT NULL,
                extension    TEXT,
                size_bytes   INTEGER,
                modified_at  TEXT,
                indexed_at   TEXT NOT NULL,
                summary      TEXT,
                content_hash TEXT
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_files_path ON files(path)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_files_extension ON files(extension)
        """)

        conn.commit()
        conn.close()

    def _get_conn(self) -> sqlite3.Connection:
        """Get a database connection with row factory."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    # -------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------

    async def add_file(self, path: str) -> str:
        """
        Add or update a file in the index.
        
        Reads the file, computes hash, stores metadata.
        Summary generation will be added when the local LLM is connected.
        
        Parameters
        ----------
        path : str
            Absolute path to the file
            
        Returns
        -------
        str
            Status message about the indexing operation
        """
        target = Path(path).resolve()

        if not target.exists():
            return f"Error: File does not exist: {path}"
        if not target.is_file():
            return f"Error: Not a file: {path}"

        # Read file content for hashing
        try:
            content = target.read_bytes()
        except Exception as e:
            return f"Error reading file: {e}"

        content_hash = hashlib.sha256(content).hexdigest()
        stat = target.stat()
        now = datetime.now(timezone.utc).isoformat()

        conn = self._get_conn()
        cursor = conn.cursor()

        # Check if file is already indexed
        existing = cursor.execute(
            "SELECT content_hash FROM files WHERE path = ?",
            (str(target),)
        ).fetchone()

        if existing and existing["content_hash"] == content_hash:
            conn.close()
            return f"File already indexed and unchanged: {target.name}"

        # TODO: Generate summary using local LLM
        summary = f"[Auto-indexed] {target.name} ({stat.st_size:,} bytes)"

        # Insert or update
        cursor.execute("""
            INSERT INTO files (path, filename, extension, size_bytes, 
                             modified_at, indexed_at, summary, content_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                size_bytes = excluded.size_bytes,
                modified_at = excluded.modified_at,
                indexed_at = excluded.indexed_at,
                summary = excluded.summary,
                content_hash = excluded.content_hash
        """, (
            str(target),
            target.name,
            target.suffix.lower(),
            stat.st_size,
            datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            now,
            summary,
            content_hash,
        ))

        conn.commit()
        conn.close()

        action = "Re-indexed" if existing else "Indexed"
        logger.info(f"{action}: {target.name}")
        return f"{action} successfully: {target.name}"

    async def search(self, query: str, max_results: int = 5) -> str:
        """
        Search the index for relevant files.
        
        Currently uses simple text matching on filenames and summaries.
        Semantic search via ChromaDB will be added in a future iteration.
        
        Parameters
        ----------
        query : str
            The search query
        max_results : int
            Maximum number of results
            
        Returns
        -------
        str
            Formatted search results
        """
        conn = self._get_conn()

        # Simple text search for now (semantic search via ChromaDB comes later)
        results = conn.execute("""
            SELECT path, filename, summary, size_bytes, indexed_at
            FROM files
            WHERE filename LIKE ? OR summary LIKE ?
            ORDER BY indexed_at DESC
            LIMIT ?
        """, (f"%{query}%", f"%{query}%", max_results)).fetchall()

        conn.close()

        if not results:
            return f"No files found matching: {query}"

        lines = [f"Search results for '{query}' ({len(results)} found):"]
        for row in results:
            lines.append(
                f"  • {row['filename']} — {row['summary']}\n"
                f"    Path: {row['path']}\n"
                f"    Size: {row['size_bytes']:,} bytes | "
                f"Indexed: {row['indexed_at']}"
            )
        return "\n".join(lines)

    async def get_summary(self, path: str) -> str:
        """
        Get the stored summary for a file.
        
        Parameters
        ----------
        path : str
            Absolute path to the file
            
        Returns
        -------
        str
            The summary, or a message if not found
        """
        target = str(Path(path).resolve())
        conn = self._get_conn()

        row = conn.execute(
            "SELECT summary, indexed_at FROM files WHERE path = ?",
            (target,)
        ).fetchone()

        conn.close()

        if not row:
            return f"File not in index: {path}. Use index_file to add it."
        return f"Summary of {Path(path).name}:\n{row['summary']}\n(Indexed: {row['indexed_at']})"

    async def get_stats(self) -> str:
        """
        Get statistics about the index.
        
        Returns
        -------
        str
            Formatted statistics summary
        """
        conn = self._get_conn()

        total = conn.execute("SELECT COUNT(*) as count FROM files").fetchone()["count"]
        total_size = conn.execute(
            "SELECT COALESCE(SUM(size_bytes), 0) as total FROM files"
        ).fetchone()["total"]

        # File type breakdown
        types = conn.execute("""
            SELECT extension, COUNT(*) as count 
            FROM files 
            GROUP BY extension 
            ORDER BY count DESC 
            LIMIT 10
        """).fetchall()

        # Most recently indexed
        recent = conn.execute("""
            SELECT filename, indexed_at 
            FROM files 
            ORDER BY indexed_at DESC 
            LIMIT 3
        """).fetchall()

        conn.close()

        lines = [
            f"Index Statistics:",
            f"  Total files indexed: {total}",
            f"  Total size tracked:  {total_size:,} bytes ({total_size / 1024 / 1024:.1f} MB)",
            f"",
            f"  File types:",
        ]
        for t in types:
            lines.append(f"    {t['extension'] or '(no ext)'}: {t['count']} files")

        if recent:
            lines.append(f"")
            lines.append(f"  Recently indexed:")
            for r in recent:
                lines.append(f"    • {r['filename']} ({r['indexed_at']})")

        return "\n".join(lines)
