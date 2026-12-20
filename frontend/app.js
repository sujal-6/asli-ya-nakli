// Asli Ya Nakli: parent page. Plain ES modules, no build step.
// User-supplied text is only ever put on the page with textContent / text nodes, never innerHTML.
import { BASE } from "./api.js";
import { T, ICON, TAB_ICONS } from "./i18n.js";

const MODES = ["text", "shot", "voice", "fact", "ai"];
const REQUEST_TIMEOUT_MS = 70000; // a little above the Lambda timeout (60 s)
const $ = (id) => document.getElementById(id);

const state = {
  lang: "en", mode: "text", shot: null, recorder: null, audio: null,
  lastResult: null, lastText: "", noteTarget: null, retry: null, busy: false,
};

// ---------- small helpers ----------
function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
const tr = () => T[state.lang];
const familyCode = () => $("pair").value.trim();
const hasCode = () => /^\d{6}$/.test(familyCode());
const storage = {
  get: (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode: fine */ } },
};
const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

class ApiError extends Error {
  constructor(kind, status) { super(kind); this.kind = kind; this.status = status; }
}

async function post(path, body) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), REQUEST_TIMEOUT_MS);
  let res;
  try {
    res = await fetch(BASE + path, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: ctl.signal,
    });
  } catch {
    throw new ApiError(navigator.onLine === false ? "offline" : "network");
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) throw new ApiError(res.status >= 500 ? "server" : "bad", res.status);
  try { return await res.json(); } catch { throw new ApiError("server"); }
}

// ---------- status, errors, loading ----------
function clearOutput() {
  stopAudio();
  $("result").hidden = true;
  $("notes").hidden = true;
  $("loading").hidden = true;
  $("extra").replaceChildren();
  hideAlert();
  hideFormError();
}

function showFormError(msg, focusEl) {
  const e = $("formError");
  e.textContent = msg;
  e.hidden = false;
  if (focusEl) focusEl.focus();
}
function hideFormError() { $("formError").hidden = true; }

function showAlert(err, retry) {
  const t = tr();
  $("alertText").textContent = err && err.kind === "offline" ? t.errOffline : t.errServer;
  $("alertRetry").textContent = t.retry;
  $("alertRetry").hidden = !retry;
  state.retry = retry || null;
  $("alert").hidden = false;
}
function hideAlert() { $("alert").hidden = true; state.retry = null; }

function setBusy(on) {
  state.busy = on;
  const b = $("check");
  b.classList.toggle("is-busy", on);
  b.disabled = on;
  b.setAttribute("aria-busy", String(on));
  $("checkLabel").textContent = on ? tr().checking : tr().check;
  $("loading").hidden = !on;
}

// ---------- static text, tabs ----------
function renderTabs() {
  const tabs = $("tiles");
  tabs.replaceChildren();
  tr().tiles.forEach((name, i) => {
    const key = MODES[i];
    const b = el("button", null, "tab");
    b.type = "button";
    b.id = "tab-" + key;
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", String(key === state.mode));
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.innerHTML = TAB_ICONS[key]; // static constants from i18n.js, not user content
    b.append(svg, el("span", name));
    b.addEventListener("click", () => setMode(key));
    tabs.append(b);
  });
}

function renderStatic() {
  const t = tr();
  document.documentElement.lang = state.lang;
  $("title").textContent = t.title;
  document.title = t.title;
  $("sub").textContent = t.sub;
  $("lang").textContent = t.lang;
  $("msg").placeholder = t.placeholder;
  $("msglabel").textContent = t.placeholder;
  $("pasteBtn").textContent = t.paste;
  $("exLabel").textContent = t.examples + ":";
  $("exScam").textContent = t.exScam;
  $("exFamily").textContent = t.exFamily;
  $("shothint").textContent = t.shotHint;
  $("pick").textContent = t.pickShot;
  $("voicehint").textContent = t.voiceHint;
  $("rec").textContent = state.recorder ? "■ " + t.recStop : "● " + t.rec;
  $("voicepick").textContent = t.voiceFile;
  $("pairlabel").textContent = t.family + " · " + t.familyHint;
  $("familylink").textContent = t.familyLink;
  $("checkLabel").textContent = state.busy ? t.checking : t.check;
  $("clear").textContent = t.clear;
  $("todoLabel").textContent = t.todo;
  $("howsum").textContent = t.moreInfo;
  $("complaint").textContent = t.complaint;
  $("copy").textContent = t.copy;
  $("foot").textContent = t.foot;
  $("privacy").textContent = t.privacy;
  $("notesTitle").textContent = t.notesTitle;
  $("noteAddSum").textContent = t.noteAdd;
  $("noteText").placeholder = t.noteText;
  $("noteSource").placeholder = t.noteSource;
  $("noteSave").textContent = t.noteSave;
  renderTabs();
  updateModeUI();
  updateCount();
}

