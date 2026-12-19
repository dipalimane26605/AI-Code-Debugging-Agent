"""
Core AI Debugging Agent (`ai_agent.py`).
Integrates with the official Google GenAI SDK (`google-genai`) to analyze,
debug, explain, and optimize Python, Java, C, and C++ source code, and
handle contextual follow-up chat conversations.

Implements all 7 required modular agent functions:
1. `analyze_code()` – Full code debugging & analysis.
2. `detect_errors()` – Identify syntax, runtime, logical, and quality errors.
3. `explain_errors()` – Provide beginner-friendly explanations for detected errors.
4. `generate_fixed_code()` – Generate corrected source code preserving intent.
5. `optimize_code()` – Suggest readability, performance, and best-practice improvements.
6. `explain_code()` – Explain how the submitted source code works step-by-step.
7. `chat_with_agent()` – Answer follow-up questions with conversation context and
   intelligent tool/function selection.
"""

import json
from typing import Any

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - fallback when google-genai is not yet installed
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

from config import Config
from utils.code_analyzer import StaticCodeAnalyzer
from utils.response_parser import ResponseParser


class AICodeDebuggingAgent:
    """
    LLM-powered AI Code Debugging Agent built on the official `google-genai` SDK.
    Never executes arbitrary user code; analyzes source code safely as text/AST.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
    ) -> None:
        """
        Initialize the AI Code Debugging Agent.

        Args:
            api_key: Optional explicit Gemini API key (defaults to `.env` GEMINI_API_KEY).
            model_name: Optional Gemini model name (defaults to `gemini-2.5-flash`).
        """
        self._explicit_api_key = api_key
        self.model_name = model_name or Config.GEMINI_MODEL

    def _get_api_key(self) -> str:
        """Return the active API key from instance override or environment config."""
        if self._explicit_api_key is not None:
            return self._explicit_api_key.strip()
        return Config.get_api_key()

    def _validate_api_key(self) -> dict[str, Any] | None:
        """
        Verify that a non-placeholder Gemini API key is configured.

        Returns:
            None if valid, or a structured error dictionary if missing/invalid.
        """
        key = self._get_api_key()
        placeholders = {
            "",
            "your_api_key_here",
            "your-api-key-here",
            "insert_your_gemini_api_key_here",
            "changeme",
            "none",
            "null",
        }
        if key.lower() in placeholders:
            return {
                "status": "error",
                "error_type": "MissingAPIKeyError",
                "message": (
                    "Gemini API key is missing or still set to the placeholder value. "
                    "Please copy `.env.example` to `.env` and set a valid `GEMINI_API_KEY`."
                ),
            }
        if len(key) < 15 or " " in key:
            return {
                "status": "error",
                "error_type": "InvalidAPIKeyError",
                "message": (
                    "The configured GEMINI_API_KEY appears malformed. "
                    "Please check your `.env` file and verify your key from Google AI Studio."
                ),
            }
        return None

    def _create_client(self) -> Any:
        """Instantiate the official `google-genai` Client with the configured API key."""
        if genai is None:
            raise RuntimeError(
                "The 'google-genai' package is not installed. Run `pip install -r requirements.txt`."
            )
        api_key = self._get_api_key()
        return genai.Client(api_key=api_key)

    @staticmethod
    def _build_generation_config(
        system_instruction: str,
        temperature: float = 0.2,
        response_mime_type: str | None = None,
    ) -> Any:
        """Create a `types.GenerateContentConfig` instance (or dict fallback)."""
        cfg_kwargs: dict[str, Any] = {
            "system_instruction": system_instruction,
            "temperature": temperature,
        }
        if response_mime_type:
            cfg_kwargs["response_mime_type"] = response_mime_type

        if types is not None and hasattr(types, "GenerateContentConfig"):
            return types.GenerateContentConfig(**cfg_kwargs)
        return cfg_kwargs

    def _handle_api_exception(self, exc: Exception) -> dict[str, Any]:
        """
        Classify exceptions from the Gemini SDK or network layer into safe,
        beginner-friendly error responses without leaking sensitive credentials.
        """
        err_text = str(exc)
        lower_text = err_text.lower()

        if any(
            token in lower_text
            for token in (
                "api_key_invalid",
                "invalid api key",
                "unauthenticated",
                "401",
                "403",
                "permission_denied",
            )
        ):
            return {
                "status": "error",
                "error_type": "InvalidAPIKeyError",
                "message": (
                    "Authentication failed: Your Gemini API key is invalid or unauthorized. "
                    "Please verify `GEMINI_API_KEY` in your `.env` file."
                ),
            }

        if any(
            token in lower_text
            for token in (
                "resource_exhausted",
                "quota",
                "rate limit",
                "429",
                "too many requests",
            )
        ):
            return {
                "status": "error",
                "error_type": "QuotaExceededError",
                "message": (
                    "Gemini API quota or rate limit exceeded (HTTP 429). "
                    "Please wait a moment and try again, or check your Google AI Studio quota."
                ),
            }

        if any(
            token in lower_text
            for token in (
                "connect",
                "timeout",
                "timed out",
                "network",
                "dns",
                "unreachable",
                "connectionerror",
            )
        ):
            return {
                "status": "error",
                "error_type": "NetworkError",
                "message": (
                    "Network error while connecting to the Google Gemini API. "
                    "Please check your internet connection and firewall settings."
                ),
            }

        return {
            "status": "error",
            "error_type": "AIProviderError",
            "message": "An error occurred while communicating with the Gemini AI service. Please try again.",
        }

    def _call_gemini_json(
        self, prompt: str, system_instruction: str
    ) -> tuple[str | None, dict[str, Any] | None]:
        """
        Send a structured JSON generation request to the Gemini API using `google-genai`.

        Args:
            prompt: User/task prompt containing code and instructions.
            system_instruction: System role guidance for the debugging agent.

        Returns:
            Tuple of (raw_response_text, error_dict).
        """
        key_error = self._validate_api_key()
        if key_error:
            return None, key_error

        try:
            client = self._create_client()
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=self._build_generation_config(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            raw_text = getattr(response, "text", None)
            if not raw_text or not str(raw_text).strip():
                return (
                    None,
                    {
                        "status": "error",
                        "error_type": "EmptyResponseError",
                        "message": "The Gemini AI model returned an empty response. Please try again.",
                    },
                )
            return str(raw_text), None
        except Exception as exc:
            return None, self._handle_api_exception(exc)

    # --------------------------------------------------------------------------
    # Core Agent Tool Methods
    # --------------------------------------------------------------------------

    def analyze_code(
        self,
        code: str,
        language: str = "Python",
        error_message: str = "",
    ) -> dict[str, Any]:
        """
        1. `analyze_code()` – Comprehensive code debugging and analysis.
        Runs safe static analysis first, constructs a language-aware prompt,
        queries Gemini API, and returns validated structured JSON.
        """
        if not code or not code.strip():
            return {
                "status": "error",
                "error_type": "ValidationError",
                "message": "Please provide source code to analyze.",
            }

        static_info = StaticCodeAnalyzer.analyze(code=code, language=language)

        system_instruction = (
            "You are a Senior Software Architect, Programming Instructor, and AI Code Debugging Agent. "
            "Analyze the submitted source code safely as text without executing it. "
            "Identify all syntax errors, runtime errors, logical bugs, and code quality issues. "
            "Always respond with a single valid JSON object matching the requested schema."
        )

        prompt = f"""Analyze and debug the following {language} source code.

