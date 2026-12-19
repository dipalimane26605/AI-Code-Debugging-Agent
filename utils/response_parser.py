"""
AI Response Parser and Validator (`utils/response_parser.py`).
Safely parses raw text or JSON returned by the Google Gemini API, strips
Markdown code fences if present, validates all required fields, and guarantees
a consistent, beginner-friendly JSON response structure.
"""

import json
import re
from typing import Any


class ResponseParser:
    """Validates and normalizes AI debugging responses into a strict schema."""

    @classmethod
    def parse_debug_response(
        cls,
        raw_text: str,
        language: str = "Python",
        original_code: str = "",
        static_analysis: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Parse raw AI response text into a validated dictionary conforming to
        the expected AI response schema.

        Args:
            raw_text: Raw text returned from Gemini API.
            language: Selected programming language.
            original_code: Original user-submitted code.
            static_analysis: Optional static analysis dictionary to merge if needed.

        Returns:
            Normalized dictionary with status, language, summary, errors,
            step_by_step_debugging, corrected_code, changes_made,
            optimization_suggestions, and learning_points.

        Raises:
            ValueError: If raw_text is empty or cannot be parsed as valid JSON.
        """
        if not raw_text or not raw_text.strip():
            raise ValueError("Empty response received from Gemini AI model.")

        cleaned_json_str = cls._extract_json_string(raw_text)
        try:
            parsed_data = json.loads(cleaned_json_str)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid AI response JSON format: {exc.msg}") from exc

        if not isinstance(parsed_data, dict):
            raise ValueError("AI response root must be a JSON object.")

        return cls.normalize_schema(
            data=parsed_data,
            language=language,
            original_code=original_code,
            static_analysis=static_analysis,
        )

    @classmethod
    def _extract_json_string(cls, text: str) -> str:
        """
        Extract a JSON object from raw text, handling ```json ... ``` code blocks
        or leading/trailing prose.
        """
        stripped = text.strip()

        # Check for fenced ```json ... ``` or ``` ... ``` block
        fence_match = re.search(
            r"```(?:json)?\s*(\{.*?\})\s*```", stripped, flags=re.DOTALL | re.IGNORECASE
        )
        if fence_match:
            return fence_match.group(1).strip()

        # Otherwise locate the outermost `{ ... }`
        first_brace = stripped.find("{")
        last_brace = stripped.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            return stripped[first_brace : last_brace + 1]

        return stripped

    @classmethod
    def normalize_schema(
        cls,
        data: dict[str, Any],
        language: str = "Python",
        original_code: str = "",
        static_analysis: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Ensure all expected fields exist and have the proper types so frontend
        components and API consumers never encounter missing keys.
        """
        raw_errors = data.get("errors", [])
        normalized_errors: list[dict[str, Any]] = []

        if isinstance(raw_errors, list):
            for err in raw_errors:
                if isinstance(err, dict):
                    err_type = str(err.get("type", err.get("category", "Syntax / Logic Error")))
                    err_name = str(err.get("name", err_type))
                    line_val = err.get("line", 1)
                    try:
                        line_num = int(line_val) if line_val is not None else 1
                    except (ValueError, TypeError):
                        line_num = 1

                    reason = str(
                        err.get("reason", err.get("description", "Issue detected in code."))
                    )
                    description = str(
                        err.get("description", err.get("explanation", reason))
                    )
                    solution = str(
                        err.get("solution", err.get("fix", "Apply the suggested correction."))
                    )

                    normalized_errors.append(
                        {
                            "name": err_name,
                            "type": err_type,
                            "line": line_num,
                            "reason": reason,
                            "description": description,
                            "solution": solution,
                        }
                    )

        # Merge any static errors that weren't already reported on the same line
        if static_analysis and isinstance(static_analysis.get("static_errors"), list):
            existing_lines = {e["line"] for e in normalized_errors}
            for s_err in static_analysis["static_errors"]:
                if isinstance(s_err, dict) and s_err.get("line") not in existing_lines:
                    normalized_errors.insert(
                        0,
                        {
                            "name": str(s_err.get("name", "Static Error")),
                            "type": str(s_err.get("type", "Syntax Error")),
                            "line": int(s_err.get("line", 1)),
                            "reason": str(s_err.get("reason", "")),
                            "description": str(s_err.get("description", "")),
                            "solution": str(s_err.get("solution", "")),
                        },
                    )

        changes_made = cls._ensure_string_list(data.get("changes_made", []))
        optimization_suggestions = cls._ensure_string_list(
            data.get("optimization_suggestions", [])
        )
        if static_analysis and isinstance(static_analysis.get("quality_warnings"), list):
            for warning in static_analysis["quality_warnings"]:
                if warning not in optimization_suggestions:
                    optimization_suggestions.append(str(warning))

        learning_points = cls._ensure_string_list(data.get("learning_points", []))

        corrected_code = str(data.get("corrected_code", "")).strip()
        if not corrected_code:
            corrected_code = original_code

        optimized_code = str(data.get("optimized_code", "")).strip()
        if not optimized_code:
            optimized_code = corrected_code

        summary = str(data.get("summary", "")).strip()
        if not summary:
            if normalized_errors:
                summary = f"Detected {len(normalized_errors)} issue(s) in the submitted {language} code."
            else:
                summary = f"No critical errors detected in the submitted {language} code."

        # Normalize step-by-step debugging explanation (5 required questions)
        raw_steps = data.get("step_by_step_debugging", {})
        if not isinstance(raw_steps, dict):
            raw_steps = {}

        step_by_step = {
            "what_is_wrong": str(
                raw_steps.get(
                    "what_is_wrong",
                    summary,
                )
            ),
            "why_it_occurred": str(
                raw_steps.get(
                    "why_it_occurred",
                    normalized_errors[0]["description"]
                    if normalized_errors
                    else "The code structure was analyzed for syntax, runtime, and logical edge cases.",
                )
            ),
            "how_to_fix": str(
                raw_steps.get(
                    "how_to_fix",
                    normalized_errors[0]["solution"]
                    if normalized_errors
                    else "Follow standard language conventions and edge-case validations.",
                )
            ),
            "changes_made_summary": str(
                raw_steps.get(
                    "changes_made_summary",
                    "; ".join(changes_made)
                    if changes_made
                    else "Preserved original functionality while ensuring clean syntax.",
                )
            ),
            "developer_learning": str(
                raw_steps.get(
                    "developer_learning",
                    "; ".join(learning_points)
                    if learning_points
                    else "Always validate inputs and test boundary conditions.",
                )
            ),
        }

        code_explanation = str(
            data.get("code_explanation", data.get("explanation", summary))
        ).strip()

        return {
            "status": "success",
            "language": str(data.get("language", language)),
            "summary": summary,
            "errors": normalized_errors,
            "corrected_code": corrected_code,
            "optimized_code": optimized_code,
            "changes_made": changes_made,
            "optimization_suggestions": optimization_suggestions,
            "learning_points": learning_points,
            "step_by_step_debugging": step_by_step,
            "code_explanation": code_explanation,
            "static_analysis": static_analysis or {},
        }

    @staticmethod
    def _ensure_string_list(value: Any) -> list[str]:
        """Convert a list, string, or None into a clean list of non-empty strings."""
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        return []
