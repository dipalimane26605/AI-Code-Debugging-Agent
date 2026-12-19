"""
Comprehensive Integration Tests (`tests/test_app_and_agent.py`) compatible with
both `python -m unittest` and `pytest`, covering all 11 required test scenarios:
1. Python syntax error detection
2. Java code error analysis
3. C programming error analysis
4. C++ code error analysis
5. Corrected code generation
6. Code explanation & optimization
7. Follow-up AI chat
8. Missing API key handling
9. Invalid API key handling
10. Empty code submission
11. SQLite Debugging history CRUD operations & file upload security
"""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from typing import Any

from ai_agent import (
    AICodeDebuggingAgent,
    analyze_code,
    chat_with_agent,
    detect_errors,
    explain_code,
    explain_errors,
    generate_fixed_code,
    optimize_code,
)
from database.db_manager import DatabaseManager

try:
    from app import create_app
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False


class DummyGeminiResponse:
    """Mock response object mimicking `google.genai` GenerateContentResponse."""

    def __init__(self, text: str) -> None:
        self.text = text


class DummyModelsService:
    """Mock `.models` service on `genai.Client`."""

    def __init__(self, response_text: str) -> None:
        self._response_text = response_text

    def generate_content(self, model: str, contents: Any, config: Any = None) -> DummyGeminiResponse:
        return DummyGeminiResponse(self._response_text)


class DummyGenAIClient:
    """Mock `genai.Client` returning deterministic JSON or chat replies."""

    def __init__(self, response_text: str) -> None:
        self.models = DummyModelsService(response_text)


def make_mock_ai_json(language: str, fixed_code: str, error_type: str = "Syntax Error") -> str:
    """Build a valid JSON string matching the AI Agent schema."""
    return json.dumps(
        {
            "status": "success",
            "language": language,
            "summary": f"Detected and fixed {error_type} in {language} code.",
            "errors": [
                {
                    "name": error_type,
                    "type": error_type,
                    "line": 2,
                    "reason": f"Sample {error_type} in {language}",
                    "description": f"Detailed beginner explanation for {language}.",
                    "solution": "Apply the corrected code shown.",
                }
            ],
            "step_by_step_debugging": {
                "what_is_wrong": f"{error_type} on line 2.",
                "why_it_occurred": "Syntax or logic mistake.",
                "how_to_fix": "Replace with valid construct.",
                "changes_made_summary": "Updated line 2.",
                "developer_learning": "Always check compiler warnings.",
            },
            "corrected_code": fixed_code,
            "optimized_code": fixed_code,
            "changes_made": ["Fixed error on line 2"],
            "optimization_suggestions": ["Keep functions modular"],
            "learning_points": ["Understand core language rules"],
            "code_explanation": f"This {language} program executes cleanly after the fix.",
        }
    )