### Programming Language:
{language}

### User-Reported Error / Compiler Message (if any):
{error_message if error_message else "None provided"}

### Static Pre-Analysis Findings:
{json.dumps(static_info, indent=2)}

### Submitted Source Code:
```{language.lower()}
{code}
```

Return a JSON object with this exact structure:
{{
  "status": "success",
  "language": "{language}",
  "summary": "Clear summary of what is wrong with the code and how it was fixed",
  "errors": [
    {{
      "name": "Specific error name (e.g., SyntaxError, NullPointerException, SegmentationFault, LogicError)",
      "type": "Syntax Error | Runtime Error | Logical Error | Code Quality Issue",
      "line": 1,
      "reason": "Concise technical reason why the error occurs",
      "description": "Beginner-friendly explanation of why this error happens",
      "solution": "Concrete step-by-step fix for this error"
    }}
  ],
  "step_by_step_debugging": {{
    "what_is_wrong": "1. What is wrong with the code?",
    "why_it_occurred": "2. Why did the error occur?",
    "how_to_fix": "3. How can the error be fixed?",
    "changes_made_summary": "4. What changes were made?",
    "developer_learning": "5. What can the developer learn from this error?"
  }},
  "corrected_code": "Complete, working, corrected {language} source code preserving original intended functionality",
  "optimized_code": "Further optimized and clean version of the {language} code",
  "changes_made": [
    "Specific change 1 with line reference",
    "Specific change 2 with line reference"
  ],
  "optimization_suggestions": [
    "Readability, performance, or best-practice improvement 1",
    "Readability, performance, or best-practice improvement 2"
  ],
  "learning_points": [
    "Key takeaway 1 for engineering students",
    "Key takeaway 2 for engineering students"
  ],
  "code_explanation": "Clear explanation of what the program intends to do and how the corrected code works."
}}
"""
        raw_text, api_error = self._call_gemini_json(prompt, system_instruction)
        if api_error:
            api_error["static_analysis"] = static_info
            return api_error

        try:
            return ResponseParser.parse_debug_response(
                raw_text=raw_text or "",
                language=language,
                original_code=code,
                static_analysis=static_info,
            )
        except ValueError as exc:
            return {
                "status": "error",
                "error_type": "InvalidResponseFormatError",
                "message": str(exc),
                "static_analysis": static_info,
            }

    def detect_errors(
        self,
        code: str,
        language: str = "Python",
        error_message: str = "",
    ) -> dict[str, Any]:
        """
        2. `detect_errors()` – Identify syntax, logical, runtime, and quality errors.
        """
        analysis = self.analyze_code(code=code, language=language, error_message=error_message)
        if analysis.get("status") != "success":
            return analysis
        return {
            "status": "success",
            "language": analysis["language"],
            "summary": analysis["summary"],
            "errors": analysis["errors"],
            "static_analysis": analysis.get("static_analysis", {}),
        }

    def explain_errors(
        self,
        code: str,
        language: str = "Python",
        errors: list[dict[str, Any]] | None = None,
        error_message: str = "",
    ) -> dict[str, Any]:
        """
        3. `explain_errors()` – Explain detected errors and provide step-by-step learning points.
        """
        analysis = self.analyze_code(code=code, language=language, error_message=error_message)
        if analysis.get("status") != "success":
            return analysis
        return {
            "status": "success",
            "language": analysis["language"],
            "summary": analysis["summary"],
            "errors": errors if errors is not None else analysis["errors"],
            "step_by_step_debugging": analysis["step_by_step_debugging"],
            "learning_points": analysis["learning_points"],
        }

    def generate_fixed_code(
        self,
        code: str,
        language: str = "Python",
        error_message: str = "",
    ) -> dict[str, Any]:
        """
        4. `generate_fixed_code()` – Generate corrected source code and list all changes made.
        """
        analysis = self.analyze_code(code=code, language=language, error_message=error_message)
        if analysis.get("status") != "success":
            return analysis
        return {
            "status": "success",
            "language": analysis["language"],
            "summary": analysis["summary"],
            "corrected_code": analysis["corrected_code"],
            "changes_made": analysis["changes_made"],
            "errors": analysis["errors"],
        }

    def optimize_code(
        self,
        code: str,
        language: str = "Python",
        error_message: str = "",
    ) -> dict[str, Any]:
        """
        5. `optimize_code()` – Suggest improvements in readability, performance, and best practices.
        """
        if not code or not code.strip():
            return {
                "status": "error",
                "error_type": "ValidationError",
                "message": "Please provide source code to optimize.",
            }

        static_info = StaticCodeAnalyzer.analyze(code=code, language=language)
        system_instruction = (
            "You are a Senior Software Engineer specializing in code refactoring, optimization, "
            "and clean code practices for Python, Java, C, and C++. Respond strictly in valid JSON."
        )
        prompt = f"""Fix any bugs and optimize the following {language} code for readability, algorithmic efficiency, memory safety, and best practices.

