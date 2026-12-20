import { API_URL } from "./config.js";
import { T, ICON } from "./i18n.js";

const $ = (id) => document.getElementById(id);
let lang = "en";
let audio = null;
let mode = "text";
let shot = null; // { b64, type, name }
let lastResult = null;
let lastText = "";
let recorder = null;
const store = { get: (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function renderStatic() {
  const t = T[lang];
  if ($("extra")) $("extra").replaceChildren();
  $("notes").hidden = true;
  $("result").hidden = true;
  document.documentElement.lang = lang;
  $("title").textContent = t.title;
  $("sub").textContent = t.sub;
  $("msg").placeholder = t.placeholder;
  $("check").textContent = t.check;
  $("clear").textContent = t.clear;
  $("lang").textContent = t.lang;
  $("howsum").textContent = t.why;
  $("foot").textContent = t.foot;
  $("msg").hidden = !(mode === "text" || mode === "fact");
  $("shotbox").hidden = !(mode === "shot" || mode === "ai");
  $("voicebox").hidden = mode !== "voice";
  $("voicehint").textContent = t.voiceHint;
  $("rec").textContent = recorder ? t.recStop : "● " + t.rec;
  $("voicepick").textContent = t.voiceFile;
  $("check").hidden = mode === "voice";
  $("pair").hidden = $("pairlabel").hidden = $("familylink").hidden = mode === "fact" || mode === "ai";
  $("shothint").textContent = t.shotHint;
  $("pick").textContent = t.pickShot;
  $("pairlabel").textContent = t.family + " — " + t.familyHint;
  $("familylink").textContent = t.familyLink;
  $("complaint").textContent = t.complaint;
  $("copy").textContent = t.copy;
  const tiles = $("tiles");
  tiles.replaceChildren();
  t.tiles.forEach((name, i) => {
    const b = el("button", name, "tile");
    b.type = "button";
    b.setAttribute("role", "tab");
    const key = ["text", "shot", "voice", "fact", "ai"][i];
    b.setAttribute("aria-selected", key === mode ? "true" : "false");
    if (!key) { b.disabled = true; b.append(el("small", t.soon)); }
    else b.addEventListener("click", () => { mode = key; renderStatic(); });
    tiles.append(b);
  });
}

// Show the message with quoted words highlighted, using text nodes only (no innerHTML).
function highlighted(text, quotes) {
  const frag = document.createDocumentFragment();
  const lower = text.toLowerCase();
  const spans = [];
  for (const q of quotes) {
    const i = lower.indexOf(q.toLowerCase());
    if (i >= 0) spans.push([i, i + q.length]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  let pos = 0;
  for (const [s, e] of spans) {
    if (s < pos) continue;
    frag.append(document.createTextNode(text.slice(pos, s)));
    frag.append(el("mark", text.slice(s, e)));
    pos = e;
  }
  frag.append(document.createTextNode(text.slice(pos)));
  return frag;
}

function show(r, text) {
  const t = T[lang];
  lastResult = r; lastText = text;
  $("draftbox").hidden = true;
  $("complaint").hidden = !(r.tier === "red" || r.tier === "amber");
  $("famsent").hidden = !r.family_alerted;
  $("famsent").textContent = t.familySent;
  $("result").hidden = false;
  $("band").className = "band " + r.tier;
  $("icon").textContent = ICON[r.tier];
  $("label").textContent = r.label;
  $("reason").textContent = r.reason;
  $("action").textContent = r.action;
  const play = $("play");
  if (audio) { audio.pause(); audio = null; }
  play.hidden = !r.audio_b64;
  play.textContent = "▶ " + t.play;
  if (r.audio_b64) {
    audio = new Audio("data:audio/mpeg;base64," + r.audio_b64);
    audio.onended = () => (play.textContent = "▶ " + t.play);
  }
  const d = $("detail");
  d.replaceChildren();
  if (r.signals.length) {
    d.append(el("p", t.quoted));
    const ul = el("ul");
    for (const s of r.signals) ul.append(el("li", s.type.replaceAll("_", " ") + ": " + s.quote));
    d.append(ul);
    const p = el("p");
    p.append(highlighted(text, r.signals.map((s) => s.quote)));
    d.append(p);
  } else {
    d.append(el("p", t.none));
  }
  if (r.source === "screenshot") d.append(el("p", t.shotRead));
  if (r.links.length) {
    d.append(el("p", t.links));
    const ul = el("ul");
    for (const l of r.links) ul.append(el("li", l.url + " — " + l.status));
    d.append(ul);
  }
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
  if (mode === "text" && text.trim().length >= 8) loadNotes({ text });
  else if (mode === "shot" && shot && shot.hash) loadNotes({ image_hash: shot.hash });
}

// 64-bit difference hash: shrink to 9x8 grey, compare neighbours. Same picture re-sized or re-compressed gives a near hash.
function dhash(img) {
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
  // Shrink in the browser so the upload stays small (the server limit is a few MB).
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1600 / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      const hash = dhash(img);
      URL.revokeObjectURL(url);
      resolve({ b64: c.toDataURL("image/jpeg", 0.85).split(",")[1], type: "image/jpeg", name: file.name, hash });
    };
    img.onerror = () => reject(new Error("image"));
    img.src = url;
  });
}

function extraBox() {
  let b = $("extra");
  if (!b) { b = el("section"); b.id = "extra"; b.setAttribute("aria-live", "polite"); $("result").before(b); }
  b.replaceChildren();
  return b;
}

async function post(path, body) {
  const res = await fetch(API_URL + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

async function runFact() {
  const t = T[lang], box = extraBox();
  $("result").hidden = true;
  const r = await post("/factcheck", { text: $("msg").value, language: lang });
  if ($("msg").value.trim().length >= 8) loadNotes({ text: $("msg").value });
  box.append(el("p", r.note, "reason"));
  if (r.status !== "found") return;
  box.append(el("p", t.sameClaim, "action"));
  const list = el("div");
  for (const rv of r.reviews) {
    const card = el("div", null, "action");
    card.append(el("p", rv.publisher + " — " + rv.title));
    card.append(el("p", t.rating + ": " + rv.rating));
    const a = el("a", t.read); a.href = rv.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    card.append(a);
    list.append(card);
  }
  box.append(list);
  const no = el("button", t.no, "ghost");
  no.type = "button";
  no.addEventListener("click", () => { list.hidden = true; box.append(el("p", t.noSame)); no.hidden = true; });
  box.append(no);
}

async function runAI() {
  const t = T[lang], box = extraBox();
  $("result").hidden = true;
  if (!shot) { $("pick").focus(); return; }
  const r = await post("/imagecheck", { image_b64: shot.b64, media_type: shot.type, language: lang });
  if (shot.hash) loadNotes({ image_hash: shot.hash });
  const band = el("div", null, "band " + r.tier);
  band.append(el("span", ICON[r.tier], "icon"), el("span", r.label));
  box.append(band, el("p", r.reason, "reason"));
  if (r.signs.length) { box.append(el("p", t.signsTitle)); const ul = el("ul"); for (const s of r.signs) ul.append(el("li", s.note)); box.append(ul); }
  box.append(el("p", t.handoffTitle), el("div", r.handoff, "action"));
}

async function check() {
  if (mode === "fact" || mode === "ai") {
    const btn = $("check");
    btn.disabled = true; btn.textContent = T[lang].checking;
    try { await (mode === "fact" ? runFact() : runAI()); }
    catch { extraBox().append(el("p", T[lang].error, "reason")); }
    finally { btn.disabled = false; btn.textContent = T[lang].check; }
    return;
  }
  const text = mode === "text" ? $("msg").value : "";
  const payload = { text, language: lang, pair_code: $("pair").value.trim() };
  if (mode === "shot") {
    if (!shot) { $("pick").focus(); return; }
    payload.image_b64 = shot.b64; payload.media_type = shot.type;
  }
  const btn = $("check");
  btn.disabled = true;
  btn.textContent = T[lang].checking;
  try {
    const res = await fetch(API_URL + "/check", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(String(res.status));
    show(await res.json(), text);
  } catch (e) {
    show({ tier: "grey", label: "?", reason: T[lang].error, action: "", signals: [], links: [], audio_b64: null }, text);
  } finally {
    btn.disabled = false;
    btn.textContent = T[lang].check;
  }
}

$("check").addEventListener("click", check);
$("clear").addEventListener("click", () => { $("msg").value = ""; $("result").hidden = true; extraBox(); });
$("lang").addEventListener("click", () => { lang = lang === "en" ? "hi" : "en"; renderStatic(); $("result").hidden = true; });
$("play").addEventListener("click", () => {
  if (!audio) return;
  if (audio.paused) { audio.play(); $("play").textContent = "■ " + T[lang].stop; }
  else { audio.pause(); audio.currentTime = 0; $("play").textContent = "▶ " + T[lang].play; }
});
renderStatic();

$("pair").value = store.get("pair");
$("pair").addEventListener("input", () => store.set("pair", $("pair").value.trim()));
$("pick").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", async () => {
  const f = $("file").files[0];
  if (!f) return;
  try { shot = await loadShot(f); $("shotname").textContent = shot.name; } catch { shot = null; $("shotname").textContent = "?"; }
});
$("complaint").addEventListener("click", async () => {
  try {
    const res = await fetch(API_URL + "/complaint", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ result: lastResult, language: lang }) });
    const j = await res.json();
    $("draft").textContent = j.draft || "";
    $("draftbox").hidden = false;
  } catch {}
});
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("draft").textContent); $("copy").textContent = T[lang].copied; } catch {}
});

