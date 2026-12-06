/**
 * coding.js - Coding practice: problem list, editor, and in-browser test runner.
 *
 * Code never runs on the server. JavaScript runs in a Web Worker and Python
 * runs in a Pyodide Web Worker. A worker that exceeds the time limit is
 * terminated, so an infinite loop can't freeze the page.
 */

const TIME_LIMIT_MS = { javascript: 4000, python: 8000 };

const state = {
  list: [],
  problem: null,
  lang: store.get("mi.lang", "python"),
  level: "all",
  query: "",
  solved: new Set(store.get("mi.solved", [])),
  startedAt: Date.now(),
  running: false,
};
let editor = null;
let pyWorker = null;

/* ------------------------------------------------------------------ editor */
function initEditor() {
  const host = $("#editor");
  if (window.CodeMirror) {
    editor = CodeMirror(host, {
      mode: "python",
      lineNumbers: true,
      indentUnit: 4,
      tabSize: 4,
      matchBrackets: true,
      autoCloseBrackets: true,
      styleActiveLine: true,
      extraKeys: {
        Tab: (cm) => (cm.somethingSelected() ? cm.indentSelection("add") : cm.replaceSelection(" ".repeat(cm.getOption("indentUnit")))),
      },
    });
    editor.on("change", saveCode);
  } else {
    // CDN unavailable: a plain textarea still works.
    const ta = document.createElement("textarea");
    ta.className = "fallback-editor";
    ta.spellcheck = false;
    host.appendChild(ta);
    editor = {
      getValue: () => ta.value, setValue: (v) => { ta.value = v; },
      setOption: () => {}, refresh: () => {}, focus: () => ta.focus(),
    };
    ta.addEventListener("input", saveCode);
  }
}

function codeKey() { return state.problem ? `mi.code.${state.problem.id}.${state.lang}` : null; }
function saveCode() { const k = codeKey(); if (k) store.set(k, editor.getValue()); }

function starterFor(p, lang) {
  if (p.starter) return p.starter[lang];
  const fn = p.function[lang];
  if (lang === "python") {
    const args = p.params.map((x) => `${x.name}: ${x.py}`).join(", ");
    return `from typing import List\n\n\ndef ${fn}(${args}) -> ${p.returns.py}:\n    pass\n`;
  }
  const doc = p.params.map((x) => ` * @param {${x.js}} ${x.name}`).join("\n");
  return `/**\n${doc}\n * @return {${p.returns.js}}\n */\nfunction ${fn}(${p.params.map((x) => x.name).join(", ")}) {\n  \n}\n`;
}

function loadCode() {
  const p = state.problem;
  editor.setOption("mode", state.lang === "python" ? "python" : "javascript");
  editor.setOption("indentUnit", state.lang === "python" ? 4 : 2);
  editor.setValue(store.get(codeKey(), null) ?? starterFor(p, state.lang));
}

/* ------------------------------------------------------------- problem list */
async function loadList() {
  try {
    state.list = await api("/api/coding/problems");
    renderList();
    const wanted = new URLSearchParams(location.search).get("p") || store.get("mi.lastProblem", null);
    openProblem(state.list.find((p) => p.id === wanted) ? wanted : state.list[0].id);
  } catch (e) {
    $("#problem-list").innerHTML = `<div class="empty">${escapeHtml(e.message)}</div>`;
  }
}

function renderList() {
  const q = state.query.toLowerCase();
  const items = state.list.filter((p) =>
    (state.level === "all" || p.difficulty === state.level) &&
    (!q || p.title.toLowerCase().includes(q) || p.topics.some((t) => t.toLowerCase().includes(q))));
  $("#problem-list").innerHTML = items.length ? items.map((p) => `
    <button class="problem-item" data-id="${p.id}" aria-current="${state.problem && state.problem.id === p.id}">
      <span class="problem-item-title"><span>${escapeHtml(p.title)}</span>${state.solved.has(p.id) ? icon("check-circle", "i-sm solved-mark") : ""}</span>
      <span class="row" style="gap:8px">${difficultyPill(p.difficulty)}<span class="problem-item-topics">${escapeHtml(p.topics.join(" · "))}</span></span>
    </button>`).join("") : '<div class="empty">No problems match.</div>';
  $$("#problem-list .problem-item").forEach((b) => b.addEventListener("click", () => openProblem(b.dataset.id)));
}