function updateModeUI() {
  const m = state.mode;
  $("textbox").hidden = !(m === "text" || m === "fact");
  $("examples").hidden = m !== "text";
  $("shotbox").hidden = !(m === "shot" || m === "ai");
  $("voicebox").hidden = m !== "voice";
  $("familybox").hidden = m === "fact" || m === "ai";
  $("check").hidden = m === "voice";
  $("pasteBtn").hidden = !(navigator.clipboard && navigator.clipboard.readText);
}

function setMode(mode) {
  if (mode === state.mode) return;
  if (state.recorder) state.recorder.stop();
  state.mode = mode;
  clearOutput();
  renderStatic();
  (mode === "text" || mode === "fact" ? $("msg") : $("pick")).focus({ preventScroll: true });
}

function updateCount() { $("count").textContent = `${$("msg").value.length} / ${$("msg").maxLength}`; }

// ---------- audio playback of the verdict ----------
function stopAudio() {
  if (state.audio) { state.audio.pause(); state.audio = null; }
}

function setupPlayback(b64) {
  const play = $("play");
  stopAudio();
  play.hidden = !b64;
  if (!b64) return;
  const t = tr();
  play.textContent = "▶ " + t.play;
  state.audio = new Audio("data:audio/mpeg;base64," + b64);
  state.audio.onended = () => { play.textContent = "▶ " + t.play; };
}

// ---------- result rendering ----------
function highlighted(text, quotes) {
  const frag = document.createDocumentFragment();
  const lower = text.toLowerCase();
  const spans = [];
  for (const q of quotes) {
    const i = lower.indexOf(String(q).toLowerCase());
    if (i >= 0) spans.push([i, i + q.length]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  let pos = 0;
  for (const [s, e] of spans) {
    if (s < pos) continue;
    frag.append(document.createTextNode(text.slice(pos, s)), el("mark", text.slice(s, e)));
    pos = e;
  }
  frag.append(document.createTextNode(text.slice(pos)));
  return frag;
}

function renderDetail(r, text) {
  const t = tr();
  const d = $("detail");
  d.replaceChildren();
  if (r.signals.length) {
    d.append(el("p", t.quoted));
    const ul = el("ul");
    for (const s of r.signals) ul.append(el("li", s.type.replaceAll("_", " ") + ": " + s.quote));
    d.append(ul);
    if (text) { const p = el("p"); p.append(highlighted(text, r.signals.map((s) => s.quote))); d.append(p); }
  } else {
    d.append(el("p", t.none));
  }
  if (r.links.length) {
    d.append(el("p", t.links));
    const ul = el("ul");
    for (const l of r.links) ul.append(el("li", l.url + " — " + l.status));
    d.append(ul);
  }
  if (r.source === "screenshot") d.append(el("p", t.shotRead, "muted"));
}

function show(r, text, opts = {}) {
  const t = tr();
  state.lastResult = r;
  state.lastText = text;
  $("loading").hidden = true;
  $("result").hidden = false;
  $("draftbox").hidden = true;
  $("band").className = "band " + r.tier;
  $("icon").textContent = ICON[r.tier];
  $("label").textContent = r.label;
  $("reason").textContent = r.reason;
  $("action").textContent = r.action;
  $("complaint").hidden = !(r.tier === "red" || r.tier === "amber");
  $("famsent").hidden = !r.family_alerted;
  $("famsent").textContent = t.familySent;
  setupPlayback(r.audio_b64);
  renderDetail(r, text);
  if (opts.heard) {
    $("detail").prepend(el("p", t.heard), el("p", opts.heard));
    $("how").open = true;
  } else {
    $("how").open = false;
  }
  $("label").focus({ preventScroll: true });
  $("result").scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" });
}

// ---------- check: text and screenshot ----------
function dhash(img) {
  // 64-bit difference hash: shrink to 9x8 grey, compare neighbours. Re-sized or re-compressed copies stay close.
  const c = document.createElement("canvas");
  c.width = 9; c.height = 8;
  const g = c.getContext("2d");
  g.drawImage(img, 0, 0, 9, 8);
  const d = g.getImageData(0, 0, 9, 8).data;
  const grey = (x, y) => { const k = (y * 9 + x) * 4; return 0.299 * d[k] + 0.587 * d[k + 1] + 0.114 * d[k + 2]; };
  let bits = "";
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) bits += grey(x, y) > grey(x + 1, y) ? "1" : "0";
  let hex = "";
  for (let i = 0; i < 64; i += 4) hex += parseInt(bits.slice(i, i + 4), 2).toString(16);
  return hex;
}

function loadShot(file) {
  // Shrink in the browser so the upload stays small (the server accepts a few MB).
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1600 / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.max(1, Math.round(img.width * k));
      c.height = Math.max(1, Math.round(img.height * k));
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      const hash = dhash(img);
      resolve({ b64: c.toDataURL("image/jpeg", 0.85).split(",")[1], type: "image/jpeg", name: file.name, hash, previewUrl: url });
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("image")); };
    img.src = url;
  });
}