// ---- Notes ----
let noteTarget = null; // { text } or { image_hash }

function code() { return $("pair").value.trim(); }

async function loadNotes(target) {
  noteTarget = target;
  const t = T[lang];
  $("notes").hidden = false;
  $("notesTitle").textContent = t.notesTitle;
  $("noteAddSum").textContent = t.noteAdd;
  $("noteText").placeholder = t.noteText;
  $("noteSource").placeholder = t.noteSource;
  $("noteSave").textContent = t.noteSave;
  $("noteMsg").textContent = "";
  const sel = $("noteLabel");
  sel.replaceChildren();
  for (const [k, v] of Object.entries(t.labels)) { const o = el("option", v); o.value = k; sel.append(o); }
  sel.value = "context";
  $("needCode").hidden = /^\d{6}$/.test(code());
  $("needCode").textContent = t.needCode;
  const list = $("noteList");
  list.replaceChildren();
  try {
    const r = await post("/notes/lookup", { ...target, family_code: code() });
    if (!r.notes.length) list.append(el("p", t.noNotes, "small"));
    for (const n of r.notes) list.append(noteCard(n));
  } catch { list.append(el("p", t.noNotes, "small")); }
}

function noteCard(n) {
  const t = T[lang];
  const box = el("div", null, "note");
  const head = el("p");
  head.append(el("span", t.labels[n.label] || n.label, "badge"));
  if (n.kind === "seed") head.append(el("span", t.noteDemo, "badge demo"));
  box.append(head, el("p", n.note));
  const src = el("a", t.sourceWord); src.href = n.source_url; src.target = "_blank"; src.rel = "noopener noreferrer";
  box.append(src);
  if (n.pending) box.append(el("p", t.notePending, "small"));
  if (n.kind !== "seed" && !n.mine && /^\d{6}$/.test(code())) {
    const row = el("div", null, "row tight");
    for (const [val, label] of [[true, t.noteHelpful], [false, t.noteNot]]) {
      const b = el("button", label, "ghost"); b.type = "button";
      b.setAttribute("aria-pressed", String(n.my_rating === val));
      b.addEventListener("click", async () => {
        try { await post("/notes/rate", { fp: n.fp, id: n.id, helpful: val, family_code: code() }); loadNotes(noteTarget); } catch {}
      });
      row.append(b);
    }
    box.append(row);
  }
  return box;
}