async function openProblem(id) {
  try {
    const p = await api(`/api/coding/problems/${encodeURIComponent(id)}`);
    store.set("mi.lastProblem", id);
    showProblem(p);
  } catch (e) { toast(e.message); }
}

async function openLeetCode(mode) {
  const btn = mode === "daily" ? $("#lc-daily") : $("#lc-random");
  const label = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>Fetching from LeetCode';
  try {
    const level = state.level === "all" ? "" : state.level;
    const p = await api(`/api/coding/leetcode?mode=${mode}&difficulty=${encodeURIComponent(level)}`);
    showProblem(p);
  } catch (e) {
    toast(e.message, 4000);
  } finally {
    btn.disabled = false;
    btn.innerHTML = label;
  }
}

function showProblem(p) {
  state.problem = p;
  state.startedAt = Date.now();
  const external = p.source === "leetcode";
  renderList();

  const examples = (p.examples || []).map((ex, i) => `
    <div class="example">
      <div><b>Input</b>${escapeHtml(ex.input)}</div>
      <div><b>Output</b>${escapeHtml(ex.output)}</div>
      ${ex.explanation ? `<div><b>Why</b>${escapeHtml(ex.explanation)}</div>` : ""}
    </div>`).join("");
  const hints = (p.hints || []).map((h, i) => `<details class="reveal"><summary>Hint ${i + 1}${icon("arrow-right", "i-sm")}</summary><div>${escapeHtml(h)}</div></details>`).join("");
  const approach = p.approach ? `<details class="reveal"><summary>Optimal approach${icon("arrow-right", "i-sm")}</summary><div>${escapeHtml(p.approach.summary)}<div class="row" style="margin-top:8px"><span class="pill">Time ${escapeHtml(p.approach.time)}</span><span class="pill">Space ${escapeHtml(p.approach.space)}</span></div></div></details>` : "";

  // Built-in descriptions are authored in this repo; LeetCode HTML is sanitised server-side.
  $("#problem").innerHTML = `
    <div class="problem-inner fade-in">
      ${external ? `<div class="eyebrow" style="margin-bottom:8px">LeetCode${p.date ? " · daily problem" : ""}</div>` : ""}
      <h1 class="display">${escapeHtml(p.title)}</h1>
      <div class="problem-tags">${difficultyPill(p.difficulty)}${p.topics.map((t) => `<span class="pill">${escapeHtml(t)}</span>`).join("")}</div>
      <div class="prose">${p.description}</div>
      ${examples ? `<div class="section-title">Examples</div>${examples}` : ""}
      ${p.constraints && p.constraints.length ? `<div class="section-title">Constraints</div><ul class="prose">${p.constraints.map((c) => `<li>${escapeHtml(c)}</li>`).join("")}</ul>` : ""}
      ${hints || approach ? `<div class="section-title">Stuck?</div>${hints}${approach}` : ""}
      ${external ? `<div class="callout" style="margin-top:20px">LeetCode's test cases aren't public, so <b>Run</b> executes your code as a scratchpad. Add print statements to check it, then submit on LeetCode.</div>` : ""}
    </div>`;
  $("#problem").scrollTop = 0;

  $("#submit-btn").hidden = external;
  $("#lc-link").hidden = !external;
  if (external) $("#lc-link").href = p.url;
  $("#run-btn").title = external ? "Run your code and show its output" : "Run the example tests (Ctrl+')";

  loadCode();
  $("#tab-tests").innerHTML = `<div class="empty" style="padding:20px">${external ? "Run to see your program's output in the Console tab." : "Run your code to see results."}</div>`;
  $("#console-out").textContent = "Nothing printed yet.";
  $("#run-status").textContent = "";
  history.replaceState(null, "", external ? "/coding" : `/coding?p=${p.id}`);
  setTimeout(() => editor.refresh(), 0);
}

