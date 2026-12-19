"""
Main Flask Backend Application (`app.py`) for AI Code Debugging Agent.
Exposes web pages and JSON REST API routes for debugging, code explanation,
code optimization, file upload validation, sample loading, history management,
and contextual AI chat.
"""

from pathlib import Path
from typing import Any
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from ai_agent import AICodeDebuggingAgent
from config import Config
from database.db_manager import DatabaseManager


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """
    Application factory for creating and configuring the Flask app.

    Args:
        test_config: Optional dictionary of configuration overrides for unit testing.

    Returns:
        Configured Flask application instance.
    """
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    # Initialize SQLite database manager and AI Debugging Agent
    db_path = app.config.get("DATABASE_PATH", Config.DATABASE_PATH)
    db_manager = DatabaseManager(db_path=db_path)
    agent = AICodeDebuggingAgent()

    # Store references on app extensions for easy access in tests/routes
    app.extensions["db_manager"] = db_manager
    app.extensions["ai_agent"] = agent

    # --------------------------------------------------------------------------
    # Security Error Handlers
    # --------------------------------------------------------------------------

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_error: RequestEntityTooLarge):
        """Return a safe JSON error if an uploaded file exceeds MAX_CONTENT_LENGTH."""
        max_kb = app.config.get("MAX_CONTENT_LENGTH", Config.MAX_CONTENT_LENGTH) // 1024
        return (
            jsonify(
                {
                    "status": "error",
                    "error_type": "FileTooLargeError",
                    "message": f"Uploaded file exceeds the maximum allowed size of {max_kb} KB.",
                }
            ),
            413,
        )

    @app.errorhandler(404)
    def handle_not_found(_error: Exception):
        """Return JSON for API 404s or render dashboard."""
        if request.path.startswith("/api/"):
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "NotFoundError",
                        "message": f"Endpoint '{request.path}' was not found.",
                    }
                ),
                404,
            )
        return render_template("index.html", active_page="dashboard"), 404

    @app.errorhandler(500)
    def handle_internal_error(_error: Exception):
        """Prevent exposing internal stack traces or environment secrets."""
        return (
            jsonify(
                {
                    "status": "error",
                    "error_type": "InternalServerError",
                    "message": "An unexpected server error occurred. Please check your input and try again.",
                }
            ),
            500,
        )

    # --------------------------------------------------------------------------
    # Helper functions for input validation
    # --------------------------------------------------------------------------

    def _extract_code_and_params() -> tuple[str, str, str, str | None]:
        """
        Extract `code`, `language`, and `error_message` from either a JSON body
        or a multipart/form-data file upload request.

        Returns:
            Tuple of (code, language, error_message, validation_error_message).
        """
        code = ""
        language = "Python"
        error_message = ""

        # Case 1: Multipart form with uploaded file
        if "file" in request.files:
            uploaded_file = request.files["file"]
            if not uploaded_file or not uploaded_file.filename:
                return "", "Python", "", "No file was selected for upload."

            safe_name = secure_filename(uploaded_file.filename)
            if not safe_name:
                return "", "Python", "", "Invalid or unsafe file name."

            ext = Path(safe_name).suffix.lower()
            if ext not in Config.ALLOWED_EXTENSIONS:
                allowed_list = ", ".join(sorted(Config.ALLOWED_EXTENSIONS))
                return (
                    "",
                    "Python",
                    "",
                    f"Unsupported file extension '{ext}'. Allowed extensions: {allowed_list}",
                )

            raw_bytes = uploaded_file.read(Config.MAX_CONTENT_LENGTH + 1)
            if len(raw_bytes) > Config.MAX_CONTENT_LENGTH:
                max_kb = Config.MAX_CONTENT_LENGTH // 1024
                return (
                    "",
                    "Python",
                    "",
                    f"File size exceeds the maximum limit of {max_kb} KB.",
                )

            try:
                code = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                return (
                    "",
                    "Python",
                    "",
                    "Uploaded file is not valid UTF-8 plain text source code.",
                )

            detected_lang = Config.EXTENSION_TO_LANGUAGE.get(ext, "Python")
            language = request.form.get("language", detected_lang)
            error_message = request.form.get("error_message", "")

        # Case 2: Standard JSON payload
        elif request.is_json:
            data = request.get_json(silent=True) or {}
            code = str(data.get("code", ""))
            language = str(data.get("language", "Python"))
            error_message = str(data.get("error_message", ""))

        # Case 3: Form data without file
        else:
            code = str(request.form.get("code", ""))
            language = str(request.form.get("language", "Python"))
            error_message = str(request.form.get("error_message", ""))

        # Validate code presence and length
        if not code or not code.strip():
            return "", language, error_message, "Please provide source code to analyze."

        if len(code) > Config.MAX_CODE_CHARS:
            return (
                "",
                language,
                error_message,
                f"Source code exceeds the maximum character limit ({Config.MAX_CODE_CHARS} characters).",
            )

        # Normalize language name
        lang_map = {
            "python": "Python",
            "py": "Python",
            "java": "Java",
            "c": "C",
            "c++": "C++",
            "cpp": "C++",
        }
        normalized_lang = lang_map.get(language.strip().lower(), language.strip())
        if normalized_lang not in Config.SUPPORTED_LANGUAGES:
            return (
                "",
                normalized_lang,
                error_message,
                f"Unsupported language '{language}'. Supported languages: {', '.join(Config.SUPPORTED_LANGUAGES)}.",
            )

        return code, normalized_lang, error_message.strip(), None

    # --------------------------------------------------------------------------
    # Frontend HTML Page Routes
    # --------------------------------------------------------------------------

    @app.route("/", methods=["GET"])
    def index():
        """Render the main AI Code Debugging Workspace dashboard."""
        return render_template(
            "index.html",
            active_page="dashboard",
            supported_languages=Config.SUPPORTED_LANGUAGES,
            api_configured=Config.is_api_key_configured(),
        )

    @app.route("/history", methods=["GET"])
    def history_page():
        """Render the Debugging History page."""
        records = db_manager.get_all_history(limit=100)
        return render_template(
            "history.html",
            active_page="history",
            history_records=records,
            api_configured=Config.is_api_key_configured(),
        )

    @app.route("/chat", methods=["GET"])
    def chat_page():
        """Render the AI Chat Assistant page."""
        return render_template(
            "chat.html",
            active_page="chat",
            supported_languages=Config.SUPPORTED_LANGUAGES,
            api_configured=Config.is_api_key_configured(),
        )

    # --------------------------------------------------------------------------
    # Backend JSON API Routes
    # --------------------------------------------------------------------------

    @app.route("/api/debug", methods=["POST"])
    def api_debug():
        """
        POST `/api/debug` – Analyze and debug submitted source code.
        Performs static checks + Gemini AI debugging, stores in SQLite history,
        and returns structured JSON.
        """
        code, language, error_message, validation_error = _extract_code_and_params()
        if validation_error:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "ValidationError",
                        "message": validation_error,
                    }
                ),
                400,
            )

        active_agent: AICodeDebuggingAgent = app.extensions["ai_agent"]
        result = active_agent.analyze_code(
            code=code, language=language, error_message=error_message
        )

        status_code = 200 if result.get("status") == "success" else 400
        if result.get("error_type") in ("MissingAPIKeyError", "InvalidAPIKeyError"):
            status_code = 401
        elif result.get("error_type") == "QuotaExceededError":
            status_code = 429
        elif result.get("error_type") == "NetworkError":
            status_code = 503

        # Persist to SQLite debugging history when analysis succeeds (or has static fallback)
        if result.get("status") == "success":
            record_id = db_manager.save_debug_record(
                language=language,
                source_code=code,
                error_message=error_message,
                result=result,
                action_type="debug",
            )
            result["history_id"] = record_id

        return jsonify(result), status_code

    @app.route("/api/explain", methods=["POST"])
    def api_explain():
        """
        POST `/api/explain` – Explain submitted source code and any errors in detail.
        """
        code, language, error_message, validation_error = _extract_code_and_params()
        if validation_error:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "ValidationError",
                        "message": validation_error,
                    }
                ),
                400,
            )

        active_agent: AICodeDebuggingAgent = app.extensions["ai_agent"]
        result = active_agent.explain_code(
            code=code, language=language, error_message=error_message
        )

        status_code = 200 if result.get("status") == "success" else 400
        if result.get("error_type") in ("MissingAPIKeyError", "InvalidAPIKeyError"):
            status_code = 401

        if result.get("status") == "success":
            record_id = db_manager.save_debug_record(
                language=language,
                source_code=code,
                error_message=error_message,
                result=result,
                action_type="explain",
            )
            result["history_id"] = record_id

        return jsonify(result), status_code

    @app.route("/api/optimize", methods=["POST"])
    def api_optimize():
        """
        POST `/api/optimize` – Suggest readability, performance, and best-practice improvements.
        """
        code, language, error_message, validation_error = _extract_code_and_params()
        if validation_error:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "ValidationError",
                        "message": validation_error,
                    }
                ),
                400,
            )

        active_agent: AICodeDebuggingAgent = app.extensions["ai_agent"]
        result = active_agent.optimize_code(
            code=code, language=language, error_message=error_message
        )

        status_code = 200 if result.get("status") == "success" else 400
        if result.get("error_type") in ("MissingAPIKeyError", "InvalidAPIKeyError"):
            status_code = 401

        if result.get("status") == "success":
            record_id = db_manager.save_debug_record(
                language=language,
                source_code=code,
                error_message=error_message,
                result=result,
                action_type="optimize",
            )
            result["history_id"] = record_id

        return jsonify(result), status_code

    @app.route("/api/chat", methods=["POST"])
    def api_chat():
        """
        POST `/api/chat` – Follow-up conversational assistant that remembers debugging context.
        """
        data = request.get_json(silent=True) or {}
        user_message = str(data.get("message", "")).strip()
        code = str(data.get("code", "")).strip()
        language = str(data.get("language", "Python")).strip() or "Python"
        error_message = str(data.get("error_message", "")).strip()
        conversation_history = data.get("history", [])
        session_id = str(data.get("session_id", "default-session")).strip() or "default-session"

        if not user_message:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "ValidationError",
                        "message": "Please enter a question or message for the AI assistant.",
                    }
                ),
                400,
            )

        # Merge stored chat history if caller did not supply history array
        if not isinstance(conversation_history, list) or not conversation_history:
            stored_msgs = db_manager.get_chat_history(session_id=session_id, limit=12)
            conversation_history = [
                {"role": m["role"], "content": m["message"]} for m in stored_msgs
            ]

        active_agent: AICodeDebuggingAgent = app.extensions["ai_agent"]
        chat_result = active_agent.chat_with_agent(
            user_message=user_message,
            code=code,
            language=language,
            error_message=error_message,
            conversation_history=conversation_history,
        )

        if chat_result.get("status") == "success":
            db_manager.save_chat_message(session_id, "user", user_message, language)
            db_manager.save_chat_message(
                session_id, "assistant", str(chat_result.get("reply", "")), language
            )
            return jsonify(chat_result), 200

        status_code = 400
        if chat_result.get("error_type") in ("MissingAPIKeyError", "InvalidAPIKeyError"):
            status_code = 401
        elif chat_result.get("error_type") == "QuotaExceededError":
            status_code = 429

        return jsonify(chat_result), status_code

    @app.route("/api/upload", methods=["POST"])
    def api_upload_file():
        """
        POST `/api/upload` – Safely read an uploaded source code file as text
        (validates extension & file size; never executes uploaded code).
        """
        code, language, _err, validation_error = _extract_code_and_params()
        if validation_error:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "ValidationError",
                        "message": validation_error,
                    }
                ),
                400,
            )

        uploaded_file = request.files.get("file")
        filename = secure_filename(uploaded_file.filename) if uploaded_file and uploaded_file.filename else "uploaded_code.txt"

        return (
            jsonify(
                {
                    "status": "success",
                    "filename": filename,
                    "language": language,
                    "code": code,
                }
            ),
            200,
        )

    @app.route("/api/samples/<language>", methods=["GET"])
    def api_get_sample(language: str):
        """
        GET `/api/samples/<language>` – Return a sample buggy program for Python, Java, C, or C++.
        """
        sample_files = {
            "python": ("Python", "samples/buggy_python.py", "ZeroDivisionError: division by zero on empty list / SyntaxError on line 14"),
            "java": ("Java", "samples/BuggyJava.java", "ArrayIndexOutOfBoundsException: Index 5 out of bounds for length 5"),
            "c": ("C", "samples/buggy_c.c", "Segmentation fault (core dumped) & uninitialized sum variable"),
            "c++": ("C++", "samples/buggy_cpp.cpp", "Logic error in vector loop bounds & memory leak"),
            "cpp": ("C++", "samples/buggy_cpp.cpp", "Logic error in vector loop bounds & memory leak"),
        }
        key = language.strip().lower()
        if key not in sample_files:
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": f"No sample found for language '{language}'.",
                    }
                ),
                404,
            )

        lang_name, rel_path, sample_error = sample_files[key]
        sample_path = Config.BASE_DIR / rel_path
        if not sample_path.exists():
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": f"Sample file '{rel_path}' is missing.",
                    }
                ),
                404,
            )

        return (
            jsonify(
                {
                    "status": "success",
                    "language": lang_name,
                    "code": sample_path.read_text(encoding="utf-8"),
                    "error_message": sample_error,
                }
            ),
            200,
        )

    @app.route("/api/history", methods=["GET"])
    def api_get_history():
        """GET `/api/history` – Retrieve all stored debugging history records."""
        records = db_manager.get_all_history(limit=100)
        return (
            jsonify(
                {
                    "status": "success",
                    "count": len(records),
                    "history": records,
                }
            ),
            200,
        )

    @app.route("/api/history/<int:record_id>", methods=["GET"])
    def api_get_history_item(record_id: int):
        """GET `/api/history/<id>` – Retrieve a single debugging history record by ID."""
        record = db_manager.get_history_by_id(record_id)
        if not record:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "NotFoundError",
                        "message": f"History record #{record_id} was not found.",
                    }
                ),
                404,
            )
        return jsonify({"status": "success", "record": record}), 200

    @app.route("/api/history/<int:record_id>", methods=["DELETE"])
    def api_delete_history_item(record_id: int):
        """DELETE `/api/history/<id>` – Delete a specific debugging history entry."""
        deleted = db_manager.delete_history_by_id(record_id)
        if not deleted:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error_type": "NotFoundError",
                        "message": f"History record #{record_id} was not found.",
                    }
                ),
                404,
            )
        return (
            jsonify(
                {
                    "status": "success",
                    "message": f"History record #{record_id} deleted.",
                }
            ),
            200,
        )

    @app.route("/api/history", methods=["DELETE"])
    def api_clear_history():
        """DELETE `/api/history` – Clear all debugging history records."""
        deleted_count = db_manager.clear_all_history()
        return (
            jsonify(
                {
                    "status": "success",
                    "deleted_count": deleted_count,
                    "message": f"Cleared {deleted_count} history record(s).",
                }
            ),
            200,
        )

    return app


# Create default WSGI application instance
app = create_app()

if __name__ == "__main__":
    print("=" * 68)
    print("  AI Code Debugging Agent - Starting Flask Server")
    print(f"  URL: http://{Config.HOST}:{Config.PORT}")
    print(f"  Gemini API Key Configured: {'Yes' if Config.is_api_key_configured() else 'No (Add GEMINI_API_KEY to .env)'}")
    print("=" * 68)
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
