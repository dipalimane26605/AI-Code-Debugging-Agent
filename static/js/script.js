/**
 * AI Code Debugging Agent - Frontend Controller (static/js/script.js)
 * Handles:
 * - Dark/Light theme switching + CodeMirror theme synchronization
 * - CodeMirror initialization for input and corrected code editors
 * - Language mode switching (Python, Java, C, C++)
 * - Sample buggy program loading (/api/samples/<lang>)
 * - Safe source file upload (/api/upload)
 * - Code debugging (/api/debug), explanation (/api/explain), optimization (/api/optimize)
 * - Copy & download corrected code
 * - Debugging history inspection, workspace reloading, and deletion (/api/history)
 * - Contextual AI Chat Assistant (/api/chat)
 */

document.addEventListener("DOMContentLoaded", () => {
    // -------------------------------------------------------------------------
    // 1. Theme Management (Dark / Light Mode)
    // -------------------------------------------------------------------------
    const htmlRoot = document.documentElement;
    const themeToggleBtn = document.getElementById("themeToggleBtn");
    const themeIcon = document.getElementById("themeIcon");
    const themeLabel = document.getElementById("themeLabel");
    const mobileSidebarToggle = document.getElementById("mobileSidebarToggle");
    const sidebarNav = document.getElementById("sidebarNav");

    let inputEditor = null;
    let outputEditor = null;

    function applyTheme(theme) {
        htmlRoot.setAttribute("data-bs-theme", theme);
        localStorage.setItem("ai_debugger_theme", theme);
        if (themeIcon && themeLabel) {
            if (theme === "dark") {
                themeIcon.className = "bi bi-moon-stars-fill";
                themeLabel.textContent = "Dark";
            } else {
                themeIcon.className = "bi bi-sun-fill text-warning";
                themeLabel.textContent = "Light";
            }
        }
        const cmTheme = theme === "dark" ? "dracula" : "eclipse";
        if (inputEditor) inputEditor.setOption("theme", cmTheme);
        if (outputEditor) outputEditor.setOption("theme", cmTheme);
    }

    const savedTheme = localStorage.getItem("ai_debugger_theme") || "dark";
    applyTheme(savedTheme);

    if (themeToggleBtn) {
        themeToggleBtn.addEventListener("click", () => {
            const current = htmlRoot.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
            applyTheme(current);
        });
    }

    if (mobileSidebarToggle && sidebarNav) {
        mobileSidebarToggle.addEventListener("click", () => {
            sidebarNav.classList.toggle("show-sidebar");
        });
    }

    // -------------------------------------------------------------------------
    // 2. Toast Helper & Error Banner Helper
    // -------------------------------------------------------------------------
    function showToast(message) {
        const toastEl = document.getElementById("appToast");
        const toastBody = document.getElementById("appToastBody");
        if (toastEl && toastBody && window.bootstrap) {
            toastBody.textContent = message;
            const toast = new bootstrap.Toast(toastEl, { delay: 3000 });
            toast.show();
        }
    }

    function showErrorBanner(title, message) {
        const banner = document.getElementById("errorAlertBanner");
        const titleEl = document.getElementById("errorAlertTitle");
        const msgEl = document.getElementById("errorAlertMessage");
        if (banner && titleEl && msgEl) {
            titleEl.textContent = title + ": ";
            msgEl.textContent = message;
            banner.classList.remove("d-none");
            banner.classList.add("d-flex");
        }
    }

    function hideErrorBanner() {
        const banner = document.getElementById("errorAlertBanner");
        if (banner) {
            banner.classList.add("d-none");
            banner.classList.remove("d-flex");
        }
    }

    const closeErrorBannerBtn = document.getElementById("closeErrorBannerBtn");
    if (closeErrorBannerBtn) {
        closeErrorBannerBtn.addEventListener("click", hideErrorBanner);
    }

    // -------------------------------------------------------------------------
    // 3. CodeMirror Editors Setup (Main Debugging Workspace)
    // -------------------------------------------------------------------------
    function getCodeMirrorMode(language) {
        const lang = (language || "Python").toLowerCase();
        if (lang === "python") return "python";
        if (lang === "java") return "text/x-java";
        if (lang === "c") return "text/x-csrc";
        if (lang === "c++" || lang === "cpp") return "text/x-c++src";
        return "python";
    }

    const codeTextarea = document.getElementById("codeEditor");
    const correctedTextarea = document.getElementById("correctedCodeEditor");
    const languageSelect = document.getElementById("languageSelect");
    const editorLineStats = document.getElementById("editorLineStats");

    if (codeTextarea && window.CodeMirror) {
        const initialCmTheme = htmlRoot.getAttribute("data-bs-theme") === "dark" ? "dracula" : "eclipse";
        inputEditor = CodeMirror.fromTextArea(codeTextarea, {
            mode: "python",
            theme: initialCmTheme,
            lineNumbers: true,
            styleActiveLine: true,
            matchBrackets: true,
            indentUnit: 4,
            tabSize: 4,
            lineWrapping: true,
        });

        inputEditor.on("change", () => {
            if (editorLineStats) {
                editorLineStats.textContent = `Lines: ${inputEditor.lineCount()}`;
            }
            // Persist active code for the Chat page
            sessionStorage.setItem("active_debug_code", inputEditor.getValue());
        });
    }

    if (correctedTextarea && window.CodeMirror) {
        const initialCmTheme = htmlRoot.getAttribute("data-bs-theme") === "dark" ? "dracula" : "eclipse";
        outputEditor = CodeMirror.fromTextArea(correctedTextarea, {
            mode: "python",
            theme: initialCmTheme,
            lineNumbers: true,
            readOnly: false,
            matchBrackets: true,
            indentUnit: 4,
            tabSize: 4,
            lineWrapping: true,
        });
    }

    function getInputCode() {
        return inputEditor ? inputEditor.getValue() : (codeTextarea ? codeTextarea.value : "");
    }

    function setInputCode(code) {
        if (inputEditor) {
            inputEditor.setValue(code || "");
        } else if (codeTextarea) {
            codeTextarea.value = code || "";
        }
        sessionStorage.setItem("active_debug_code", code || "");
    }

    function getOutputCode() {
        return outputEditor ? outputEditor.getValue() : (correctedTextarea ? correctedTextarea.value : "");
    }

    function setOutputCode(code) {
        if (outputEditor) {
            outputEditor.setValue(code || "");
        } else if (correctedTextarea) {
            correctedTextarea.value = code || "";
        }
    }

    if (languageSelect) {
        languageSelect.addEventListener("change", () => {
            const lang = languageSelect.value;
            const mode = getCodeMirrorMode(lang);
            if (inputEditor) inputEditor.setOption("mode", mode);
            if (outputEditor) outputEditor.setOption("mode", mode);
            sessionStorage.setItem("active_debug_language", lang);
        });
    }

    // Restore workspace code if loaded from History page
    const restoredCode = sessionStorage.getItem("restore_workspace_code");
    const restoredLang = sessionStorage.getItem("restore_workspace_lang");
    if (restoredCode && codeTextarea) {
        if (restoredLang && languageSelect) {
            languageSelect.value = restoredLang;
            languageSelect.dispatchEvent(new Event("change"));
        }
        setInputCode(restoredCode);
        sessionStorage.removeItem("restore_workspace_code");
        sessionStorage.removeItem("restore_workspace_lang");
    }

    // -------------------------------------------------------------------------
    // 4. Load Sample Buggy Code & Clear Editor
    // -------------------------------------------------------------------------
    const loadSampleBtn = document.getElementById("loadSampleBtn");
    const clearEditorBtn = document.getElementById("clearEditorBtn");
    const errorInput = document.getElementById("errorInput");

    if (loadSampleBtn && languageSelect) {
        loadSampleBtn.addEventListener("click", async () => {
            hideErrorBanner();
            const lang = languageSelect.value;
            try {
                const response = await fetch(`/api/samples/${encodeURIComponent(lang)}`);
                const data = await response.json();
                if (response.ok && data.status === "success") {
                    setInputCode(data.code);
                    if (errorInput) {
                        errorInput.value = data.error_message || "";
                        sessionStorage.setItem("active_debug_error", errorInput.value);
                    }
                    showToast(`Loaded sample buggy ${data.language} program.`);
                } else {
                    showErrorBanner("Sample Error", data.message || "Could not load sample code.");
                }
            } catch (err) {
                showErrorBanner("Network Error", "Could not fetch sample program.");
            }
        });
    }

    if (clearEditorBtn) {
        clearEditorBtn.addEventListener("click", () => {
            hideErrorBanner();
            setInputCode("");
            setOutputCode("");
            if (errorInput) errorInput.value = "";
            showToast("Cleared code editor.");
        });
    }

    // -------------------------------------------------------------------------
    // 5. Source Code File Upload (/api/upload)
    // -------------------------------------------------------------------------
    const codeFileInput = document.getElementById("codeFileInput");
    if (codeFileInput) {
        codeFileInput.addEventListener("change", async (event) => {
            const file = event.target.files[0];
            if (!file) return;

            hideErrorBanner();
            const formData = new FormData();
            formData.append("file", file);

            try {
                const response = await fetch("/api/upload", {
                    method: "POST",
                    body: formData,
                });
                const data = await response.json();
                if (response.ok && data.status === "success") {
                    if (languageSelect && data.language) {
                        languageSelect.value = data.language;
                        languageSelect.dispatchEvent(new Event("change"));
                    }
                    setInputCode(data.code);
                    showToast(`Uploaded '${data.filename}' (${data.language}).`);
                } else {
                    showErrorBanner("File Upload Error", data.message || "Unsupported or invalid file.");
                }
            } catch (err) {
                showErrorBanner("Upload Failed", "An error occurred while reading the uploaded file.");
            } finally {
                codeFileInput.value = "";
            }
        });
    }

    // -------------------------------------------------------------------------
    // 6. Execute Debugging, Explanation & Optimization Calls
    // -------------------------------------------------------------------------
    const analyzeBtn = document.getElementById("analyzeBtn");
    const explainBtn = document.getElementById("explainBtn");
    const optimizeBtn = document.getElementById("optimizeBtn");
    const loadingOverlay = document.getElementById("loadingOverlay");
    const loadingStatusText = document.getElementById("loadingStatusText");

    function setLoading(isLoading, statusMessage = "Analyzing code with Gemini AI...") {
        if (loadingOverlay) {
            if (isLoading) {
                if (loadingStatusText) loadingStatusText.textContent = statusMessage;
                loadingOverlay.classList.remove("d-none");
                loadingOverlay.classList.add("d-flex");
            } else {
                loadingOverlay.classList.add("d-none");
                loadingOverlay.classList.remove("d-flex");
            }
        }
        [analyzeBtn, explainBtn, optimizeBtn].forEach((btn) => {
            if (btn) btn.disabled = isLoading;
        });
    }

    function escapeHtml(str) {
        const div = document.createElement("div");
        div.textContent = str == null ? "" : String(str);
        return div.innerHTML;
    }

    function renderAnalysisResult(data) {
        // 1. Update Corrected Code Editor
        setOutputCode(data.corrected_code || data.optimized_code || "");

        // 2. Update Summary Banner
        const summaryCard = document.getElementById("summaryCard");
        const summaryLangBadge = document.getElementById("summaryLangBadge");
        const summaryErrorCountBadge = document.getElementById("summaryErrorCountBadge");
        const summaryText = document.getElementById("summaryText");

        const errors = Array.isArray(data.errors) ? data.errors : [];
        if (summaryCard) {
            summaryCard.classList.remove("d-none");
            if (summaryLangBadge) summaryLangBadge.textContent = data.language || "Python";
            if (summaryErrorCountBadge) {
                summaryErrorCountBadge.textContent = `${errors.length} Issue(s)`;
                summaryErrorCountBadge.className =
                    errors.length > 0 ? "badge bg-danger" : "badge bg-success";
            }
            if (summaryText) summaryText.textContent = data.summary || "";
        }

        // 3. Render Changes Made
        const changesMadeList = document.getElementById("changesMadeList");
        if (changesMadeList) {
            const changes = Array.isArray(data.changes_made) ? data.changes_made : [];
            if (changes.length > 0) {
                changesMadeList.innerHTML = changes
                    .map((item) => `<li>${escapeHtml(item)}</li>`)
                    .join("");
            } else {
                changesMadeList.innerHTML = "<li>No code modifications were required.</li>";
            }
        }

        // 4. Render Detected Errors
        const errorsContainer = document.getElementById("errorsContainer");
        const errorCountPill = document.getElementById("errorCountPill");
        if (errorCountPill) {
            errorCountPill.textContent = `${errors.length} detected`;
        }
        if (errorsContainer) {
            if (errors.length === 0) {
                errorsContainer.innerHTML = `
                    <div class="text-center text-success py-4 small">
                        <i class="bi bi-check-circle-fill fs-2 d-block mb-2"></i>
                        <strong>No syntax or critical errors detected!</strong>
                        <p class="text-secondary mb-0 mt-1">Review the optimization suggestions and explanation below.</p>
                    </div>`;
            } else {
                errorsContainer.innerHTML = errors
                    .map(
                        (err) => `
                    <div class="error-card">
                        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1">
                            <span class="fw-bold text-danger-emphasis small">
                                <i class="bi bi-bug me-1"></i>${escapeHtml(err.name || err.type || "Error")}
                            </span>
                            <div class="d-flex gap-1">
                                <span class="badge text-bg-danger">${escapeHtml(err.type || "Bug")}</span>
                                <span class="badge text-bg-secondary font-monospace">Line ${escapeHtml(err.line || 1)}</span>
                            </div>
                        </div>
                        <div class="small mb-1"><strong>Reason:</strong> ${escapeHtml(err.reason || err.description)}</div>
                        <div class="small text-secondary mb-2"><strong>Why it occurs:</strong> ${escapeHtml(err.description)}</div>
                        <div class="small p-2 rounded bg-success-subtle text-success-emphasis border border-success-subtle">
                            <i class="bi bi-wrench-adjustable me-1"></i><strong>Suggested Fix:</strong> ${escapeHtml(err.solution)}
                        </div>
                    </div>`
                    )
                    .join("");
            }
        }

        // 5. Render Step-by-Step Debugging Walkthrough
        const steps = data.step_by_step_debugging || {};
        const stepMap = {
            stepWhatWrong: steps.what_is_wrong || data.summary,
            stepWhyOccurred: steps.why_it_occurred || "Analyzed control flow and syntax structure.",
            stepHowToFix: steps.how_to_fix || "Applied language-appropriate corrections.",
            stepChangesMade: steps.changes_made_summary || (data.changes_made || []).join("; "),
            stepDevLearning: steps.developer_learning || (data.learning_points || []).join("; "),
        };
        Object.entries(stepMap).forEach(([id, text]) => {
            const el = document.getElementById(id);
            if (el) el.textContent = text || "N/A";
        });

        // 6. Render Optimization Suggestions, Learning Points & Code Explanation
        const optimizationList = document.getElementById("optimizationList");
        if (optimizationList) {
            const opts = Array.isArray(data.optimization_suggestions) ? data.optimization_suggestions : [];
            optimizationList.innerHTML =
                opts.length > 0
                    ? opts.map((o) => `<li class="mb-1">${escapeHtml(o)}</li>`).join("")
                    : `<li class="text-secondary">Code follows standard practices.</li>`;
        }

        const learningPointsList = document.getElementById("learningPointsList");
        if (learningPointsList) {
            const pts = Array.isArray(data.learning_points) ? data.learning_points : [];
            learningPointsList.innerHTML =
                pts.length > 0
                    ? pts.map((p) => `<li class="mb-1">${escapeHtml(p)}</li>`).join("")
                    : `<li class="text-secondary">Always validate edge cases and inputs.</li>`;
        }

        const codeExplanationBox = document.getElementById("codeExplanationBox");
        if (codeExplanationBox) {
            codeExplanationBox.textContent = data.code_explanation || data.summary || "";
        }
    }

    async function runAgentEndpoint(endpoint, statusLabel) {
        hideErrorBanner();
        const code = getInputCode();
        const language = languageSelect ? languageSelect.value : "Python";
        const errorMessage = errorInput ? errorInput.value : "";

        if (!code || !code.trim()) {
            showErrorBanner("Empty Code Input", "Please paste or upload source code before running analysis.");
            return;
        }

        // Save context for AI Chat Assistant
        sessionStorage.setItem("active_debug_code", code);
        sessionStorage.setItem("active_debug_language", language);
        sessionStorage.setItem("active_debug_error", errorMessage);

        setLoading(true, statusLabel);
        try {
            const response = await fetch(endpoint, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    code: code,
                    language: language,
                    error_message: errorMessage,
                }),
            });
            const data = await response.json();

            if (response.ok && data.status === "success") {
                renderAnalysisResult(data);
                showToast("AI analysis completed and saved to history.");
            } else {
                // Even if API key is missing/invalid, render any static AST analysis findings if present
                if (data.static_analysis && Array.isArray(data.static_analysis.static_errors) && data.static_analysis.static_errors.length > 0) {
                    renderAnalysisResult({
                        language: language,
                        summary: "Static pre-analysis detected issue(s) prior to Gemini API call.",
                        errors: data.static_analysis.static_errors,
                        corrected_code: "",
                        changes_made: [],
                        optimization_suggestions: data.static_analysis.quality_warnings || [],
                        learning_points: [],
                    });
                }
                showErrorBanner(data.error_type || "Analysis Error", data.message || "Unable to complete analysis.");
            }
        } catch (err) {
            showErrorBanner("Network Error", "Failed to communicate with the Flask backend server.");
        } finally {
            setLoading(false);
        }
    }

    if (analyzeBtn) {
        analyzeBtn.addEventListener("click", () =>
            runAgentEndpoint("/api/debug", "Detecting errors and generating fix with Gemini AI...")
        );
    }
    if (explainBtn) {
        explainBtn.addEventListener("click", () =>
            runAgentEndpoint("/api/explain", "Generating beginner-friendly code explanation...")
        );
    }
    if (optimizeBtn) {
        optimizeBtn.addEventListener("click", () =>
            runAgentEndpoint("/api/optimize", "Optimizing code for readability and performance...")
        );
    }

    // -------------------------------------------------------------------------
    // 7. Copy & Download Corrected Code
    // -------------------------------------------------------------------------
    const copyCodeBtn = document.getElementById("copyCodeBtn");
    const downloadCodeBtn = document.getElementById("downloadCodeBtn");

    if (copyCodeBtn) {
        copyCodeBtn.addEventListener("click", async () => {
            const code = getOutputCode();
            if (!code || !code.trim()) {
                showToast("No corrected code available to copy yet.");
                return;
            }
            try {
                await navigator.clipboard.writeText(code);
                showToast("Corrected code copied to clipboard!");
            } catch (_e) {
                showToast("Could not copy automatically; please select and copy manually.");
            }
        });
    }

    if (downloadCodeBtn) {
        downloadCodeBtn.addEventListener("click", () => {
            const code = getOutputCode();
            if (!code || !code.trim()) {
                showToast("No corrected code available to download yet.");
                return;
            }
            const lang = languageSelect ? languageSelect.value : "Python";
            const extMap = { Python: "py", Java: "java", C: "c", "C++": "cpp" };
            const ext = extMap[lang] || "txt";
            const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `fixed_code.${ext}`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
            showToast(`Downloaded fixed_code.${ext}`);
        });
    }

    // -------------------------------------------------------------------------
    // 8. Debugging History Page Actions (/api/history)
    // -------------------------------------------------------------------------
    const viewButtons = document.querySelectorAll(".view-history-btn");
    const deleteButtons = document.querySelectorAll(".delete-history-btn");
    const clearAllHistoryBtn = document.getElementById("clearAllHistoryBtn");
    const loadIntoWorkspaceBtn = document.getElementById("loadIntoWorkspaceBtn");
    let activeModalRecord = null;

    viewButtons.forEach((btn) => {
        btn.addEventListener("click", async () => {
            const id = btn.getAttribute("data-id");
            try {
                const res = await fetch(`/api/history/${id}`);
                const data = await res.json();
                if (res.ok && data.status === "success" && data.record) {
                    activeModalRecord = data.record;
                    document.getElementById("modalLangBadge").textContent = data.record.language;
                    document.getElementById("modalTimestamp").textContent = data.record.created_at;
                    document.getElementById("modalSummary").textContent = data.record.summary;
                    document.getElementById("modalSourceCode").textContent = data.record.source_code;
                    document.getElementById("modalCorrectedCode").textContent =
                        data.record.corrected_code || (data.record.result && data.record.result.corrected_code) || "";

                    const errs = (data.record.result && data.record.result.errors) || [];
                    const errsContainer = document.getElementById("modalErrorsList");
                    if (errs.length === 0) {
                        errsContainer.innerHTML = `<p class="text-success mb-0">No errors recorded for this session.</p>`;
                    } else {
                        errsContainer.innerHTML = errs
                            .map(
                                (e) => `
                            <div class="error-card">
                                <strong>Line ${escapeHtml(e.line)} - ${escapeHtml(e.name || e.type)}:</strong>
                                <div>${escapeHtml(e.description)}</div>
                                <div class="text-success mt-1"><strong>Fix:</strong> ${escapeHtml(e.solution)}</div>
                            </div>`
                            )
                            .join("");
                    }

                    const modalEl = document.getElementById("historyDetailModal");
                    if (modalEl && window.bootstrap) {
                        const modal = new bootstrap.Modal(modalEl);
                        modal.show();
                    }
                }
            } catch (_err) {
                showToast("Could not load history item details.");
            }
        });
    });

    if (loadIntoWorkspaceBtn) {
        loadIntoWorkspaceBtn.addEventListener("click", () => {
            if (activeModalRecord) {
                sessionStorage.setItem("restore_workspace_code", activeModalRecord.source_code);
                sessionStorage.setItem("restore_workspace_lang", activeModalRecord.language);
                window.location.href = "/";
            }
        });
    }

    deleteButtons.forEach((btn) => {
        btn.addEventListener("click", async () => {
            const id = btn.getAttribute("data-id");
            try {
                const res = await fetch(`/api/history/${id}`, { method: "DELETE" });
                const data = await res.json();
                if (res.ok && data.status === "success") {
                    const row = document.getElementById(`history-row-${id}`);
                    if (row) row.remove();
                    showToast(`Deleted history record #${id}.`);
                }
            } catch (_err) {
                showToast("Failed to delete history entry.");
            }
        });
    });

    if (clearAllHistoryBtn) {
        clearAllHistoryBtn.addEventListener("click", async () => {
            try {
                const res = await fetch("/api/history", { method: "DELETE" });
                const data = await res.json();
                if (res.ok && data.status === "success") {
                    window.location.reload();
                }
            } catch (_err) {
                showToast("Failed to clear history.");
            }
        });
    }

    // -------------------------------------------------------------------------
    // 9. AI Chat Assistant Page (/api/chat)
    // -------------------------------------------------------------------------
    const chatForm = document.getElementById("chatForm");
    const chatUserInput = document.getElementById("chatUserInput");
    const chatMessagesBox = document.getElementById("chatMessagesBox");
    const chatCodeContext = document.getElementById("chatCodeContext");
    const chatErrorContext = document.getElementById("chatErrorContext");
    const chatLanguageSelect = document.getElementById("chatLanguageSelect");
    const clearChatBtn = document.getElementById("clearChatBtn");
    const quickChatPrompts = document.querySelectorAll(".quick-chat-prompt");

    let chatHistory = [];
    const chatSessionId = "session-" + Date.now();

    // Pre-populate chat code context from workspace sessionStorage
    if (chatCodeContext) {
        const savedCode = sessionStorage.getItem("active_debug_code");
        const savedLang = sessionStorage.getItem("active_debug_language");
        const savedErr = sessionStorage.getItem("active_debug_error");
        if (savedCode) chatCodeContext.value = savedCode;
        if (savedLang && chatLanguageSelect) chatLanguageSelect.value = savedLang;
        if (savedErr && chatErrorContext) chatErrorContext.value = savedErr;
    }

    function formatChatReply(text) {
        // Safely escape HTML first, then format ```code``` blocks and bold text
        let safe = escapeHtml(text);
        safe = safe.replace(/```([a-zA-Z0-9_+]*)\n([\s\S]*?)```/g, "<pre><code>$2</code></pre>");
        safe = safe.replace(/`([^`]+)`/g, "<code>$1</code>");
        safe = safe.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
        safe = safe.replace(/\n/g, "<br>");
        return safe;
    }

    function appendChatBubble(role, text, toolBadge = "") {
        if (!chatMessagesBox) return;
        const wrapper = document.createElement("div");
        const isUser = role === "user";
        wrapper.className = `chat-bubble ${isUser ? "user-bubble" : "assistant-bubble"} mb-3 p-3 rounded-3`;

        const headerLabel = isUser
            ? `<div class="fw-bold small text-primary-emphasis mb-1"><i class="bi bi-person-fill me-1"></i>You</div>`
            : `<div class="d-flex justify-content-between align-items-center mb-1">
                   <span class="fw-bold small text-primary"><i class="bi bi-robot me-1"></i>AI Code Debugging Agent</span>
                   ${toolBadge ? `<span class="badge bg-secondary-subtle text-secondary-emphasis font-monospace" style="font-size:0.68rem;">${escapeHtml(toolBadge)}</span>` : ""}
               </div>`;

        wrapper.innerHTML = `${headerLabel}<div class="small">${isUser ? escapeHtml(text) : formatChatReply(text)}</div>`;
        chatMessagesBox.appendChild(wrapper);
        chatMessagesBox.scrollTop = chatMessagesBox.scrollHeight;
    }

    async function sendChatMessage(messageText) {
        if (!messageText || !messageText.trim()) return;
        const code = chatCodeContext ? chatCodeContext.value : "";
        const language = chatLanguageSelect ? chatLanguageSelect.value : "Python";
        const errorMessage = chatErrorContext ? chatErrorContext.value : "";

        appendChatBubble("user", messageText);
        if (chatUserInput) chatUserInput.value = "";

        const sendBtn = document.getElementById("chatSendBtn");
        if (sendBtn) sendBtn.disabled = true;

        try {
            const response = await fetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: messageText,
                    code: code,
                    language: language,
                    error_message: errorMessage,
                    history: chatHistory,
                    session_id: chatSessionId,
                }),
            });
            const data = await response.json();

            if (response.ok && data.status === "success") {
                chatHistory.push({ role: "user", content: messageText });
                chatHistory.push({ role: "assistant", content: data.reply });
                appendChatBubble("assistant", data.reply, data.selected_tool || "");
            } else {
                appendChatBubble(
                    "assistant",
                    `[${data.error_type || "Error"}] ${data.message || "Could not process your request."}`
                );
            }
        } catch (_err) {
            appendChatBubble("assistant", "Network error while contacting the Flask server.");
        } finally {
            if (sendBtn) sendBtn.disabled = false;
        }
    }

    if (chatForm) {
        chatForm.addEventListener("submit", (e) => {
            e.preventDefault();
            if (chatUserInput) {
                sendChatMessage(chatUserInput.value);
            }
        });
    }

    quickChatPrompts.forEach((btn) => {
        btn.addEventListener("click", () => {
            const promptText = btn.getAttribute("data-prompt");
            sendChatMessage(promptText);
        });
    });

    if (clearChatBtn && chatMessagesBox) {
        clearChatBtn.addEventListener("click", () => {
            chatHistory = [];
            chatMessagesBox.innerHTML = `
                <div class="chat-bubble assistant-bubble mb-3 p-3 rounded-3">
                    <div class="fw-bold small text-primary mb-1">
                        <i class="bi bi-robot me-1"></i>AI Code Debugging Agent
                    </div>
                    <div class="small">
                        Conversation reset. Ask a new question about your code!
                    </div>
                </div>`;
        });
    }
});