async function onShotChosen() {
  const f = $("file").files[0];
  if (!f) return;
  hideFormError();
  if (state.shot) URL.revokeObjectURL(state.shot.previewUrl);
  try {
    state.shot = await loadShot(f);
    $("previewImg").src = state.shot.previewUrl;
    $("previewImg").alt = tr().shotPreview;
    $("shotname").textContent = state.shot.name;
    $("preview").hidden = false;
  } catch {
    state.shot = null;
    $("preview").hidden = true;
    showFormError(tr().errFile);
  }
}

async function runCheck() {
  const payload = { language: state.lang, pair_code: familyCode() };
  let text = "";
  if (state.mode === "text") {
    text = $("msg").value;
    if (!text.trim()) return showFormError(tr().emptyText, $("msg"));
    payload.text = text;
  } else {
    if (!state.shot) return showFormError(tr().emptyShot, $("pick"));
    payload.image_b64 = state.shot.b64;
    payload.media_type = state.shot.type;
  }
  const r = await post("/check", payload);
  show(r, text);
  if (state.mode === "text") loadNotes({ text });
  else if (state.shot && state.shot.hash) loadNotes({ image_hash: state.shot.hash });
}

// ---------- check: fact-check lookup and AI picture ----------
function extraCard() {
  const c = el("section", null, "extra-card");
  $("extra").replaceChildren(c);
  return c;
}

async function runFact() {
  const t = tr();
  const text = $("msg").value;
  if (text.trim().length < 3) return showFormError(t.emptyText, $("msg"));
  const r = await post("/factcheck", { text, language: state.lang });
  const card = extraCard();
  card.append(el("p", r.note, r.status === "found" ? "reason" : "empty"));
  if (r.status === "found") {
    card.append(el("p", t.sameClaim, "action"));
    const list = el("div", null, "reviews");
    for (const rv of r.reviews) {
      const item = el("div", null, "review");
      item.append(el("p", rv.publisher + (rv.title ? " — " + rv.title : "")), el("p", t.rating + ": " + rv.rating));
      const a = el("a", t.read);
      a.href = rv.url; a.target = "_blank"; a.rel = "noopener noreferrer";
      item.append(a);
      list.append(item);
    }
    const no = el("button", t.no, "btn secondary");
    no.type = "button";
    no.addEventListener("click", () => { list.hidden = true; no.hidden = true; card.append(el("p", t.noSame, "empty")); });
    card.append(list, no);
  }
  if (text.trim().length >= 8) loadNotes({ text });
}

