"""
SQLite Database Manager (`database/db_manager.py`).
Handles storing, retrieving, and deleting code debugging history and chat logs.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from config import Config


class DatabaseManager:
    """Manages SQLite persistence for debugging sessions and chat history."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        """
        Initialize the database manager and ensure required tables exist.

        Args:
            db_path: Optional custom path to the SQLite database file.
        """
        self.db_path = Path(db_path) if db_path else Config.DATABASE_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Create and return a thread-safe SQLite connection with Row factory."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        """Create the `debug_history` and `chat_messages` tables if they do not exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS debug_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    language TEXT NOT NULL,
                    action_type TEXT NOT NULL DEFAULT 'debug',
                    source_code TEXT NOT NULL,
                    error_message TEXT DEFAULT '',
                    summary TEXT DEFAULT '',
                    corrected_code TEXT DEFAULT '',
                    error_count INTEGER DEFAULT 0,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    message TEXT NOT NULL,
                    language TEXT DEFAULT 'Python',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_debug_record(
        self,
        language: str,
        source_code: str,
        error_message: str,
        result: dict[str, Any],
        action_type: str = "debug",
    ) -> int:
        """
        Save a completed debugging, explanation, or optimization session to SQLite.

        Args:
            language: Programming language name (Python, Java, C, C++).
            source_code: User's submitted source code.
            error_message: Optional compiler/runtime error message provided by user.
            result: Structured result dictionary returned by the AI agent.
            action_type: Type of operation ('debug', 'explain', 'optimize').

        Returns:
            The integer ID of the newly inserted history record.
        """
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        summary = str(result.get("summary", "Code analysis completed."))
        corrected_code = str(result.get("corrected_code", ""))
        errors = result.get("errors", [])
        error_count = len(errors) if isinstance(errors, list) else 0
        result_json = json.dumps(result, ensure_ascii=False)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO debug_history (
                    language, action_type, source_code, error_message,
                    summary, corrected_code, error_count, result_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    language,
                    action_type,
                    source_code,
                    error_message or "",
                    summary,
                    corrected_code,
                    error_count,
                    result_json,
                    created_at,
                ),
            )
            conn.commit()
            return int(cursor.lastrowid or 0)

    def get_all_history(self, limit: int = 100) -> list[dict[str, Any]]:
        """
        Retrieve recent debugging history entries ordered from newest to oldest.

        Args:
            limit: Maximum number of records to return.

        Returns:
            List of dictionaries representing debugging history entries.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, language, action_type, source_code, error_message,
                       summary, corrected_code, error_count, result_json, created_at
                FROM debug_history
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cursor.fetchall()

        history_list: list[dict[str, Any]] = []
        for row in rows:
            try:
                parsed_result = json.loads(row["result_json"])
            except (json.JSONDecodeError, TypeError):
                parsed_result = {}

            history_list.append(
                {
                    "id": row["id"],
                    "language": row["language"],
                    "action_type": row["action_type"],
                    "source_code": row["source_code"],
                    "error_message": row["error_message"],
                    "summary": row["summary"],
                    "corrected_code": row["corrected_code"],
                    "error_count": row["error_count"],
                    "result": parsed_result,
                    "created_at": row["created_at"],
                }
            )
        return history_list

    def get_history_by_id(self, record_id: int) -> Optional[dict[str, Any]]:
        """
        Retrieve a single debugging history record by its primary key ID.

        Args:
            record_id: Database ID of the history item.

        Returns:
            Dictionary with the record details, or None if not found.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, language, action_type, source_code, error_message,
                       summary, corrected_code, error_count, result_json, created_at
                FROM debug_history
                WHERE id = ?
                """,
                (record_id,),
            )
            row = cursor.fetchone()

        if not row:
            return None

        try:
            parsed_result = json.loads(row["result_json"])
        except (json.JSONDecodeError, TypeError):
            parsed_result = {}

        return {
            "id": row["id"],
            "language": row["language"],
            "action_type": row["action_type"],
            "source_code": row["source_code"],
            "error_message": row["error_message"],
            "summary": row["summary"],
            "corrected_code": row["corrected_code"],
            "error_count": row["error_count"],
            "result": parsed_result,
            "created_at": row["created_at"],
        }

    def delete_history_by_id(self, record_id: int) -> bool:
        """
        Delete a specific debugging history record by ID.

        Args:
            record_id: ID of the record to delete.

        Returns:
            True if a row was deleted, False if the ID did not exist.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM debug_history WHERE id = ?", (record_id,))
            conn.commit()
            return cursor.rowcount > 0

    def clear_all_history(self) -> int:
        """
        Delete all records from the `debug_history` table.

        Returns:
            Number of deleted records.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM debug_history")
            conn.commit()
            return int(cursor.rowcount)

    def save_chat_message(
        self, session_id: str, role: str, message: str, language: str = "Python"
    ) -> int:
        """Store a chat message in the database for session continuity."""
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO chat_messages (session_id, role, message, language, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, role, message, language, created_at),
            )
            conn.commit()
            return int(cursor.lastrowid or 0)

    def get_chat_history(self, session_id: str, limit: int = 20) -> list[dict[str, Any]]:
        """Retrieve chronological chat messages for a given session ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, session_id, role, message, language, created_at
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (session_id, limit),
            )
            rows = cursor.fetchall()

        return [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "role": row["role"],
                "message": row["message"],
                "language": row["language"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