### Programming Language:
{language}

### Submitted Source Code:
```{language.lower()}
{code}
```

Return a valid JSON object matching the exact schema:
{{
  "status": "success",
  "language": "{language}",
  "summary": "Overview of optimizations and code quality improvements applied",
  "errors": [],
  "step_by_step_debugging": {{
    "what_is_wrong": "Bottlenecks, redundancies, or bugs identified in the original code",
    "why_it_occurred": "Why those patterns reduce performance or maintainability",
    "how_to_fix": "Refactoring and optimization strategy applied",
    "changes_made_summary": "Summary of structural and algorithmic improvements",
    "developer_learning": "Best-practice principles demonstrated by this optimization"
  }},
  "corrected_code": "Optimized and bug-free {language} source code",
  "optimized_code": "Optimized and bug-free {language} source code",
  "changes_made": ["Optimization change 1", "Optimization change 2"],
  "optimization_suggestions": ["Detailed suggestion 1", "Detailed suggestion 2"],
  "learning_points": ["Clean code takeaway 1", "Performance takeaway 2"],
  "code_explanation": "Detailed walkthrough of how the optimized code improves upon the original."
}}
"""
        raw_text, api_error = self._call_gemini_json(prompt, system_instruction)
        if api_error:
            api_error["static_analysis"] = static_info
            return api_error

        try:
            return ResponseParser.parse_debug_response(
                raw_text=raw_text or "",
                language=language,
                original_code=code,
                static_analysis=static_info,
            )
        except ValueError as exc:
            return {
                "status": "error",
                "error_type": "InvalidResponseFormatError",
                "message": str(exc),
            }

    def explain_code(
        self,
        code: str,
        language: str = "Python",
        error_message: str = "",
    ) -> dict[str, Any]:
        """
        6. `explain_code()` – Explain the source code in clear, beginner-friendly language.
        """
        if not code or not code.strip():
            return {
                "status": "error",
                "error_type": "ValidationError",
                "message": "Please provide source code to explain.",
            }

        static_info = StaticCodeAnalyzer.analyze(code=code, language=language)
        system_instruction = (
            "You are a patient Computer Science Professor explaining code line-by-line to engineering students. "
            "Respond strictly in valid JSON."
        )
        prompt = f"""Explain the following {language} source code step-by-step and line-by-line in simple, beginner-friendly language. Also note any errors if present.