async function runAI() {
  const t = tr();
  if (!state.shot) return showFormError(t.emptyShot, $("pick"));
  const r = await post("/imagecheck", { image_b64: state.shot.b64, media_type: state.shot.type, language: state.lang });
  const card = extraCard();
  const band = el("div", null, "band " + r.tier);
  band.append(el("span", ICON[r.tier], "icon"), el("h2", r.label));
  card.append(band, el("p", r.reason, "reason"));
  if (r.signs.length) {
    card.append(el("p", t.signsTitle, "todo-label"));
    const ul = el("ul");
    for (const s of r.signs) ul.append(el("li", s.note));
    card.append(ul);
  }
  const todo = el("div", null, "todo");
  todo.append(el("p", t.handoffTitle, "todo-label"), el("p", r.handoff, "action"));
  card.append(todo);
  if (state.shot.hash) loadNotes({ image_hash: state.shot.hash });
}

// One entry point for every check: validation, loading state, and consistent error handling.
async function check() {
  if (state.busy) return;
  hideFormError();
  hideAlert();
  const job = state.mode === "fact" ? runFact : state.mode === "ai" ? runAI : runCheck;
  const runIt = async () => {
    hideAlert();
    $("result").hidden = true;
    $("notes").hidden = true;
    $("extra").replaceChildren();
    setBusy(true);
    try { await job(); }
    catch (err) { showAlert(err, runIt); }
    finally { setBusy(false); }
  };
  await runIt();
}

// ---------- voice notes ----------
async function sendVoice(blob, type) {
  const t = tr();
  const status = $("voicestatus");
  clearOutput();
  status.textContent = t.voiceWait;
  $("loading").hidden = false;
  try {
    const buf = new Uint8Array(await blob.arrayBuffer());
    let bin = "";
    for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000));
    const { job } = await post("/voice/start", { audio_b64: btoa(bin), media_type: type });
    for (let n = 0; n < 40; n++) { // up to about 80 seconds
      await new Promise((r) => setTimeout(r, 2000));
      const r = await post("/voice/result", { job, language: state.lang, pair_code: familyCode() });
      if (r.status === "processing") continue;
      if (r.status === "done") {
        status.textContent = "";
        show(r.result, r.result.transcript || "", { heard: r.result.transcript || "" });
        return;
      }
      break;
    }
    status.textContent = "";
    $("loading").hidden = true;
    $("alertText").textContent = t.voiceFail;
    $("alertRetry").hidden = true;
    $("alert").hidden = false;
  } catch (err) {
    status.textContent = "";
    $("loading").hidden = true;
    showAlert(err, null);
  }
}

async function toggleRecording() {
  const t = tr();
  if (state.recorder) { state.recorder.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const chunks = [];
    const rec = new MediaRecorder(stream);
    state.recorder = rec;
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((x) => x.stop());
      const type = (rec.mimeType || "audio/webm").split(";")[0];
      state.recorder = null;
      $("rec").textContent = "● " + tr().rec;
      $("rec").classList.remove("recording");
      if (chunks.length) sendVoice(new Blob(chunks, { type }), type);
    };
    rec.start();
    $("rec").textContent = "■ " + t.recStop;
    $("voicestatus").textContent = t.recing;
  } catch {
    state.recorder = null;
    $("voicestatus").textContent = t.micDenied;
  }
}

// ---------- family notes ----------
async function loadNotes(target) {
  state.noteTarget = target;
  const t = tr();
  $("notes").hidden = false;
  $("noteMsg").textContent = "";
  const sel = $("noteLabel");
  sel.replaceChildren();
  for (const [k, v] of Object.entries(t.labels)) { const o = el("option", v); o.value = k; sel.append(o); }
  sel.value = "context";
  $("needCode").hidden = hasCode();
  $("needCode").textContent = t.needCode;
  const list = $("noteList");
  list.replaceChildren();
  try {
    const r = await post("/notes/lookup", { ...target, family_code: familyCode() });
    if (!r.notes.length) list.append(el("p", t.noNotes, "empty"));
    for (const n of r.notes) list.append(noteCard(n));
  } catch {
    list.append(el("p", t.noNotes, "empty")); // notes are optional; a failure should not look like an error
  }
}

