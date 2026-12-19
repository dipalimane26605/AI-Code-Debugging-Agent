# AI Code Debugging Agent

An end-to-end, beginner-friendly **LLM-powered AI Code Debugging Agent** built with **Python**, **Flask**, **SQLite**, **Bootstrap 5**, **CodeMirror 5**, and the official **Google GenAI Python SDK (`google-genai`)**.

---

## 1. Project Introduction

**AI Code Debugging Agent** is an intelligent developer studio designed to help engineering students and software developers detect, understand, fix, and optimize programming errors across **Python**, **Java**, **C**, and **C++**. It combines safe non-executing static analysis (using the [Python `ast` module](https://docs.python.org/3/builtins/functions.html) for Python and structural pre-checks for C-family languages) with deep semantic code reasoning powered by the [Google Gen AI SDK (`google-genai`)](https://pypi.org/project/google-genai/).

## 2. Problem Statement

Engineering students and beginner programmers frequently struggle with cryptic compiler messages, stack traces, off-by-one loop errors, uninitialized pointers, and subtle logical bugs. Traditional compilers report *where* a syntax failure occurred but rarely explain *why* it happened in plain language or how to refactor the code safely. Furthermore, running untrusted code to debug it poses severe security risks.

## 3. Project Objectives

1. **Multi-Language Debugging**: Provide instant syntax, runtime, logical, and code-quality analysis for **Python**, **Java**, **C**, and **C++**.
2. **Educational Step-by-Step Explanations**: Answer the 5 core debugging questions for every submission (*What is wrong? Why did it occur? How can it be fixed? What changes were made? What can the developer learn?*).
3. **Zero-Execution Security**: Analyze all uploaded and pasted source code strictly as text and Abstract Syntax Trees (AST) without ever executing user code on the server.
4. **Persistent History & Contextual AI Chat**: Save debugging sessions in [SQLite](https://docs.python.org/3/library/sqlite3.html) and provide a follow-up AI Chat Assistant that remembers the active code context.

## 4. Main Features

- **A. Multi-Language Code Input**: Interactive [CodeMirror 5](https://github.com/codemirror/codemirror5) editor with syntax highlighting for Python, Java, C, and C++, file upload support (`.py`, `.java`, `.c`, `.cpp`, `.h`, `.hpp`, `.txt`), and 1-click built-in sample buggy programs.
- **B. Hybrid Static + AI Error Detection**: Combines deterministic Python AST checks and C/C++/Java structural heuristics with Gemini AI analysis.
- **C. Detailed Error Explanations**: Displays error name, category badge, approximate line number, technical reason, beginner-friendly explanation, and concrete fix.
- **D. AI Code Correction**: Generates complete corrected source code in a dedicated side-by-side editor with **Copy Code** and **Download** buttons.
- **E. Step-by-Step Debugging Walkthrough**: Answers all 5 pedagogical debugging questions clearly.
- **F. Code Optimization**: Refactors code for readability, algorithmic efficiency, and language best practices.
- **G. Persistent SQLite Debugging History**: Stores, views, reloads into workspace, and deletes past sessions.
- **H. Contextual AI Chat Assistant**: Supports multi-turn follow-up questions with intelligent tool routing (`select_tool_for_request`) and quick-prompt chips.

## 5. Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Backend Framework** | [Python Flask 3.x](https://flask.palletsprojects.com/) | REST API endpoints, template rendering, file upload validation |
| **AI Integration** | [Google Gen AI SDK (`google-genai`)](https://googleapis.github.io/python-genai/) | Official Python SDK for `gemini-2.5-flash` structured JSON & chat |
| **Static Analysis** | [Python `ast` Module](https://docs.python.org/3/library/index.html) | Safe, non-executing syntax & AST bug detection for Python |
| **Database** | [SQLite (`sqlite3`)](https://docs.python.org/3/library/sqlite3.html) | Local persistent storage for debugging history & chat logs |
| **Frontend UI** | [Bootstrap 5.3](https://getbootstrap.com/docs/5.3/getting-started/introduction/) + Custom CSS | Responsive developer dashboard with Dark & Light themes |
| **Code Editor** | [CodeMirror 5](https://github.com/codemirror/codemirror5) | Syntax-highlighted source code input & corrected code viewer |
| **Config Management** | `python-dotenv` | Loads `GEMINI_API_KEY` from `.env` without hardcoding secrets |

## 6. System Architecture

1. **Presentation Layer (`templates/`, `static/`)**: Responsive Bootstrap 5 + CodeMirror 5 frontend communicating asynchronously via `fetch()` JSON requests.
2. **Application Layer (`app.py`, `config.py`)**: Flask routes enforcing file extension whitelists, upload size limits (`512 KB`), and input validation.
3. **Agent & Analysis Layer (`ai_agent.py`, `utils/code_analyzer.py`, `utils/response_parser.py`)**: Runs static pre-checks, builds language-specific prompts, calls `client.models.generate_content()` via `google-genai`, and normalizes the JSON output schema.
4. **Persistence Layer (`database/db_manager.py`)**: Thread-safe SQLite manager persisting `debug_history` and `chat_messages`.

## 7. Project Folder Structure

```text
AI-Code-Debugging-Agent/
│
├── app.py                      # Main Flask application & REST API routes
├── ai_agent.py                 # Gemini AI Agent & 7 modular agent functions
├── config.py                   # Environment & security configuration
├── requirements.txt            # Python package dependencies
├── .env.example                # Template for .env configuration
├── .gitignore                  # Excludes .env, venv/, and *.db from Git
├── README.md                   # Complete project documentation
│
├── utils/
│   ├── __init__.py
│   ├── code_analyzer.py        # Safe Python AST & C/C++/Java static analyzer
│   └── response_parser.py      # JSON extraction & schema validation
│
├── database/
│   ├── __init__.py
│   └── db_manager.py           # SQLite database manager for history & chat
│
├── templates/
│   ├── base.html               # Sidebar navigation, topbar & theme toggle
│   ├── index.html              # Main debugging studio workspace
│   ├── history.html            # SQLite debugging history viewer
│   └── chat.html               # Contextual AI Chat Assistant page
│
├── static/
│   ├── css/
│   │   └── style.css           # Responsive dark/light developer styling
│   ├── js/
│   │   └── script.js           # Editor, API, history & chat frontend logic
│   └── images/
│       └── logo.svg            # Application vector icon
│
├── samples/                    # Sample buggy programs for all 4 languages
│   ├── buggy_python.py
│   ├── BuggyJava.java
│   ├── buggy_c.c
│   └── buggy_cpp.cpp
│
└── tests/                      # Automated unit & integration test suite
    ├── __init__.py
    ├── test_analyzer.py
    ├── test_response_parser.py
    └── test_app_and_agent.py
```

## 8. Python Installation Instructions (Windows 10/11, macOS, Linux)

1. Download and install **Python 3.10 – 3.12+** from the [Official Python Website](https://docs.python.org/).
2. On **Windows 10/11**, ensure you check **"Add python.exe to PATH"** during installation.
3. Verify your installation in Command Prompt or PowerShell:
   ```bash
   python --version
   pip --version
   ```

## 9. Virtual Environment Setup & Dependency Installation

Open a terminal inside the `AI-Code-Debugging-Agent` directory and run:

### Windows (Command Prompt / PowerShell)
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### macOS / Linux
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 10. Gemini API Key Generation & `.env` Configuration

1. Visit [Google AI Studio](https://aistudio.google.com/docs/libraries) and sign in with your Google account.
2. Click **Get API key** -> **Create API key** and copy your key.
3. Copy `.env.example` to `.env` in the project root:
   - **Windows**: `copy .env.example .env`
   - **macOS/Linux**: `cp .env.example .env`
4. Open `.env` in any text editor and paste your key:
   ```env
   GEMINI_API_KEY=AIzaSyYourActualGeminiAPIKeyHere
   GEMINI_MODEL=gemini-2.5-flash
   ```

## 11. How to Run the Project

Start the Flask server:

```bash
python app.py
```

Open your web browser and navigate to:

```text
http://127.0.0.1:5000
```

## 12. How to Use Each Feature

1. **Debug Source Code**: Select a language (`Python`, `Java`, `C`, or `C++`), paste code or click **Load Sample Buggy Code** (or upload a file), optionally paste a compiler traceback, and click **Analyze & Debug Code**.
2. **Explain or Optimize Code**: Click **Explain Code** for a student-friendly walkthrough or **Optimize Code** for refactored, high-performance code.
3. **Copy or Download Fix**: Click **Copy Code** or **Download** above the AI Corrected Code editor.
4. **AI Chat Assistant**: Click **AI Chat Assistant** in the sidebar (your active code transfers automatically) and click any quick prompt or type a custom question.
5. **Debugging History**: Click **Debugging History** in the sidebar to view past analyses, inspect full diffs in a modal, reload code into the workspace, or delete records.

## 13. Running Automated Tests

Run the full test suite with `pytest`:

```bash
pytest -v
```

## 14. Common Errors and Solutions

| Symptom / Error Type | Cause | Solution |
| :--- | :--- | :--- |
| `MissingAPIKeyError` (HTTP 401) | `.env` file is missing or `GEMINI_API_KEY` is still set to `your_api_key_here`. | Copy `.env.example` to `.env` and add a valid Gemini API key. |
| `InvalidAPIKeyError` (HTTP 401) | The API key has a typo, extra spaces, or was revoked. | Generate a fresh key in Google AI Studio and update `.env`. |
| `QuotaExceededError` (HTTP 429) | Free-tier rate limit (RPM/RPD) reached on Gemini API. | Wait 30–60 seconds before retrying or check quota in Google AI Studio. |
| `ValidationError: Unsupported file extension` | Uploaded a binary or unsupported file type (e.g., `.exe`, `.pdf`). | Upload plain-text source files: `.py`, `.java`, `.c`, `.cpp`, `.h`, `.hpp`, or `.txt`. |