### Programming Language:
{language}

### Submitted Source Code:
```{language.lower()}
{code}
```

Return a valid JSON object matching this exact schema:
{{
  "status": "success",
  "language": "{language}",
  "summary": "High-level summary of what this {language} program does",
  "errors": [],
  "step_by_step_debugging": {{
    "what_is_wrong": "Overview of program purpose and any subtle issues",
    "why_it_occurred": "How the control flow and data structures operate",
    "how_to_fix": "How to run or improve the program",
    "changes_made_summary": "Line-by-line walkthrough of key statements",
    "developer_learning": "Core programming concepts illustrated by this code"
  }},
  "corrected_code": "Clean, well-commented version of the {language} code",
  "optimized_code": "Clean, well-commented version of the {language} code",
  "changes_made": ["Added explanatory comments and fixed any issues"],
  "optimization_suggestions": ["Suggestions for writing cleaner {language} code"],
  "learning_points": ["Key concept 1", "Key concept 2"],
  "code_explanation": "Comprehensive line-by-line explanation of the code."
}}
"""
        raw_text, api_error = self._call_gemini_json(prompt, system_instruction)
        if api_error:
            api_error["static_analysis"] = static_info
            return api_error

        try:
            return ResponseParser.parse_debug_response(
                raw_text=raw_text or "",
                language=language,
                original_code=code,
                static_analysis=static_info,
            )
        except ValueError as exc:
            return {
                "status": "error",
                "error_type": "InvalidResponseFormatError",
                "message": str(exc),
            }

    def select_tool_for_request(self, user_message: str) -> str:
        """
        Intelligently determine which specialized agent capability best matches
        the user's natural language request.
        """
        msg = (user_message or "").lower()
        if any(
            w in msg
            for w in ("optimize", "faster", "performance", "refactor", "clean up", "time complexity")
        ):
            return "optimize_code"
        if any(
            w in msg
            for w in ("explain this code", "line by line", "how does this work", "what does this code do")
        ):
            return "explain_code"
        if any(w in msg for w in ("why did this error", "explain the error", "why did it fail")):
            return "explain_errors"
        if any(w in msg for w in ("fix", "corrected code", "solve", "patch")):
            return "generate_fixed_code"
        if any(w in msg for w in ("find error", "detect", "check syntax", "any bugs")):
            return "detect_errors"
        return "chat_with_agent"

    def chat_with_agent(
        self,
        user_message: str,
        code: str = "",
        language: str = "Python",
        error_message: str = "",
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """
        7. `chat_with_agent()` – Answer follow-up debugging questions while preserving
        conversation context and the active code snippet.
        """
        if not user_message or not user_message.strip():
            return {
                "status": "error",
                "error_type": "ValidationError",
                "message": "Please provide a question or message.",
            }

        key_error = self._validate_api_key()
        if key_error:
            return key_error

        selected_tool = self.select_tool_for_request(user_message)
        history_lines: list[str] = []
        if isinstance(conversation_history, list):
            for turn in conversation_history[-10:]:
                if isinstance(turn, dict):
                    role = str(turn.get("role", "user")).capitalize()
                    content = str(turn.get("content", turn.get("message", "")))
                    if content:
                        history_lines.append(f"{role}: {content}")

        history_block = "\n".join(history_lines) if history_lines else "No previous turns."

        system_instruction = (
            "You are the AI Code Debugging Assistant for engineering students and developers. "
            "Be encouraging, clear, accurate, and beginner-friendly. "
            "Use Markdown formatting with fenced code blocks when showing code examples. "
            "Never execute arbitrary code; analyze it safely."
        )

        prompt = f"""You are assisting a developer with a {language} debugging session.