/* ------------------------------------------------------------------ running */
let pyReady = null;   // Promise that resolves once Pyodide has loaded in the worker

function getPyWorker() {
  if (!pyWorker) {
    pyWorker = new Worker("/static/js/runner-py.worker.js");
    pyReady = new Promise((resolve, reject) => {
      pyWorker.onmessage = (e) => {
        if (e.data.ready) resolve();
        else if (e.data.error) reject(new Error(e.data.error));
      };
      pyWorker.onerror = () => reject(new Error("Python could not be loaded. Check your connection."));
    });
  }
  return pyWorker;
}

async function execute(lang, payload) {
  const limit = TIME_LIMIT_MS[lang];
  let worker;
  if (lang === "python") {
    worker = getPyWorker();
    try {
      $("#run-status").textContent = "Loading Python (first run only)...";
      await pyReady;
    } catch (e) {
      pyWorker = null;
      return { error: e.message, logs: [] };
    }
  } else {
    worker = new Worker("/static/js/runner-js.worker.js");
  }
  return new Promise((resolve) => {
    const finish = (data) => {
      clearTimeout(timer);
      worker.onmessage = null;
      if (lang === "javascript") worker.terminate();
      resolve(data);
    };
    const timer = setTimeout(() => {
      worker.terminate();
      if (lang === "python") pyWorker = null; // a fresh interpreter loads next run
      finish({ error: `Time limit exceeded (${limit / 1000}s). Look for an infinite loop or an approach that is too slow.`, logs: [] });
    }, limit);
    worker.onmessage = (e) => finish(e.data);
    worker.onerror = (e) => finish({ error: e.message || "The runner crashed.", logs: [] });
    $("#run-status").innerHTML = '<span class="row" style="gap:6px"><span class="spinner"></span>Running</span>';
    worker.postMessage(payload);
  });
}

function normalise(value, mode) {
  if (!Array.isArray(value)) return value;
  if (mode === "unordered") return [...value].sort(cmp);
  if (mode === "unordered_nested") return value.map((g) => (Array.isArray(g) ? [...g].sort(cmp) : g)).sort(cmp);
  return value;
}
function cmp(a, b) { const x = JSON.stringify(a), y = JSON.stringify(b); return x < y ? -1 : x > y ? 1 : 0; }
function same(a, b, mode) { return JSON.stringify(normalise(a, mode)) === JSON.stringify(normalise(b, mode)); }
const show = (v) => (v === undefined ? "undefined" : JSON.stringify(v));

