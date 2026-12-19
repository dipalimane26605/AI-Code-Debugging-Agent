"""
Unit tests for `utils/response_parser.py` (`tests/test_response_parser.py`).
Compatible with both `pytest` and `python -m unittest`.
Tests JSON extraction from Markdown fences, schema normalization, and error handling.
"""

import json
import unittest
from utils.response_parser import ResponseParser


class TestResponseParser(unittest.TestCase):
    """Test suite for ResponseParser JSON extraction and schema validation."""

    def test_parse_valid_fenced_json_response(self) -> None:
        """Verify fenced ```json ... ``` blocks are cleanly parsed and normalized."""
        raw_ai_output = """```json
        {
          "status": "success",
          "language": "Python",
          "summary": "Fixed SyntaxError and division by zero.",
          "errors": [
            {
              "name": "SyntaxError",
              "type": "Syntax Error",
              "line": 3,
              "reason": "Missing colon",
              "description": "Python if statements require a trailing colon.",
              "solution": "Add ':' at the end of line 3."
            }
          ],
          "corrected_code": "if x == 0:\\n    print('zero')",
          "changes_made": ["Added colon on line 3"],
          "optimization_suggestions": ["Use descriptive variable names"],
          "learning_points": ["Always terminate block headers with colons in Python"]
        }
        ```"""

        parsed = ResponseParser.parse_debug_response(raw_ai_output, language="Python")
        self.assertEqual(parsed["status"], "success")
        self.assertEqual(parsed["language"], "Python")
        self.assertEqual(len(parsed["errors"]), 1)
        self.assertEqual(parsed["errors"][0]["line"], 3)
        self.assertIn("if x == 0:", parsed["corrected_code"])
        self.assertIn("what_is_wrong", parsed["step_by_step_debugging"])

    def test_parse_incomplete_ai_response_fills_defaults(self) -> None:
        """Verify incomplete JSON still populates all required schema keys safely."""
        partial_json = json.dumps({"summary": "Minor issue found."})
        parsed = ResponseParser.parse_debug_response(
            partial_json, language="Java", original_code="class A {}"
        )
        self.assertEqual(parsed["status"], "success")
        self.assertEqual(parsed["language"], "Java")
        self.assertEqual(parsed["corrected_code"], "class A {}")
        self.assertIsInstance(parsed["errors"], list)
        self.assertIsInstance(parsed["changes_made"], list)
        self.assertIsInstance(parsed["optimization_suggestions"], list)
        self.assertIsInstance(parsed["learning_points"], list)

    def test_empty_or_invalid_response_raises_value_error(self) -> None:
        """Verify empty or malformed non-JSON AI responses raise ValueError."""
        with self.assertRaises(ValueError):
            ResponseParser.parse_debug_response("   ")

        with self.assertRaises(ValueError):
            ResponseParser.parse_debug_response("Not a JSON object at all")


if __name__ == "__main__":
    unittest.main()