Selected Agent Focus Mode: `{selected_tool}`

### Active Source Code Context ({language}):
```{language.lower()}
{code if code else "// No active code snippet provided"}
```

### Reported Error Message (if any):
{error_message if error_message else "None"}

### Recent Conversation Context:
{history_block}

### User's Follow-up Question:
{user_message}

Provide a clear, helpful, well-structured response answering the user's question directly.
"""
        try:
            client = self._create_client()
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=self._build_generation_config(
                    system_instruction=system_instruction,
                    temperature=0.3,
                ),
            )
            reply_text = getattr(response, "text", None)
            if not reply_text or not str(reply_text).strip():
                return {
                    "status": "error",
                    "error_type": "EmptyResponseError",
                    "message": "The Gemini AI assistant returned an empty reply.",
                }
            return {
                "status": "success",
                "selected_tool": selected_tool,
                "language": language,
                "reply": str(reply_text).strip(),
            }
        except Exception as exc:
            return self._handle_api_exception(exc)


# ==============================================================================
# Top-Level Modular Agent Functions (Required by Section 4 Specification)
# ==============================================================================


def analyze_code(
    code: str,
    language: str = "Python",
    error_message: str = "",
    api_key: str | None = None,
) -> dict[str, Any]:
    """1. Analyze submitted source code and return structured debugging results."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.analyze_code(code=code, language=language, error_message=error_message)


def detect_errors(
    code: str,
    language: str = "Python",
    error_message: str = "",
    api_key: str | None = None,
) -> dict[str, Any]:
    """2. Identify potential syntax, runtime, and logical programming errors."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.detect_errors(code=code, language=language, error_message=error_message)


def explain_errors(
    code: str,
    language: str = "Python",
    errors: list[dict[str, Any]] | None = None,
    error_message: str = "",
    api_key: str | None = None,
) -> dict[str, Any]:
    """3. Explain detected errors in simple, student-friendly language."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.explain_errors(
        code=code, language=language, errors=errors, error_message=error_message
    )


def generate_fixed_code(
    code: str,
    language: str = "Python",
    error_message: str = "",
    api_key: str | None = None,
) -> dict[str, Any]:
    """4. Generate corrected source code while preserving intended functionality."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.generate_fixed_code(code=code, language=language, error_message=error_message)


def optimize_code(
    code: str,
    language: str = "Python",
    error_message: str = "",
    api_key: str | None = None,
) -> dict[str, Any]:
    """5. Suggest code readability, performance, and best-practice improvements."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.optimize_code(code=code, language=language, error_message=error_message)


def explain_code(
    code: str,
    language: str = "Python",
    error_message: str = "",
    api_key: str | None = None,
) -> dict[str, Any]:
    """6. Explain how the submitted source code works step-by-step."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.explain_code(code=code, language=language, error_message=error_message)


def chat_with_agent(
    user_message: str,
    code: str = "",
    language: str = "Python",
    error_message: str = "",
    conversation_history: list[dict[str, str]] | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """7. Answer follow-up questions using debugging context and intelligent tool routing."""
    agent = AICodeDebuggingAgent(api_key=api_key)
    return agent.chat_with_agent(
        user_message=user_message,
        code=code,
        language=language,
        error_message=error_message,
        conversation_history=conversation_history,
    )
