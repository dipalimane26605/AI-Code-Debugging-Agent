"""
Unit tests for `utils/code_analyzer.py` (`tests/test_analyzer.py`).
Compatible with both `pytest` and `python -m unittest`.
Verifies static code analysis across Python, Java, C, C++, and empty inputs.
"""

import unittest
from utils.code_analyzer import StaticCodeAnalyzer


class TestStaticCodeAnalyzer(unittest.TestCase):
    """Test suite for StaticCodeAnalyzer across all 4 supported languages."""

    def test_empty_code_submission(self) -> None:
        """Test #10: Empty code submission returns Input Error."""
        result = StaticCodeAnalyzer.analyze("   \n  ", language="Python")
        self.assertFalse(result["valid_syntax"])
        self.assertEqual(len(result["static_errors"]), 1)
        self.assertEqual(result["static_errors"][0]["name"], "EmptyCodeError")

    def test_python_syntax_error_detection(self) -> None:
        """Test #1: Python syntax error detection via AST."""
        buggy_py = "def greet(name)\n    return f'Hello {name}'\n"
        result = StaticCodeAnalyzer.analyze(buggy_py, language="Python")
        self.assertFalse(result["valid_syntax"])
        self.assertEqual(len(result["static_errors"]), 1)
        err = result["static_errors"][0]
        self.assertEqual(err["name"], "SyntaxError")
        self.assertEqual(err["line"], 1)

    def test_python_ast_division_by_zero_and_mutable_default(self) -> None:
        """Verify Python AST detects division by zero literal and mutable defaults."""
        code = (
            "def add_item(x, items=[]):\n"
            "    items.append(x)\n"
            "    return 100 / 0\n"
        )
        result = StaticCodeAnalyzer.analyze(code, language="Python")
        self.assertFalse(result["valid_syntax"])
        error_names = {e["name"] for e in result["static_errors"]}
        self.assertIn("ZeroDivisionError", error_names)
        self.assertIn("MutableDefaultArgument", error_names)

    def test_java_code_error_analysis(self) -> None:
        """Test #2: Java code static delimiter & division-by-zero analysis."""
        java_code = (
            "public class Test {\n"
            "    public static void main(String[] args) {\n"
            "        int x = 10 / 0;\n"
            "    \n"
        )
        result = StaticCodeAnalyzer.analyze(java_code, language="Java")
        self.assertFalse(result["valid_syntax"])
        names = {e["name"] for e in result["static_errors"]}
        self.assertIn("UnclosedDelimiterError", names)
        self.assertIn("DivisionByZeroError", names)

    def test_c_programming_error_analysis(self) -> None:
        """Test #3: C programming unsafe `gets()` and assignment-in-if detection."""
        c_code = (
            "#include <stdio.h>\n"
            "int main() {\n"
            "    char buf[16];\n"
            "    gets(buf);\n"
            "    int x = 1;\n"
            "    if (x = 0) { return 1; }\n"
            "    return 0;\n"
            "}\n"
        )
        result = StaticCodeAnalyzer.analyze(c_code, language="C")
        self.assertFalse(result["valid_syntax"])
        names = {e["name"] for e in result["static_errors"]}
        self.assertIn("UnsafeFunctionError", names)
        self.assertTrue(any("assignment" in w.lower() for w in result["quality_warnings"]))

    def test_cpp_code_error_analysis(self) -> None:
        """Test #4: C++ unbalanced delimiter and division-by-zero pre-check."""
        cpp_code = (
            "#include <iostream>\n"
            "int main() {\n"
            "    int val = 50 / 0;\n"
            "    std::cout << val << std::endl;\n"
            "}\n"
        )
        result = StaticCodeAnalyzer.analyze(cpp_code, language="C++")
        self.assertFalse(result["valid_syntax"])
        self.assertEqual(result["static_errors"][0]["name"], "DivisionByZeroError")


if __name__ == "__main__":
    unittest.main()