function noteCard(n) {
  const t = tr();
  const box = el("div", null, "note");
  const head = el("p");
  head.append(el("span", t.labels[n.label] || n.label, "badge"));
  if (n.kind === "seed") head.append(el("span", t.noteDemo, "badge demo"));
  box.append(head, el("p", n.note));
  const src = el("a", t.sourceWord);
  src.href = n.source_url; src.target = "_blank"; src.rel = "noopener noreferrer";
  box.append(src);
  if (n.pending) box.append(el("p", t.notePending, "small muted"));
  if (n.kind !== "seed" && !n.mine && hasCode()) {
    const row = el("div", null, "row tight");
    for (const [val, label] of [[true, t.noteHelpful], [false, t.noteNot]]) {
      const b = el("button", label, "btn secondary");
      b.type = "button";
      b.setAttribute("aria-pressed", String(n.my_rating === val));
      b.addEventListener("click", async () => {
        try { await post("/notes/rate", { fp: n.fp, id: n.id, helpful: val, family_code: familyCode() }); loadNotes(state.noteTarget); }
        catch { $("noteMsg").textContent = t.noteFail; }
      });
      row.append(b);
    }
    box.append(row);
  }
  return box;
}

async function saveNote() {
  const t = tr();
  const btn = $("noteSave");
  btn.disabled = true;
  try {
    await post("/notes/add", { ...state.noteTarget, family_code: familyCode(), label: $("noteLabel").value, note: $("noteText").value, source_url: $("noteSource").value.trim() });
    $("noteText").value = ""; $("noteSource").value = "";
    await loadNotes(state.noteTarget);
    $("noteMsg").textContent = t.noteSaved;
  } catch {
    $("noteMsg").textContent = t.noteFail;
  } finally {
    btn.disabled = false;
  }
}

// ---------- complaint draft ----------
async function makeComplaint() {
  try {
    const j = await post("/complaint", { result: state.lastResult, language: state.lang });
    $("draft").textContent = j.draft || "";
    $("draftbox").hidden = false;
    $("draftbox").scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "nearest" });
  } catch (err) {
    showAlert(err, makeComplaint);
  }
}

// ---------- wiring ----------
$("check").addEventListener("click", check);
$("clear").addEventListener("click", () => {
  $("msg").value = ""; updateCount();
  if (state.shot) { URL.revokeObjectURL(state.shot.previewUrl); state.shot = null; }
  $("preview").hidden = true; $("file").value = "";
  clearOutput();
  $("voicestatus").textContent = "";
});
$("lang").addEventListener("click", () => { state.lang = state.lang === "en" ? "hi" : "en"; clearOutput(); renderStatic(); });
$("msg").addEventListener("input", () => { updateCount(); hideFormError(); });
$("msg").addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") check(); });
$("pasteBtn").addEventListener("click", async () => {
  try { $("msg").value = (await navigator.clipboard.readText()).slice(0, $("msg").maxLength); updateCount(); $("msg").focus(); } catch { $("msg").focus(); }
});
$("exScam").addEventListener("click", () => { $("msg").value = tr().exScamText; updateCount(); hideFormError(); $("msg").focus(); });
$("exFamily").addEventListener("click", () => { $("msg").value = tr().exFamilyText; updateCount(); hideFormError(); $("msg").focus(); });
$("pick").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", onShotChosen);
$("pair").value = storage.get("pair");
$("pair").addEventListener("input", () => { $("pair").value = $("pair").value.replace(/\D/g, ""); storage.set("pair", $("pair").value); });
$("alertRetry").addEventListener("click", () => { if (state.retry) state.retry(); });
$("play").addEventListener("click", () => {
  if (!state.audio) return;
  const t = tr();
  if (state.audio.paused) { state.audio.play(); $("play").textContent = "■ " + t.stop; }
  else { state.audio.pause(); state.audio.currentTime = 0; $("play").textContent = "▶ " + t.play; }
});
$("complaint").addEventListener("click", makeComplaint);
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("draft").textContent); $("copy").textContent = tr().copied; setTimeout(() => { $("copy").textContent = tr().copy; }, 1800); } catch { /* clipboard blocked */ }
});
$("rec").addEventListener("click", toggleRecording);
$("voicepick").addEventListener("click", () => $("voicefile").click());
$("voicefile").addEventListener("change", () => {
  const f = $("voicefile").files[0];
  if (f) sendVoice(f, f.type || "audio/mpeg");
});
$("noteSave").addEventListener("click", saveNote);
renderStatic();
