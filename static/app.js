/* multi-agent frontend logic: streaming the crew run to the page */

(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  const taskInput = $("task-input");
  const runBtn = $("run-btn");
  const runHint = $("run-hint");
  const prompts = document.querySelectorAll(".prompt-chip");
  const cards = [...document.querySelectorAll(".agent-card")];
  const flowCaption = $("flow-caption");
  const resultSection = $("result");
  const resultBody = $("result-body");
  const copyBtn = $("copy-btn");
  const errorToast = $("error-toast");
  const howLink = $("how-link");

  const CAPTIONS = {
    idle: "waiting for a task",
    running: (n) => `agent ${n + 1} of 5 is thinking…`,
    done: "everyone is back with their notes ✦",
  };

  let busy = false;
  let lastPlain = "";

  /* ---------- helpers ---------- */

  function setStep(step, state) {
    const card = cards[step];
    if (!card) return;
    card.classList.toggle("is-running", state === "running");
    card.classList.toggle("is-done", state === "done");
  }

  function resetSteps() {
    cards.forEach((card) => {
      card.classList.remove("is-running", "is-done");
    });
  }

  function showError(message) {
    if (resultSection.classList.contains("hidden")) {
      errorToast.classList.remove("hidden");
      errorToast.innerHTML =
        `<div class="err-title">oh no — something went wrong</div>` +
        `<div></div>`;
      errorToast.lastElementChild.textContent = message;
      setTimeout(() => errorToast.classList.add("hidden"), 9000);
    } else {
      resultBody.innerHTML =
        `<em style="color:var(--blush-deep)">the agents stumbled — ${String(message)}</em>`;
    }
  }

  /* minimal, safe markdown rendering (escape first, then embellish) */
  function renderText(text) {
    const esc = String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");

    let html = esc;
    html = html.replace(/^### (.*)$/gm, "<h4>$1</h4>");
    html = html.replace(/^## (.*)$/gm, "<h3>$1</h3>");
    html = html.replace(/^# (.*)$/gm, "<h2>$1</h2>");
    html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/__(.+?)__/g, "<em>$1</em>");
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    html = html.replace(/^[-*] (.*)$/gm, "<li>$1</li>");
    html = html.replace(/(<li>[\s\S]*?<\/li>)/g, (m) =>
      "<ul>" + m.replace(/<\/li>\s*<li>/g, "</li><li>") + "</ul>"
    );
    html = "<p>" + html.replace(/^\s+|\s+$/g, "").replace(/\n{2,}/g, "</p><p>").replace(/\n/g, "<br>") + "</p>";
    return html;
  }

  /* ---------- prompt chips ---------- */

  prompts.forEach((chip) => {
    chip.addEventListener("click", () => {
      taskInput.value = chip.dataset.prompt || chip.textContent;
      taskInput.focus();
    });
  });

  howLink.addEventListener("click", () => {
    $("workflow").scrollIntoView({ behavior: "smooth", block: "center" });
  });

  /* ---------- copy ---------- */

  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(lastPlain);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = lastPlain;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    copyBtn.textContent = "copied ✓";
    copyBtn.classList.add("copied");
    setTimeout(() => {
      copyBtn.textContent = "copy";
      copyBtn.classList.remove("copied");
    }, 2000);
  });

  /* ---------- download ---------- */

  async function downloadFile(format, button) {
    if (!lastPlain) return;
    if (button.classList.contains("saving")) return;

    const label = button.innerHTML;
    button.classList.add("saving");
    button.textContent = "saving…";

    try {
      const response = await fetch("/api/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format, text: lastPlain }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.error || `download failed (${response.status})`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `multi-agent-answer.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);

      button.textContent = "saved ✓";
      button.classList.add("saved");
      setTimeout(() => {
        button.innerHTML = label;
        button.classList.remove("saved");
      }, 2000);
    } catch (err) {
      showError(err.message || "could not build the file");
      button.innerHTML = label;
    } finally {
      button.classList.remove("saving");
    }
  }

  $("download-pdf").addEventListener("click", (e) => downloadFile("pdf", e.currentTarget));
  $("download-doc").addEventListener("click", (e) => downloadFile("docx", e.currentTarget));

  /* ---------- streaming run ---------- */

  function handleMessage(msg) {
    switch (msg.type) {
      case "step_start": {
        cards.forEach((card, i) => {
          setStep(i, i < msg.step ? "done" : i === msg.step ? "running" : "");
        });
        flowCaption.textContent = CAPTIONS.running(msg.step);
        flowCaption.classList.add("busy");
        break;
      }
      case "step_done":
        setStep(msg.step, "done");
        break;
      case "start":
        break;
      case "result": {
        cards.forEach((_, i) => setStep(i, "done"));
        flowCaption.textContent = CAPTIONS.done;
        flowCaption.classList.remove("busy");
        runHint.classList.add("done");
        lastPlain = msg.result;
        resultBody.innerHTML = renderText(msg.result);
        resultSection.classList.remove("hidden");
        resultSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
        break;
      }
      case "error":
        showError(msg.error || "unknown error");
        break;
      default:
        break;
    }
  }

  async function run() {
    const task = taskInput.value.trim();
    if (!task) {
      showError("write a little task first — anything works.");
      return;
    }
    if (busy) return;

    busy = true;
    runBtn.disabled = true;
    runHint.textContent = "agents on their way ✦";
    runHint.classList.add("busy");
    runHint.classList.remove("done");
    resultSection.classList.add("hidden");
    errorToast.classList.add("hidden");
    resetSteps();

    try {
      const response = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task }),
      });

      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.error || `request failed (${response.status})`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";
        for (const line of lines) {
          if (line.trim()) handleMessage(JSON.parse(line));
        }
      }
      if (buffer.trim()) handleMessage(JSON.parse(buffer.trim()));
    } catch (err) {
      showError(err.message || "could not reach the crew");
      resetSteps();
      runHint.textContent = "the crew is ready";
      runHint.classList.remove("busy", "done");
    } finally {
      busy = false;
      runBtn.disabled = false;
      if (!resultSection.classList.contains("hidden")) {
        runHint.textContent = "isn't that lovely?";
      }
    }
  }

  runBtn.addEventListener("click", run);

  taskInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      run();
    }
  });
})();