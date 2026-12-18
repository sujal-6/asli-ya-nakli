import { API_URL } from "./config.js";
import { T, ICON } from "./i18n.js";

const $ = (id) => document.getElementById(id);
let lang = "en";
let audio = null;

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function renderStatic() {
  const t = T[lang];
  document.documentElement.lang = lang;
  $("title").textContent = t.title;
  $("sub").textContent = t.sub;
  $("msg").placeholder = t.placeholder;
  $("check").textContent = t.check;
  $("clear").textContent = t.clear;
  $("lang").textContent = t.lang;
  $("howsum").textContent = t.why;
  $("foot").textContent = t.foot;
  const tiles = $("tiles");
  tiles.replaceChildren();
  t.tiles.forEach((name, i) => {
    const b = el("button", name, "tile");
    b.type = "button";
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", i === 0 ? "true" : "false");
    if (i > 0) { b.disabled = true; b.append(el("small", t.soon)); }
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
  if (r.links.length) {
    d.append(el("p", t.links));
    const ul = el("ul");
    for (const l of r.links) ul.append(el("li", l.url + " — " + l.status));
    d.append(ul);
  }
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function check() {
  const text = $("msg").value;
  const btn = $("check");
  btn.disabled = true;
  btn.textContent = T[lang].checking;
  try {
    const res = await fetch(API_URL + "/check", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language: lang }),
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
$("clear").addEventListener("click", () => { $("msg").value = ""; $("result").hidden = true; });
$("lang").addEventListener("click", () => { lang = lang === "en" ? "hi" : "en"; renderStatic(); $("result").hidden = true; });
$("play").addEventListener("click", () => {
  if (!audio) return;
  if (audio.paused) { audio.play(); $("play").textContent = "■ " + T[lang].stop; }
  else { audio.pause(); audio.currentTime = 0; $("play").textContent = "▶ " + T[lang].play; }
});
renderStatic();
