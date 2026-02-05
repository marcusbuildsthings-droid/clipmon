"""Clipboard operations with history tracking."""

import json
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

import pyperclip


def get_data_dir() -> Path:
    """Get the data directory for clipmon."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")))
    elif os.name == "posix":
        if "darwin" in os.uname().sysname.lower():
            base = Path.home() / "Library" / "Application Support"
        else:
            base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    else:
        base = Path.home()
    
    data_dir = base / "clipmon"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_db_path() -> Path:
    """Get the database file path."""
    return get_data_dir() / "history.db"


def init_db(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Initialize the SQLite database."""
    if db_path is None:
        db_path = get_db_path()
    
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    
    conn.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            timestamp REAL NOT NULL,
            source TEXT DEFAULT 'unknown'
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_timestamp ON history(timestamp DESC)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_hash ON history(content_hash)
    """)
    conn.commit()
    return conn


def content_hash(content: str) -> str:
    """Generate a simple hash for content deduplication."""
    import hashlib
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def get_clipboard() -> str:
    """Get current clipboard content."""
    try:
        return pyperclip.paste() or ""
    except Exception:
        return ""


def set_clipboard(content: str) -> bool:
    """Set clipboard content."""
    try:
        pyperclip.copy(content)
        return True
    except Exception:
        return False


def add_to_history(content: str, source: str = "manual", conn: Optional[sqlite3.Connection] = None) -> int:
    """Add content to history. Returns the ID of the new entry."""
    if not content.strip():
        return -1
    
    close_conn = False
    if conn is None:
        conn = init_db()
        close_conn = True
    
    try:
        h = content_hash(content)
        
        # Check if this exact content already exists as the most recent entry
        cursor = conn.execute(
            "SELECT id FROM history WHERE content_hash = ? ORDER BY timestamp DESC LIMIT 1",
            (h,)
        )
        existing = cursor.fetchone()
        if existing:
            # Update timestamp of existing entry
            conn.execute(
                "UPDATE history SET timestamp = ? WHERE id = ?",
                (time.time(), existing["id"])
            )
            conn.commit()
            return existing["id"]
        
        # Insert new entry
        cursor = conn.execute(
            "INSERT INTO history (content, content_hash, timestamp, source) VALUES (?, ?, ?, ?)",
            (content, h, time.time(), source)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        if close_conn:
            conn.close()


def get_history(limit: int = 20, search: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    """Get clipboard history."""
    close_conn = False
    if conn is None:
        conn = init_db()
        close_conn = True
    
    try:
        if search:
            cursor = conn.execute(
                "SELECT id, content, timestamp, source FROM history WHERE content LIKE ? ORDER BY timestamp DESC LIMIT ?",
                (f"%{search}%", limit)
            )
        else:
            cursor = conn.execute(
                "SELECT id, content, timestamp, source FROM history ORDER BY timestamp DESC LIMIT ?",
                (limit,)
            )
        
        results = []
        for row in cursor:
            results.append({
                "id": row["id"],
                "content": row["content"],
                "timestamp": row["timestamp"],
                "datetime": datetime.fromtimestamp(row["timestamp"]).isoformat(),
                "source": row["source"],
                "preview": row["content"][:100] + ("..." if len(row["content"]) > 100 else "")
            })
        return results
    finally:
        if close_conn:
            conn.close()


def get_entry(entry_id: int, conn: Optional[sqlite3.Connection] = None) -> Optional[Dict[str, Any]]:
    """Get a specific history entry."""
    close_conn = False
    if conn is None:
        conn = init_db()
        close_conn = True
    
    try:
        cursor = conn.execute(
            "SELECT id, content, timestamp, source FROM history WHERE id = ?",
            (entry_id,)
        )
        row = cursor.fetchone()
        if row:
            return {
                "id": row["id"],
                "content": row["content"],
                "timestamp": row["timestamp"],
                "datetime": datetime.fromtimestamp(row["timestamp"]).isoformat(),
                "source": row["source"]
            }
        return None
    finally:
        if close_conn:
            conn.close()


def delete_entry(entry_id: int, conn: Optional[sqlite3.Connection] = None) -> bool:
    """Delete a history entry."""
    close_conn = False
    if conn is None:
        conn = init_db()
        close_conn = True
    
    try:
        cursor = conn.execute("DELETE FROM history WHERE id = ?", (entry_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        if close_conn:
            conn.close()


def clear_history(conn: Optional[sqlite3.Connection] = None) -> int:
    """Clear all history. Returns number of entries deleted."""
    close_conn = False
    if conn is None:
        conn = init_db()
        close_conn = True
    
    try:
        cursor = conn.execute("DELETE FROM history")
        conn.commit()
        return cursor.rowcount
    finally:
        if close_conn:
            conn.close()


def get_stats(conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """Get statistics about the clipboard history."""
    close_conn = False
    if conn is None:
        conn = init_db()
        close_conn = True
    
    try:
        cursor = conn.execute("SELECT COUNT(*) as count FROM history")
        count = cursor.fetchone()["count"]
        
        cursor = conn.execute("SELECT MIN(timestamp) as oldest, MAX(timestamp) as newest FROM history")
        row = cursor.fetchone()
        oldest = row["oldest"]
        newest = row["newest"]
        
        cursor = conn.execute("SELECT SUM(LENGTH(content)) as total_size FROM history")
        total_size = cursor.fetchone()["total_size"] or 0
        
        return {
            "total_entries": count,
            "oldest": datetime.fromtimestamp(oldest).isoformat() if oldest else None,
            "newest": datetime.fromtimestamp(newest).isoformat() if newest else None,
            "total_size_bytes": total_size,
            "db_path": str(get_db_path())
        }
    finally:
        if close_conn:
            conn.close()
