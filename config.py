"""
Configuration module for the AI Code Debugging Agent.
Loads environment variables safely from the .env file using python-dotenv
(with a built-in fallback loader if python-dotenv is not yet installed).
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - fallback .env parser
    def load_dotenv(dotenv_path: Path | str | None = None, **_kwargs) -> bool:
        path = Path(dotenv_path) if dotenv_path else Path(".env")
        if not path.is_file():
            return False
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip("'\""))
        return True

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env file (if present)
load_dotenv(BASE_DIR / ".env")


class Config:
    """Central configuration settings for Flask, SQLite, Security, and Gemini API."""

    # Flask settings
    SECRET_KEY: str = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-production")
    DEBUG: bool = os.getenv("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    HOST: str = os.getenv("FLASK_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("FLASK_PORT", "5000"))

    # Google Gemini API settings
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    # SQLite Database configuration
    DATABASE_DIR: Path = BASE_DIR / "database"
    DATABASE_PATH: Path = Path(
        os.getenv("DATABASE_PATH", str(DATABASE_DIR / "debug_history.db"))
    )

    # Security and File Upload constraints
    # Maximum upload size: 512 KB (524,288 bytes) to prevent memory exhaustion
    MAX_CONTENT_LENGTH: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(512 * 1024)))
    MAX_CODE_CHARS: int = int(os.getenv("MAX_CODE_CHARS", "100000"))

    # Allowed file extensions for source code upload (never executed)
    ALLOWED_EXTENSIONS: set[str] = {
        ".py",
        ".java",
        ".c",
        ".cpp",
        ".cc",
        ".cxx",
        ".h",
        ".hpp",
        ".txt",
    }

    # Supported programming languages
    SUPPORTED_LANGUAGES: list[str] = ["Python", "Java", "C", "C++"]

    # Map file extensions to supported language names
    EXTENSION_TO_LANGUAGE: dict[str, str] = {
        ".py": "Python",
        ".java": "Java",
        ".c": "C",
        ".h": "C",
        ".cpp": "C++",
        ".cc": "C++",
        ".cxx": "C++",
        ".hpp": "C++",
    }

    @classmethod
    def get_api_key(cls) -> str:
        """Retrieve the current Gemini API key dynamically from environment or config."""
        return os.getenv("GEMINI_API_KEY", cls.GEMINI_API_KEY).strip()

    @classmethod
    def is_api_key_configured(cls) -> bool:
        """Check whether a valid-looking Gemini API key is configured."""
        key = cls.get_api_key()
        if not key:
            return False
        placeholder_values = {
            "your_api_key_here",
            "your-api-key-here",
            "insert_your_gemini_api_key_here",
            "changeme",
            "none",
            "null",
        }
        return key.lower() not in placeholder_values