class TestAgentAndDatabase(unittest.TestCase):
    """End-to-end tests for AICodeDebuggingAgent, DatabaseManager, and Flask routes."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_debug_history.db"
        self.db = DatabaseManager(db_path=self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_missing_api_key_handling(self) -> None:
        """Test #8: Missing API key returns MissingAPIKeyError without crashing."""
        old_key = os.environ.get("GEMINI_API_KEY")
        try:
            os.environ["GEMINI_API_KEY"] = "your_api_key_here"
            agent = AICodeDebuggingAgent(api_key="")
            res = agent.analyze_code("print('hello')", language="Python")
            self.assertEqual(res["status"], "error")
            self.assertEqual(res["error_type"], "MissingAPIKeyError")
        finally:
            if old_key is not None:
                os.environ["GEMINI_API_KEY"] = old_key

    def test_invalid_api_key_quota_and_network_handling(self) -> None:
        """Test #9: Invalid API key, quota exceeded, and network error handling."""
        agent = AICodeDebuggingAgent(api_key="short_bad_key")
        res = agent.analyze_code("print('hello')", language="Python")
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["error_type"], "InvalidAPIKeyError")

        agent_valid = AICodeDebuggingAgent(api_key="AIzaSyFakeKeyForUnitTest123456")
        auth_err = agent_valid._handle_api_exception(
            RuntimeError("401 API_KEY_INVALID: API key not valid.")
        )
        self.assertEqual(auth_err["error_type"], "InvalidAPIKeyError")

        quota_err = agent_valid._handle_api_exception(
            RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded.")
        )
        self.assertEqual(quota_err["error_type"], "QuotaExceededError")

        net_err = agent_valid._handle_api_exception(
            RuntimeError("ConnectionError: Network unreachable")
        )
        self.assertEqual(net_err["error_type"], "NetworkError")

    def test_empty_code_submission(self) -> None:
        """Test #10: Empty code submission returns ValidationError."""
        agent = AICodeDebuggingAgent(api_key="AIzaSyFakeKeyForUnitTest123456")
        res = agent.analyze_code("   ", language="Python")
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["error_type"], "ValidationError")

    def test_all_four_languages_and_seven_agent_functions(self) -> None:
        """Tests #1, #2, #3, #4, #5, #6, #7 across Python, Java, C, and C++."""
        test_cases = [
            ("Python", "def f()\n    pass", "def f():\n    pass"),
            ("Java", "public class A { int x = 1/0; }", "public class A { int x = 1; }"),
            ("C", "#include <stdio.h>\nint main(){ gets(buf); }", "#include <stdio.h>\nint main(){ return 0; }"),
            ("C++", "#include <iostream>\nint main(){ int x = 5/0; }", "#include <iostream>\nint main(){ return 0; }"),
        ]
        for lang, buggy, fixed in test_cases:
            agent = AICodeDebuggingAgent(api_key="AIzaSyFakeKeyForUnitTest123456")
            mock_json = make_mock_ai_json(lang, fixed)
            agent._create_client = lambda m=mock_json: DummyGenAIClient(m)  # type: ignore[method-assign]

            res = agent.analyze_code(buggy, language=lang)
            self.assertEqual(res["status"], "success")
            self.assertEqual(res["language"], lang)
            self.assertEqual(res["corrected_code"], fixed)
            self.assertGreaterEqual(len(res["errors"]), 1)

            det = agent.detect_errors(buggy, language=lang)
            self.assertEqual(det["status"], "success")

            exp_err = agent.explain_errors(buggy, language=lang)
            self.assertEqual(exp_err["status"], "success")

            gen_fix = agent.generate_fixed_code(buggy, language=lang)
            self.assertEqual(gen_fix["corrected_code"], fixed)

            opt = agent.optimize_code(buggy, language=lang)
            self.assertEqual(opt["status"], "success")

            exp_code = agent.explain_code(buggy, language=lang)
            self.assertEqual(exp_code["status"], "success")

        # Test #7: Follow-up AI chat & tool routing
        chat_agent = AICodeDebuggingAgent(api_key="AIzaSyFakeKeyForUnitTest123456")
        chat_agent._create_client = lambda: DummyGenAIClient(  # type: ignore[method-assign]
            "The error occurred because of a missing colon on line 1."
        )
        chat_res = chat_agent.chat_with_agent(
            user_message="Why did this error occur?",
            code="def f()\n    pass",
            language="Python",
            conversation_history=[{"role": "user", "content": "Hello"}],
        )
        self.assertEqual(chat_res["status"], "success")
        self.assertEqual(chat_res["selected_tool"], "explain_errors")
        self.assertIn("missing colon", chat_res["reply"])

        # Confirm top-level modular functions are callable
        for fn in (
            analyze_code,
            detect_errors,
            explain_errors,
            generate_fixed_code,
            optimize_code,
            explain_code,
            chat_with_agent,
        ):
            self.assertTrue(callable(fn))

    def test_sqlite_debugging_history_crud(self) -> None:
        """Test #11: SQLite database storage, listing, viewing, and deletion."""
        sample_result = json.loads(make_mock_ai_json("Python", "print('fixed')"))
        rec_id = self.db.save_debug_record(
            language="Python",
            source_code="print('broken'",
            error_message="SyntaxError",
            result=sample_result,
            action_type="debug",
        )
        self.assertGreater(rec_id, 0)

        all_records = self.db.get_all_history()
        self.assertEqual(len(all_records), 1)
        self.assertEqual(all_records[0]["id"], rec_id)

        single = self.db.get_history_by_id(rec_id)
        self.assertIsNotNone(single)
        assert single is not None
        self.assertEqual(single["language"], "Python")

        deleted = self.db.delete_history_by_id(rec_id)
        self.assertTrue(deleted)
        self.assertIsNone(self.db.get_history_by_id(rec_id))

        # Chat history persistence check
        self.db.save_chat_message("sess-1", "user", "Explain line 1", "Python")
        self.db.save_chat_message("sess-1", "assistant", "Line 1 prints text.", "Python")
        msgs = self.db.get_chat_history("sess-1")
        self.assertEqual(len(msgs), 2)

    @unittest.skipUnless(FLASK_AVAILABLE, "Flask not installed in current test environment")
    def test_flask_api_routes_and_upload_security(self) -> None:
        """Verify Flask REST API routes (`/api/debug`, `/api/history`, `/api/upload`, `/api/samples`)."""
        app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path})
        agent: AICodeDebuggingAgent = app.extensions["ai_agent"]
        agent._explicit_api_key = "AIzaSyTestValidLookingKey123456789"
        mock_json = make_mock_ai_json("Python", "print('ok')")
        agent._create_client = lambda: DummyGenAIClient(mock_json)  # type: ignore[method-assign]

        with app.test_client() as client:
            # Main pages
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/history").status_code, 200)
            self.assertEqual(client.get("/chat").status_code, 200)

            # Sample loader
            for lang in ("Python", "Java", "C", "C++"):
                s_res = client.get(f"/api/samples/{lang}")
                self.assertEqual(s_res.status_code, 200)

            # Debug endpoint
            d_res = client.post(
                "/api/debug", json={"code": "print('hi'", "language": "Python"}
            )
            self.assertEqual(d_res.status_code, 200)
            rec_id = d_res.get_json()["history_id"]

            # History endpoints
            self.assertEqual(client.get("/api/history").status_code, 200)
            self.assertEqual(client.get(f"/api/history/{rec_id}").status_code, 200)
            self.assertEqual(client.delete(f"/api/history/{rec_id}").status_code, 200)

            # Security upload check: reject .exe, accept .py
            bad_upload = {"file": (io.BytesIO(b"MZ"), "exploit.exe")}
            self.assertEqual(
                client.post("/api/upload", data=bad_upload, content_type="multipart/form-data").status_code,
                400,
            )
            good_upload = {"file": (io.BytesIO(b"x = 1\n"), "clean.py")}
            self.assertEqual(
                client.post("/api/upload", data=good_upload, content_type="multipart/form-data").status_code,
                200,
            )


if __name__ == "__main__":
    unittest.main()