$("noteSave").addEventListener("click", async () => {
  const t = T[lang];
  try {
    await post("/notes/add", { ...noteTarget, family_code: code(), label: $("noteLabel").value, note: $("noteText").value, source_url: $("noteSource").value.trim() });
    $("noteText").value = ""; $("noteSource").value = "";
    await loadNotes(noteTarget);
    $("noteMsg").textContent = t.noteSaved;
  } catch { $("noteMsg").textContent = t.noteFail; }
});

// ---- Voice notes ----
async function sendVoice(blob, type) {
  const t = T[lang], status = $("voicestatus");
  status.textContent = t.voiceWait;
  try {
    const buf = new Uint8Array(await blob.arrayBuffer());
    let bin = ""; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000));
    const { job } = await post("/voice/start", { audio_b64: btoa(bin), media_type: type });
    for (let n = 0; n < 40; n++) {
      await new Promise((r) => setTimeout(r, 2000));
      const r = await post("/voice/result", { job, language: lang, pair_code: code() });
      if (r.status === "processing") continue;
      if (r.status === "done") {
        status.textContent = "";
        mode = "voice-result";
        show(r.result, r.result.transcript || "");
        mode = "voice";
        const d = $("detail");
        d.prepend(el("p", t.heard), el("p", r.result.transcript || ""));
        $("how").open = true;
        return;
      }
      break;
    }
    status.textContent = t.voiceFail;
  } catch { status.textContent = t.voiceFail; }
}

$("rec").addEventListener("click", async () => {
  const t = T[lang];
  if (recorder) { recorder.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = () => {
      stream.getTracks().forEach((x) => x.stop());
      const type = (recorder.mimeType || "audio/webm").split(";")[0];
      recorder = null;
      $("rec").textContent = "● " + T[lang].rec;
      sendVoice(new Blob(chunks, { type }), type);
    };
    recorder.start();
    $("rec").textContent = t.recStop;
    $("voicestatus").textContent = t.recing;
  } catch { $("voicestatus").textContent = t.micDenied; }
});
$("voicepick").addEventListener("click", () => $("voicefile").click());
$("voicefile").addEventListener("change", () => {
  const f = $("voicefile").files[0];
  if (f) sendVoice(f, f.type || "audio/mpeg");
});
