"""
Safe Static Code Analyzer (`utils/code_analyzer.py`).
Performs non-executing static analysis:
- Uses Python's built-in `ast` module for Python source code to detect syntax
  errors, division by zero literals, mutable default arguments, bare excepts,
  and comparison anti-patterns.
- Uses lightweight lexical/structural checks for Java, C, and C++ (such as
  unbalanced brackets, suspicious assignment in conditions, or unsafe C `gets()`)
  without falsely applying Python AST to non-Python languages.
- NEVER executes user-submitted code.
"""

import ast
import re
from typing import Any


class StaticCodeAnalyzer:
    """Provides safe, non-executing static code checks for Python, Java, C, and C++."""

    @classmethod
    def analyze(cls, code: str, language: str = "Python") -> dict[str, Any]:
        """
        Run language-appropriate static checks on submitted source code.

        Args:
            code: Raw source code text.
            language: Selected programming language ('Python', 'Java', 'C', 'C++').

        Returns:
            Dictionary containing `valid_syntax`, `static_errors`, `quality_warnings`,
            and `metrics`.
        """
        if not code or not code.strip():
            return {
                "language": language,
                "valid_syntax": False,
                "static_errors": [
                    {
                        "name": "EmptyCodeError",
                        "type": "Input Error",
                        "line": 1,
                        "reason": "No source code was provided.",
                        "description": "The submitted code input is empty or contains only whitespace.",
                        "solution": "Paste or upload valid source code before running analysis.",
                    }
                ],
                "quality_warnings": [],
                "metrics": {"line_count": 0, "char_count": 0},
            }

        lines = code.splitlines()
        metrics = {
            "line_count": len(lines),
            "char_count": len(code),
            "non_empty_lines": sum(1 for ln in lines if ln.strip()),
        }

        norm_lang = language.strip().lower()
        if norm_lang == "python":
            result = cls._analyze_python_ast(code)
        elif norm_lang in ("java", "c", "c++", "cpp"):
            result = cls._analyze_c_family_heuristics(code, language)
        else:
            result = {
                "valid_syntax": True,
                "static_errors": [],
                "quality_warnings": [],
            }

        result["language"] = language
        result["metrics"] = metrics
        return result

    @classmethod
    def _analyze_python_ast(cls, code: str) -> dict[str, Any]:
        """
        Parse Python source code using the built-in `ast` module without executing it.
        Identifies exact syntax errors as well as common AST-level bugs and quality issues.
        """
        static_errors: list[dict[str, Any]] = []
        quality_warnings: list[str] = []

        try:
            tree = ast.parse(code)
        except IndentationError as exc:
            line_no = exc.lineno or 1
            offending_line = (exc.text or "").rstrip("\n")
            static_errors.append(
                {
                    "name": "IndentationError",
                    "type": "Syntax Error",
                    "line": line_no,
                    "reason": f"Incorrect indentation at line {line_no}: {exc.msg}",
                    "description": (
                        f"Python relies on consistent indentation to define code blocks. "
                        f"Line {line_no} (`{offending_line.strip()}`) has mismatched spaces or tabs."
                    ),
                    "solution": "Align the indentation of this line with the surrounding block using 4 spaces per indentation level.",
                }
            )
            return {
                "valid_syntax": False,
                "static_errors": static_errors,
                "quality_warnings": quality_warnings,
            }
        except SyntaxError as exc:
            line_no = exc.lineno or 1
            offending_line = (exc.text or "").rstrip("\n")
            static_errors.append(
                {
                    "name": "SyntaxError",
                    "type": "Syntax Error",
                    "line": line_no,
                    "reason": f"Python syntax error at line {line_no}: {exc.msg}",
                    "description": (
                        f"The Python parser could not parse line {line_no} "
                        f"(`{offending_line.strip()}`). Common causes include missing colons (`:`), "
                        f"unclosed parentheses/quotes, or invalid keywords."
                    ),
                    "solution": "Check line "
                    + str(line_no)
                    + " (and the line immediately above it) for missing colons, unclosed brackets, or typos.",
                }
            )
            return {
                "valid_syntax": False,
                "static_errors": static_errors,
                "quality_warnings": quality_warnings,
            }

        # Walk the AST to detect common logical/runtime bugs and code quality issues
        for node in ast.walk(tree):
            # 1. Division or modulo by literal zero
            if isinstance(node, ast.BinOp) and isinstance(
                node.op, (ast.Div, ast.FloorDiv, ast.Mod)
            ):
                if isinstance(node.right, ast.Constant) and node.right.value == 0:
                    line_no = getattr(node, "lineno", 1)
                    static_errors.append(
                        {
                            "name": "ZeroDivisionError",
                            "type": "Runtime Error",
                            "line": line_no,
                            "reason": "Division or modulo by zero literal (`0`).",
                            "description": "Dividing any number by 0 raises a ZeroDivisionError at runtime.",
                            "solution": "Ensure the divisor is non-zero or add a guard check (`if divisor != 0:`) before dividing.",
                        }
                    )

            # 2. Mutable default arguments in function definitions
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for default_node in node.args.defaults + [
                    d for d in node.args.kw_defaults if d is not None
                ]:
                    if isinstance(default_node, (ast.List, ast.Dict, ast.Set)):
                        line_no = getattr(node, "lineno", 1)
                        static_errors.append(
                            {
                                "name": "MutableDefaultArgument",
                                "type": "Logical Bug",
                                "line": line_no,
                                "reason": f"Function '{node.name}' uses a mutable default argument (list, dict, or set).",
                                "description": (
                                    "In Python, default argument values are evaluated only once when the function is defined. "
                                    "Mutating a default list or dict persists across subsequent function calls."
                                ),
                                "solution": f"Use `None` as the default value in `{node.name}()` and initialize the collection inside the function body.",
                            }
                        )
                        quality_warnings.append(
                            f"Line {line_no}: Replace mutable default argument in function '{node.name}' with `None`."
                        )

            # 3. Bare `except:` clauses
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                line_no = getattr(node, "lineno", 1)
                quality_warnings.append(
                    f"Line {line_no}: Avoid bare `except:` clauses; catch specific exceptions like `except ValueError:` or `except Exception as e:`."
                )

            # 4. Equality comparison with None (`== None` or `!= None`)
            if isinstance(node, ast.Compare):
                for comparator in node.comparators:
                    if isinstance(comparator, ast.Constant) and comparator.value is None:
                        if any(isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops):
                            line_no = getattr(node, "lineno", 1)
                            quality_warnings.append(
                                f"Line {line_no}: Use `is None` or `is not None` instead of `== None` / `!= None` (PEP 8)."
                            )

        return {
            "valid_syntax": len(static_errors) == 0,
            "static_errors": static_errors,
            "quality_warnings": quality_warnings,
        }

    @classmethod
    def _analyze_c_family_heuristics(cls, code: str, language: str) -> dict[str, Any]:
        """
        Perform safe, non-executing structural pre-checks for Java, C, and C++
        before passing the code to Gemini for deep language-aware analysis.
        """
        static_errors: list[dict[str, Any]] = []
        quality_warnings: list[str] = []

        # Strip comments and string literals roughly for delimiter balancing
        cleaned = re.sub(r"//.*?$", "", code, flags=re.MULTILINE)
        cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
        cleaned = re.sub(r'"(?:\\.|[^"\\])*"', '""', cleaned)
        cleaned = re.sub(r"'(?:\\.|[^'\\])*'", "''", cleaned)

        # Check balanced braces/parentheses/brackets
        pairs = {"(": ")", "{": "}", "[": "]"}
        closing_to_opening = {v: k for k, v in pairs.items()}
        stack: list[tuple[str, int]] = []

        for line_idx, line in enumerate(cleaned.splitlines(), start=1):
            for ch in line:
                if ch in pairs:
                    stack.append((ch, line_idx))
                elif ch in closing_to_opening:
                    if not stack or stack[-1][0] != closing_to_opening[ch]:
                        static_errors.append(
                            {
                                "name": "UnbalancedDelimiterError",
                                "type": "Syntax Error",
                                "line": line_idx,
                                "reason": f"Unmatched closing delimiter '{ch}' on line {line_idx}.",
                                "description": f"Found a closing '{ch}' without a matching opening '{closing_to_opening[ch]}'.",
                                "solution": f"Check bracket, parenthesis, and brace pairing around line {line_idx}.",
                            }
                        )
                        break
                    stack.pop()

        if stack:
            open_ch, open_line = stack[-1]
            static_errors.append(
                {
                    "name": "UnclosedDelimiterError",
                    "type": "Syntax Error",
                    "line": open_line,
                    "reason": f"Unclosed delimiter '{open_ch}' opened on line {open_line}.",
                    "description": f"The opening '{open_ch}' on line {open_line} is never closed with '{pairs[open_ch]}'.",
                    "solution": f"Add the missing closing '{pairs[open_ch]}' in the appropriate block.",
                }
            )

        # Line-by-line pattern checks for common C/C++/Java bugs
        for line_idx, raw_line in enumerate(code.splitlines(), start=1):
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("//") or stripped.startswith("/*"):
                continue

            # Division by literal 0
            if re.search(r"[/]\s*0(?![0-9.xX])", stripped):
                static_errors.append(
                    {
                        "name": "DivisionByZeroError",
                        "type": "Runtime Error",
                        "line": line_idx,
                        "reason": f"Division by literal zero detected on line {line_idx}.",
                        "description": f"In {language}, dividing by zero causes undefined behavior or a runtime ArithmeticException.",
                        "solution": "Validate that the denominator is non-zero before performing division.",
                    }
                )

            # Unsafe `gets()` in C/C++
            if language.upper() in ("C", "C++") and re.search(r"\bgets\s*\(", stripped):
                static_errors.append(
                    {
                        "name": "UnsafeFunctionError",
                        "type": "Security / Runtime Bug",
                        "line": line_idx,
                        "reason": "Use of unsafe `gets()` function which causes buffer overflows.",
                        "description": "`gets()` does not check buffer bounds and was removed from modern C/C++ standards.",
                        "solution": "Replace `gets(buffer)` with `fgets(buffer, sizeof(buffer), stdin)`.",
                    }
                )

            # Single `=` assignment inside `if (x = 5)`
            if re.search(r"\bif\s*\(\s*[a-zA-Z_][a-zA-Z0-9_]*\s*=\s*[^=]", stripped):
                quality_warnings.append(
                    f"Line {line_idx}: Suspicious assignment (`=`) inside `if` condition; did you mean equality comparison (`==`)?"
                )

        return {
            "valid_syntax": len(static_errors) == 0,
            "static_errors": static_errors,
            "quality_warnings": quality_warnings,
        }
