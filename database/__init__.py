"""
Database package for AI Code Debugging Agent.
Provides SQLite persistence for debugging history and follow-up chat sessions.
"""

from database.db_manager import DatabaseManager

__all__ = ["DatabaseManager"]