async function run(all) {
  const p = state.problem;
  if (!p || state.running) return;
  const external = p.source === "leetcode";
  if (all && external) return;
  state.running = true;
  $("#run-btn").disabled = $("#submit-btn").disabled = true;
  $("#run-status").innerHTML = '<span class="row" style="gap:6px"><span class="spinner"></span>Running</span>';

  const tests = external ? [] : (all ? p.tests : p.tests.slice(0, p.visible));
  $("#tab-tests").innerHTML = `<div class="empty" style="padding:20px">${all ? "Running all tests..." : "Running example tests..."}</div>`;
  const started = performance.now();
  const out = await execute(state.lang, { code: editor.getValue(), fn: external ? "" : p.function[state.lang], tests });
  const elapsed = Math.round(performance.now() - started);

  state.running = false;
  $("#run-btn").disabled = $("#submit-btn").disabled = false;
  $("#run-status").textContent = `${elapsed} ms`;
  $("#console-out").innerHTML = (out.logs && out.logs.length ? escapeHtml(out.logs.join("\n")) : '<span class="subtle">Nothing printed.</span>')
    + (out.error ? `\n<span class="err">${escapeHtml(out.error)}</span>` : "");

  if (external) { selectTab("console"); return; }
  if (out.error) {
    $("#tab-tests").innerHTML = `<div class="result-summary fail">${icon("x-circle")}Error</div><pre class="console-out err">${escapeHtml(out.error)}</pre>`;
    selectTab("tests");
    return;
  }

  const rows = out.results.map((r, i) => ({ ...r, test: tests[i], pass: !r.error && same(r.got, tests[i].expected, p.compare) }));
  const passed = rows.filter((r) => r.pass).length;
  const allPass = passed === rows.length;
  if (all && allPass) {
    state.solved.add(p.id);
    store.set("mi.solved", [...state.solved]);
    renderList();
  }
  const title = allPass ? (all ? "Accepted" : "Examples pass") : "Wrong answer";
  $("#tab-tests").innerHTML = `
    <div class="result-summary ${allPass ? "pass" : "fail"}">${icon(allPass ? "check-circle" : "x-circle")}${title}<span class="subtle" style="font-weight:400">${passed} / ${rows.length} tests passed${all && allPass ? ` · solved in ${formatClock((Date.now() - state.startedAt) / 1000)}` : ""}</span></div>
    ${!all && allPass ? '<p class="subtle" style="margin:-4px 0 12px">Now press Submit to run the hidden tests.</p>' : ""}
    ${rows.map((r, i) => {
      const hidden = i >= p.visible;
      const head = `${icon(r.pass ? "check-circle" : "x-circle")}${hidden ? "Hidden test" : "Test"} ${i + 1}<span class="subtle" style="margin-left:auto;font-weight:400">${r.ms.toFixed(1)} ms</span>`;
      const showBody = !r.pass && (!hidden || rows.filter((x) => !x.pass)[0] === r);
      const body = showBody ? `<div class="case-body">
          <div><b>Input</b>${escapeHtml(r.test.args.map(show).join(", "))}</div>
          <div><b>Expected</b>${escapeHtml(show(r.test.expected))}</div>
          <div><b>Got</b>${escapeHtml(r.error || show(r.got))}</div></div>` : "";
      return `<div class="case ${r.pass ? "pass" : "fail"}"><div class="case-head">${head}</div>${body}</div>`;
    }).join("")}`;
  selectTab("tests");
}

function selectTab(name) {
  $$(".tab").forEach((t) => t.setAttribute("aria-selected", String(t.dataset.tab === name)));
  $("#tab-tests").hidden = name !== "tests";
  $("#tab-console").hidden = name !== "console";
}

/* ------------------------------------------------------------------- wiring */
document.addEventListener("DOMContentLoaded", () => {
  initEditor();
  $("#lang").value = state.lang;
  $("#lang").addEventListener("change", (e) => {
    state.lang = e.target.value;
    store.set("mi.lang", state.lang);
    if (state.problem) loadCode();
  });
  $("#reset-code").addEventListener("click", () => {
    if (!state.problem) return;
    editor.setValue(starterFor(state.problem, state.lang));
    toast("Code reset to the starter template");
  });
  $("#run-btn").addEventListener("click", () => run(false));
  $("#submit-btn").addEventListener("click", () => run(true));
  $("#lc-daily").addEventListener("click", () => openLeetCode("daily"));
  $("#lc-random").addEventListener("click", () => openLeetCode("random"));
  $$(".tab").forEach((t) => t.addEventListener("click", () => selectTab(t.dataset.tab)));
  $("#search").addEventListener("input", (e) => { state.query = e.target.value; renderList(); });
  $$("#seg-level button").forEach((b) => b.addEventListener("click", () => {
    $$("#seg-level button").forEach((x) => x.setAttribute("aria-pressed", "false"));
    b.setAttribute("aria-pressed", "true");
    state.level = b.dataset.value;
    renderList();
  }));
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); run(true); }
    if ((e.ctrlKey || e.metaKey) && e.key === "'") { e.preventDefault(); run(false); }
  });
  setInterval(() => { $("#timer-val").textContent = formatClock((Date.now() - state.startedAt) / 1000); }, 1000);
  loadList();
});
