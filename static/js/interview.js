/**
 * interview.js - The voice interview.
 *
 * Flow:  setup -> ask question (interviewer speaks) -> candidate answers
 *        -> evaluate -> feedback -> next question ... -> summary
 *
 * Speed decisions:
 *  - The whole session's questions are fetched once at the start, and their
 *    audio is prefetched in the background, so each question plays instantly.
 *  - Voice commands ("repeat", "hint", "skip", "I'm done") are recognised in
 *    the browser. No server round trip is needed to react to them.
 *  - Speech recognition stays on, so the candidate can talk over the
 *    interviewer (barge-in). An echo filter stops the interviewer's own
 *    voice, picked up by the mic, from interrupting itself.
 */

const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
const AUTOSUBMIT_MS = 4200;
const MIN_WORDS_FOR_AUTOSUBMIT = 12;

/* ------------------------------------------------------------------ voice commands */
// Commands are only recognised in short utterances, so an answer like
// "I would stop the service and wait for the queue to drain" is never
// mistaken for "stop".
const COMMANDS = [
  ["done", /\b(i'?m done|i am done|that'?s (it|all|my answer)|submit( my answer)?|i'?m finished|end of (my )?answer)\b/],
  ["repeat", /\b(repeat|say (that|it) again|come again|pardon|what was the question)\b/],
  ["simpler", /\b(simpler|simply|rephrase|plain english|easier|don'?t understand|what do you mean)\b/],
  ["hint", /\b(hint|clue|i'?m stuck|help me)\b/],
  ["slower", /\b(slow down|slower|too fast)\b/],
  ["skip", /\b(skip|next question|move on|pass on this)\b/],
  ["next", /^(next|continue|go on|ready|let'?s continue|okay next|ok next)$/],
  ["stop", /^(stop|wait|hold on|pause|quiet|one second)$/],
];
const DONE_SUFFIX = /\s*(and\s+)?(that'?s (it|all|my answer)|i'?m done|i am done|end of (my )?answer)\.?$/;

function detectCommand(text) {
  const t = text.toLowerCase().replace(/[.,!?]/g, "").trim();
  if (!t) return null;
  if (t.split(/\s+/).length > 7) return null;
  for (const [name, re] of COMMANDS) if (re.test(t)) return name;
  return null;
}

function wordsOf(text) {
  return (text.toLowerCase().match(/[a-z0-9']+/g) || []);
}

/* ------------------------------------------------------------------ speech output */
class Voice {
  constructor() {
    this.mode = "natural";          // natural | browser | off
    this.audio = new Audio();
    this.cache = new Map();         // text|speed -> Promise<objectURL|null>
    this.speakingText = "";
    this._resolve = null;
    this.onstart = () => {};
    this.onend = () => {};
  }

  get speaking() { return !!this.speakingText; }

  _key(text, speed) { return `${speed}|${text}`; }

  /** Fetch (or reuse) server audio for `text`. Resolves to an object URL, or null on failure. */
  prefetch(text, speed = 1) {
    if (this.mode !== "natural") return Promise.resolve(null);
    const key = this._key(text, speed);
    if (!this.cache.has(key)) {
      const p = fetch("/api/voice/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, speed }),
      })
        .then((r) => (r.ok ? r.blob() : null))
        .then((blob) => (blob && blob.size > 100 ? URL.createObjectURL(blob) : null))
        .catch(() => null);
      this.cache.set(key, p);
      p.then((url) => { if (!url) this.cache.delete(key); });
    }
    return this.cache.get(key);
  }

  /** Speak text. Resolves when finished or interrupted. */
  async say(text, speed = 1) {
    this.stop();
    if (this.mode === "off" || !text) return;
    this.speakingText = text;
    this.onstart();
    const done = new Promise((resolve) => { this._resolve = resolve; });

    let url = null;
    if (this.mode === "natural") url = await this.prefetch(text, speed);
    if (this.speakingText !== text) return; // interrupted while loading

    if (url) {
      this.audio.src = url;
      this.audio.onended = () => this._finish();
      this.audio.onerror = () => this._finish();
      this.audio.play().catch(() => this._browserSay(text, speed));
    } else {
      this._browserSay(text, speed);
    }
    return done;
  }

  _browserSay(text, speed) {
    if (!window.speechSynthesis) return this._finish();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = speed;
    u.lang = "en-US";
    u.onend = u.onerror = () => this._finish();
    window.speechSynthesis.speak(u);
  }

  _finish() {
    if (!this.speakingText) return;
    this.speakingText = "";
    const r = this._resolve;
    this._resolve = null;
    this.onend();
    if (r) r();
  }

  stop() {
    try { this.audio.pause(); } catch (_) {}
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    this._finish();
  }

  /** True if what the mic heard is probably the interviewer's own voice. */
  isEcho(heard) {
    if (!this.speakingText) return false;
    const spoken = new Set(wordsOf(this.speakingText));
    const w = wordsOf(heard);
    if (!w.length) return true;
    const overlap = w.filter((x) => spoken.has(x)).length / w.length;
    return w.length <= 3 ? overlap === 1 : overlap >= 0.6;
  }
}

/* ------------------------------------------------------------------ the interview */
class Interview {
  constructor() {
    this.voice = new Voice();
    this.voice.onstart = () => this.setVoiceState("speaking");
    this.voice.onend = () => this.setVoiceState(this.micOn && this.listeningPhase() ? "listening" : "idle");

    this.settings = store.get("mi.settings", { track: null, difficulty: "mixed", count: "5", voice: "natural", autosubmit: true });
    this.questions = [];
    this.results = [];
    this.index = 0;
    this.phase = "setup";        // setup | asking | answering | evaluating | feedback | summary
    this.micOn = false;
    this.typing = false;
    this.answerFinal = "";
    this.answerInterim = "";
    this.answerStart = null;
    this.autoTimer = null;
    this.speed = 1;

    this.initSetup();
    this.initSession();
    this.initRecognition();
    this.renderHistory();
    setInterval(() => this.tick(), 500);
  }

  /* ---------------------------------------------------------------- setup view */
  initSetup() {
    const s = this.settings;
    $$("#track-grid .choice").forEach((btn) => {
      if (s.track) btn.setAttribute("aria-pressed", String(btn.dataset.track === s.track));
      btn.addEventListener("click", () => {
        $$("#track-grid .choice").forEach((b) => b.setAttribute("aria-pressed", "false"));
        btn.setAttribute("aria-pressed", "true");
      });
    });
    const seg = (id, value) => {
      const buttons = $$(`#${id} button`);
      if (value) buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.value === String(value))));
      buttons.forEach((b) => b.addEventListener("click", () => {
        buttons.forEach((x) => x.setAttribute("aria-pressed", "false"));
        b.setAttribute("aria-pressed", "true");
      }));
    };
    seg("seg-difficulty", s.difficulty);
    seg("seg-count", s.count);
    seg("seg-voice", s.voice);
    $("#opt-autosubmit").checked = s.autosubmit !== false;

    if (!SpeechRec) {
      $("#setup-note").textContent = "Your browser doesn't support speech recognition, so you'll type answers. Chrome or Edge enable voice.";
    }
    $("#start-btn").addEventListener("click", () => this.start());
    $("#again-btn").addEventListener("click", () => this.start());
    $("#change-btn").addEventListener("click", () => this.show("setup"));
  }

  readSettings() {
    const pick = (id) => $(`#${id} button[aria-pressed="true"]`).dataset.value;
    this.settings = {
      track: $('#track-grid .choice[aria-pressed="true"]').dataset.track,
      difficulty: pick("seg-difficulty"),
      count: pick("seg-count"),
      voice: pick("seg-voice"),
      autosubmit: $("#opt-autosubmit").checked,
    };
    store.set("mi.settings", this.settings);
  }

  show(view) {
    ["setup", "session", "summary"].forEach((v) => { $(`#view-${v}`).hidden = v !== view; });
    $(`#view-${view}`).classList.add("fade-in");
    window.scrollTo({ top: 0 });
    if (view !== "session") {
      this.voice.stop();
      this.setMic(false);
      this.phase = view;
    }
  }

  async start() {
    this.readSettings();
    const btn = $("#start-btn");
    btn.disabled = true;
    try {
      const data = await api("/api/interview/session", {
        method: "POST",
        body: { track: this.settings.track, difficulty: this.settings.difficulty, count: Number(this.settings.count) },
      });
      this.trackName = data.track_name;
      this.aiFeedback = data.ai_feedback;
      this.questions = data.questions;
      this.results = new Array(this.questions.length).fill(null);
      this.index = 0;
      this.voice.mode = this.settings.voice;
      this.speed = 1;

      // Warm the audio cache: the first question immediately, the rest behind it.
      if (this.voice.mode === "natural") {
        this.questions.reduce((chain, q) => chain.then(() => this.voice.prefetch(q.question)), Promise.resolve());
      }

      $("#s-track").textContent = this.trackName;
      this.show("session");
      if (SpeechRec) this.setMic(true); else this.setTyping(true);
      this.askQuestion(0);
    } catch (e) {
      toast(e.message);
    } finally {
      btn.disabled = false;
    }
  }

  /* -------------------------------------------------------------- session view */
  initSession() {
    $$("[data-cmd]").forEach((b) => b.addEventListener("click", () => this.command(b.dataset.cmd)));
    $("#mic-btn").addEventListener("click", () => this.setMic(!this.micOn));
    $("#mode-btn").addEventListener("click", () => this.setTyping(!this.typing));
    $("#submit-btn").addEventListener("click", () => this.submit());
    $("#clear-btn").addEventListener("click", () => this.resetAnswer());
    $("#end-btn").addEventListener("click", () => this.finish());
    $("#answer-input").addEventListener("input", () => this.updateAnswerUI());

    document.addEventListener("keydown", (e) => {
      if (this.phase === "setup" || this.phase === "summary") return;
      const inField = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        if (this.phase === "feedback") this.next(); else this.submit();
      } else if (e.key === "Escape") {
        this.voice.stop();
      } else if (!inField && (e.key === "m" || e.key === "M")) {
        this.setMic(!this.micOn);
      }
    });
  }

  listeningPhase() { return this.phase === "asking" || this.phase === "answering" || this.phase === "feedback"; }

  setVoiceState(state) {
    const labels = {
      idle: this.micOn ? "Mic paused" : "Mic off",
      speaking: "Interviewer speaking. Talk to interrupt",
      listening: this.phase === "feedback" ? "Say \"next\" to continue" : "Listening",
      thinking: "Reviewing your answer",
    };
    const el = $("#voice-state");
    el.dataset.state = state;
    $("#voice-label").textContent = labels[state] || "";
  }

  askQuestion(i) {
    this.index = i;
    this.phase = "asking";
    const q = this.questions[i];
    this.resetAnswer();
    $("#feedback").innerHTML = "";
    $("#answer-card").hidden = false;
    $("#q-aside").innerHTML = "";
    $("#q-meta").innerHTML = `${difficultyPill(q.difficulty)}<span class="subtle">Question ${i + 1}</span>`;
    $("#q-text").textContent = q.question;
    $("#s-count").textContent = `Question ${i + 1} of ${this.questions.length}`;
    $("#s-progress").style.width = `${(i / this.questions.length) * 100}%`;
    $$("#q-card [data-cmd]").forEach((b) => (b.disabled = false));
    this.renderOutline();
    $("#q-card").classList.remove("fade-in"); void $("#q-card").offsetWidth; $("#q-card").classList.add("fade-in");

    if (this.voice.mode === "natural") this.voice.prefetch(q.simplified); // likely next request
    this.voice.say(q.question, this.speed).then(() => {
      if (this.phase === "asking") this.phase = "answering";
      if (this.typing) $("#answer-input").focus();
    });
    if (this.voice.mode === "off") this.phase = "answering";
  }

  showAside(kind, title, text) {
    const id = `aside-${kind}`;
    if (!$(`#${id}`)) {
      $("#q-aside").insertAdjacentHTML("beforeend",
        `<div class="callout ${kind === "hint" ? "callout-accent" : ""} fade-in" id="${id}"><strong>${escapeHtml(title)}</strong>${escapeHtml(text)}</div>`);
    }
  }

  command(cmd) {
    const q = this.questions[this.index];
    if (!q) return;
    switch (cmd) {
      case "repeat":
        this.voice.say(q.question, this.speed);
        break;
      case "simpler":
        this.showAside("simple", "In plain words", q.simplified);
        this.voice.say(q.simplified, this.speed);
        break;
      case "hint":
        this.showAside("hint", "Hint", q.hint);
        this.voice.say(q.hint, this.speed);
        break;
      case "slower":
        this.speed = 0.85;
        toast("Speaking more slowly");
        this.voice.say(q.question, this.speed);
        break;
      case "skip":
        this.results[this.index] = { skipped: true, question: q };
        this.next();
        break;
      case "done":
        this.submit();
        break;
      case "next":
        if (this.phase === "feedback") this.next();
        break;
      case "stop":
        this.voice.stop();
        break;
    }
  }

  /* --------------------------------------------------------- speech recognition */
  initRecognition() {
    if (!SpeechRec) {
      $("#mic-btn").disabled = true;
      $("#mic-btn").title = "Speech recognition needs Chrome or Edge";
      return;
    }
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-US";
    this.rec = rec;
    this.recRunning = false;

    rec.onstart = () => { this.recRunning = true; };
    rec.onend = () => {
      this.recRunning = false;
      // Chrome stops continuous recognition after a while; keep it alive.
      if (this.micOn) setTimeout(() => this.micOn && !this.recRunning && this.safeStart(), 150);
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        this.setMic(false);
        this.setTyping(true);
        toast("Microphone blocked. You can type your answers instead.", 4000);
      } else if (e.error === "network") {
        toast("Speech recognition lost its connection. Retrying...");
      }
    };
    rec.onresult = (e) => this.onSpeech(e);
  }

  safeStart() { try { this.rec.start(); } catch (_) { /* already running */ } }

  setMic(on) {
    if (on && !this.rec) return;
    this.micOn = on;
    $("#mic-btn").setAttribute("aria-pressed", String(on));
    $("#mic-btn").innerHTML = icon(on ? "mic" : "mic-off");
    if (on) this.safeStart(); else if (this.rec) { try { this.rec.stop(); } catch (_) {} }
    if (!this.voice.speaking) this.setVoiceState(on && this.listeningPhase() ? "listening" : "idle");
    this.updateAnswerUI();
  }

  onSpeech(event) {
    if (!this.micOn || this.typing) return;
    let interim = "";
    const finals = [];
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const t = event.results[i][0].transcript;
      if (event.results[i].isFinal) finals.push(t.trim()); else interim += t;
    }
    const heard = (finals.join(" ") + " " + interim).trim();

    // Barge-in: real speech while the interviewer talks stops the interviewer.
    if (this.voice.speaking) {
      if (this.voice.isEcho(heard)) return;
      if (wordsOf(heard).length >= 2 || finals.length) {
        this.voice.stop();
        if (this.phase === "asking") this.phase = "answering";
      } else {
        return;
      }
    }
    if (this.phase === "evaluating" || this.phase === "setup" || this.phase === "summary") return;

    for (const seg of finals) {
      if (!seg) continue;
      const cmd = detectCommand(seg);
      if (cmd && (this.phase !== "feedback" || ["next", "repeat", "stop"].includes(cmd))) {
        this.answerInterim = "";
        this.updateAnswerUI();
        if (this.phase === "feedback" && cmd === "repeat") { this.voice.say($("#fb-spoken")?.dataset.text || "", this.speed); continue; }
        this.command(cmd);
        continue;
      }
      if (this.phase === "feedback") continue;
      // "...and that's my answer" at the end of a longer sentence submits too.
      const endsDone = DONE_SUFFIX.test(seg.toLowerCase());
      this.appendAnswer(endsDone ? seg.replace(new RegExp(DONE_SUFFIX.source, "i"), "") : seg);
      if (endsDone) { this.submit(); return; }
    }

    if (this.phase === "answering" || this.phase === "asking") {
      this.answerInterim = interim.trim();
      if (this.answerInterim) this.cancelAutoSubmit();
      else if (finals.length) this.scheduleAutoSubmit();
      this.updateAnswerUI();
    }
  }

  /* ------------------------------------------------------------------- answer */
  appendAnswer(text) {
    if (!text.trim()) return;
    if (this.phase === "asking") this.phase = "answering";
    if (!this.answerStart) this.answerStart = Date.now();
    this.answerFinal = (this.answerFinal + " " + text.trim()).trim();
    this.answerInterim = "";
    this.updateAnswerUI();
  }

  currentAnswer() {
    return this.typing ? $("#answer-input").value.trim() : (this.answerFinal + " " + this.answerInterim).trim();
  }

  resetAnswer() {
    this.answerFinal = "";
    this.answerInterim = "";
    this.answerStart = null;
    $("#answer-input").value = "";
    this.cancelAutoSubmit();
    this.updateAnswerUI();
  }

  setTyping(on) {
    if (on && !this.typing) $("#answer-input").value = this.currentAnswer();
    if (!on && this.typing) { this.answerFinal = $("#answer-input").value.trim(); this.answerInterim = ""; }
    this.typing = on;
    $("#answer-input").hidden = !on;
    $("#transcript").hidden = on;
    $("#mode-btn span").textContent = on ? "Speak instead" : "Type instead";
    $("#mode-btn").hidden = on && !SpeechRec;
    if (on) { this.setMic(false); $("#answer-input").focus(); }
    else if (SpeechRec) this.setMic(true);
    this.cancelAutoSubmit();
    this.updateAnswerUI();
  }

  updateAnswerUI() {
    const text = this.currentAnswer();
    const n = wordsOf(text).length;
    $("#a-words").textContent = `${n} ${n === 1 ? "word" : "words"}`;
    $("#submit-btn").disabled = n < 1 || this.phase === "evaluating" || this.phase === "feedback";
    if (!this.typing) {
      const t = $("#transcript");
      if (!this.answerFinal && !this.answerInterim) {
        t.innerHTML = `<span class="placeholder">${this.micOn ? "Start speaking whenever you're ready..." : "Turn on the mic, or type your answer instead."}</span>`;
      } else {
        t.innerHTML = `<span class="final">${escapeHtml(this.answerFinal)}</span> <span class="interim">${escapeHtml(this.answerInterim)}</span>`;
        t.scrollTop = t.scrollHeight;
      }
    }
    let hint = "";
    if (this.autoTimer) hint = "Submitting when you pause. Keep talking to continue.";
    else if (this.phase === "answering" && n > 0 && n < 40) hint = "Aim for about a minute, with one concrete example.";
    $("#answer-hint").textContent = hint;
  }

  tick() {
    if (this.answerStart && (this.phase === "answering" || this.phase === "asking")) {
      $("#a-time").textContent = formatClock((Date.now() - this.answerStart) / 1000);
    }
  }

  scheduleAutoSubmit() {
    this.cancelAutoSubmit();
    if (!this.settings.autosubmit || this.typing || this.phase !== "answering") return;
    if (wordsOf(this.answerFinal).length < MIN_WORDS_FOR_AUTOSUBMIT) return;
    const bar = $("#autosubmit-bar");
    bar.style.transition = "none";
    bar.style.width = "0";
    void bar.offsetWidth;
    bar.style.transition = `width ${AUTOSUBMIT_MS}ms linear`;
    bar.style.width = "100%";
    this.autoTimer = setTimeout(() => this.submit(), AUTOSUBMIT_MS);
  }

  cancelAutoSubmit() {
    clearTimeout(this.autoTimer);
    this.autoTimer = null;
    const bar = $("#autosubmit-bar");
    bar.style.transition = "none";
    bar.style.width = "0";
  }

  /* --------------------------------------------------------------- evaluation */
  async submit() {
    if (this.phase === "evaluating" || this.phase === "feedback") return;
    const answer = this.currentAnswer();
    if (!wordsOf(answer).length) { toast("Say or type an answer first."); return; }
    this.cancelAutoSubmit();
    this.voice.stop();
    const q = this.questions[this.index];
    const duration = this.answerStart ? (Date.now() - this.answerStart) / 1000 : null;
    this.phase = "evaluating";
    this.setVoiceState("thinking");
    this.updateAnswerUI();
    $$("#q-card [data-cmd]").forEach((b) => (b.disabled = true));
    $("#feedback").innerHTML = `<div class="card card-pad feedback"><div class="row subtle"><span class="spinner"></span>Reviewing your answer${this.aiFeedback ? " with AI feedback" : ""}...</div></div>`;

    try {
      const ev = await api("/api/interview/evaluate", {
        method: "POST",
        body: { question_id: q.id, answer, duration_s: duration, track: this.settings.track },
      });
      this.results[this.index] = { question: q, answer, evaluation: ev, duration };
      this.phase = "feedback";
      this.renderFeedback(ev);
      this.renderOutline();
      this.setVoiceState(this.micOn ? "listening" : "idle");
      this.voice.say(ev.spoken_summary, this.speed);
    } catch (e) {
      this.phase = "answering";
      $("#feedback").innerHTML = "";
      $$("#q-card [data-cmd]").forEach((b) => (b.disabled = false));
      this.setVoiceState(this.micOn ? "listening" : "idle");
      this.updateAnswerUI();
      toast(e.message);
    }
  }

  renderFeedback(ev) {
    const last = this.index === this.questions.length - 1;
    const meters = [["Coverage", ev.breakdown.coverage], ["Structure", ev.breakdown.structure], ["Depth", ev.breakdown.depth], ["Delivery", ev.breakdown.delivery]]
      .map(([label, v]) => `<div class="meter"><span class="meter-label">${label}</span><div class="progress"><span style="width:${v}%"></span></div><span class="meter-val">${v}</span></div>`).join("");
    const list = (items, ic, cls) => items.map((t) => `<li>${icon(ic, "i-sm " + cls)}<span>${escapeHtml(t)}</span></li>`).join("");
    const rubric = ev.rubric.map((r) => `<li class="${r.covered ? "hit" : ""}">${icon(r.covered ? "check-circle" : "circle", "i-sm " + (r.covered ? "ok" : "miss"))}<span>${escapeHtml(r.label)}</span></li>`).join("");

    $("#feedback").innerHTML = `
      <div class="card feedback fade-in">
        <div class="card-body">
          <div class="feedback-top">
            <div class="score-big">${ev.score}<small>/100</small></div>
            <div class="grow">
              <div class="row" style="margin-bottom:12px"><h3>${escapeHtml(ev.verdict)}</h3>${ev.source === "ai" ? '<span class="pill pill-accent">AI feedback</span>' : ""}</div>
              ${meters}
            </div>
          </div>
          <div class="feedback-grid">
            <div>
              <div class="eyebrow">What a strong answer covers</div>
              <ul class="fb-list rubric">${rubric}</ul>
            </div>
            <div>
              ${ev.strengths.length ? `<div class="eyebrow">Worked well</div><ul class="fb-list">${list(ev.strengths, "check", "ok")}</ul>` : ""}
              ${ev.improvements.length ? `<div class="eyebrow" style="margin-top:16px">To improve</div><ul class="fb-list">${list(ev.improvements, "arrow-right", "miss")}</ul>` : ""}
            </div>
          </div>
          ${ev.followup ? `<div class="callout followup"><strong class="eyebrow" style="display:block;margin-bottom:4px">Likely follow-up</strong>${escapeHtml(ev.followup)}</div>` : ""}
          <span id="fb-spoken" data-text="${escapeHtml(ev.spoken_summary)}" hidden></span>
        </div>
        <div class="answer-foot">
          <span class="subtle grow">${ev.word_count} words${ev.duration_s ? " · " + formatClock(ev.duration_s) : ""}</span>
          <button class="btn btn-secondary btn-sm" id="retry-btn">${icon("refresh", "i-sm")}Try again</button>
          <button class="btn btn-primary" id="next-btn">${last ? "Finish interview" : "Next question"}${icon("arrow-right")}</button>
        </div>
      </div>`;
    $("#next-btn").addEventListener("click", () => this.next());
    $("#retry-btn").addEventListener("click", () => this.askQuestion(this.index));
    $("#next-btn").focus({ preventScroll: true });
    $("#feedback").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  next() {
    this.voice.stop();
    if (this.index + 1 >= this.questions.length) this.finish();
    else this.askQuestion(this.index + 1);
  }

  renderOutline() {
    $("#outline").innerHTML = this.questions.map((q, i) => {
      const r = this.results[i];
      const cls = i === this.index ? "current" : r && !r.skipped ? "done" : "";
      const badge = r && r.evaluation ? `<span class="score-chip ${scoreClass(r.evaluation.score)}">${r.evaluation.score}</span>`
        : r && r.skipped ? '<span class="subtle">skipped</span>' : "";
      return `<li class="${cls}"><span class="num">${r && !r.skipped ? icon("check", "i-sm") : i + 1}</span><span class="text">${escapeHtml(q.question)}</span>${badge}</li>`;
    }).join("");
    const scored = this.results.filter((r) => r && r.evaluation);
    $("#s-avg").textContent = scored.length ? `avg ${Math.round(scored.reduce((a, r) => a + r.evaluation.score, 0) / scored.length)}` : "";
  }

  /* ------------------------------------------------------------------ summary */
  finish() {
    const answered = this.results.filter((r) => r && r.evaluation);
    if (!answered.length) {
      this.show("setup");
      return;
    }
    const avg = Math.round(answered.reduce((a, r) => a + r.evaluation.score, 0) / answered.length);
    const secs = answered.reduce((a, r) => a + (r.duration || 0), 0);
    const words = Math.round(answered.reduce((a, r) => a + r.evaluation.word_count, 0) / answered.length);
    const best = answered.reduce((a, r) => (r.evaluation.score > a.evaluation.score ? r : a));

    $("#sum-eyebrow").textContent = `${this.trackName} · ${answered.length} of ${this.questions.length} answered`;
    $("#sum-title").textContent = avg >= 75 ? "You ate that" : avg >= 55 ? "Solid session. A few gaps to close" : "Useful practice. Keep locking in";
    $("#sum-stats").innerHTML = [
      [avg, "Average score"],
      [answered.length, "Questions answered"],
      [secs ? formatClock(secs) : "–", "Time speaking"],
      [words, "Average words per answer"],
    ].map(([v, l]) => `<div class="stat"><div class="stat-val">${v}</div><div class="stat-label">${l}</div></div>`).join("");

    $("#sum-list").innerHTML = this.questions.map((q, i) => {
      const r = this.results[i];
      if (!r) return `<div class="summary-q"><strong>${escapeHtml(q.question)}</strong><span class="subtle">not reached</span></div>`;
      if (r.skipped) return `<div class="summary-q"><strong>${escapeHtml(q.question)}</strong><span class="subtle">skipped</span></div>`;
      const ev = r.evaluation;
      const tip = ev.improvements[0] || ev.strengths[0] || "";
      return `<div class="summary-q"><strong>${escapeHtml(q.question)}</strong><span class="score-chip ${scoreClass(ev.score)}">${ev.score}</span>${tip ? `<p>${escapeHtml(tip)}</p>` : ""}</div>`;
    }).join("");

    const history = store.get("mi.history", []);
    history.unshift({ at: Date.now(), track: this.trackName, score: avg, answered: answered.length, best: best.question.question });
    store.set("mi.history", history.slice(0, 8));
    this.renderHistory();
    this.show("summary");
  }

  renderHistory() {
    const h = store.get("mi.history", []);
    if (!h.length) return;
    $("#history").innerHTML = h.slice(0, 5).map((s) => {
      const d = new Date(s.at).toLocaleDateString(undefined, { month: "short", day: "numeric" });
      return `<div class="history-item"><span>${escapeHtml(s.track)} <span class="subtle">· ${d} · ${s.answered} answered</span></span><span class="score-chip ${scoreClass(s.score)}">${s.score}</span></div>`;
    }).join("");
  }
}

document.addEventListener("DOMContentLoaded", () => { window.interview = new Interview(); });
