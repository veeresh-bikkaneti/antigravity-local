// Home Chat: persona picker and creator, a chat box, and a Hard reset button with confirmation.
// Layer: components. Imports only ../ui/dom.js. Talks to /api/chat on this same page origin.
// When Home Chat is off, the personas call fails and this panel says so in plain words.
import { el } from "../ui/dom.js";

let refs = null;
let current = null;
let controller = null;

function token() {
  const meta = document.querySelector('meta[name="homeport-token"]');
  return meta ? meta.getAttribute("content") || "" : "";
}

async function call(method, path, data) {
  const res = await fetch(path, {
    method, cache: "no-store",
    headers: { "Content-Type": "application/json", "X-Homeport-Token": token() },
    body: data === undefined ? undefined : JSON.stringify(data),
    signal: controller ? controller.signal : undefined,
  });
  if (!res.ok) {
    let msg = "HTTP " + res.status;
    try { const body = await res.json(); if (body && typeof body.error === "string") msg = body.error; } catch { /* keep the status */ }
    throw new Error(msg);
  }
  return res.json();
}

function note(text) { if (refs) refs.note.textContent = text; }

function addLine(who, text) {
  const line = el("p", "chat-line", who + ": " + text);
  refs.log.append(line);
}

// The facts list: each fact is shown as plain text (textContent), with a Forget button beside it.
function renderFacts(facts) {
  refs.facts.textContent = "";
  if (!facts.length) { refs.facts.append(el("p", "muted", "No facts saved yet.")); return; }
  facts.forEach((text, index) => {
    const row = el("li", "chat-fact", String(text));
    const btn = el("button", "act", "Forget");
    btn.setAttribute("type", "button");
    btn.addEventListener("click", () => forgetFact(index, String(text)));
    row.append(btn);
    refs.facts.append(row);
  });
}

async function loadFacts() {
  if (!current) { renderFacts([]); return; }
  const who = current;
  try {
    const data = await call("GET", "/api/chat/personas/" + encodeURIComponent(who));
    if (who === current) renderFacts(data.facts || []);
  } catch { /* the persona note above already says what went wrong */ }
}

async function rememberFact() {
  const text = refs.fact.value;
  if (!current) { note("Pick or create a persona first."); return; }
  const who = current;
  try {
    const data = await call("POST", "/api/chat/personas/" + encodeURIComponent(who),
      { action: "remember", fact: text });
    if (who !== current) { note("Saved. Switch back to that persona to see its list."); return; }
    refs.fact.value = "";
    renderFacts(data.facts || []);
    note("Saved. The persona will keep that in mind.");
  } catch (err) { note(err && err.message ? err.message : "Could not save that fact."); }
}

// Forget sends the fact's text along with its place in the list, so a stale list (another tab, a quick
// persona switch) is refused by the server instead of removing a different fact.
async function forgetFact(index, text) {
  if (!current) return;
  const who = current;
  try {
    const data = await call("POST", "/api/chat/personas/" + encodeURIComponent(who),
      { action: "forget", index, fact: text });
    if (who !== current) return;
    renderFacts(data.facts || []);
    note("Forgotten.");
  } catch (err) {
    note(err && err.message ? err.message : "Could not forget that fact.");
    loadFacts();  // the list may be out of date; show what is really saved
  }
}

async function refresh() {
  try {
    const data = await call("GET", "/api/chat/personas");
    refs.pick.textContent = "";
    for (const p of data.personas || []) {
      const opt = el("option", "", p.name);
      opt.setAttribute("value", p.id);
      refs.pick.append(opt);
    }
    current = refs.pick.value || null;
    note(data.personas && data.personas.length ? "" : "No personas yet. Create one below.");
    loadFacts();
  } catch {
    note("Home Chat is off. Start Homeport with the Home Chat flag to use it.");
  }
}

async function create() {
  try {
    const data = await call("POST", "/api/chat/personas", {
      name: refs.name.value, system_prompt: refs.sys.value, model: refs.model.value,
    });
    current = data.persona.id;
    refs.log.textContent = "";  // a new persona starts with a clean page, not the last one's lines
    await refresh();
    refs.pick.value = current;
    note("Persona created: " + data.persona.name);
  } catch { note("Could not create that persona. Give it a name and try again."); }
}

async function send() {
  const text = refs.msg.value.trim();
  if (!text || !current) { note("Pick or create a persona first."); return; }
  addLine("You", text);
  refs.msg.value = "";
  controller = new AbortController();
  const who = current;
  try {
    const data = await call("POST", "/api/chat", { persona_id: who, message: text });
    if (who === current) addLine("Model", data.reply || "");  // the reader may have switched persona while it thought
  } catch (err) {
    if (err && err.name === "AbortError") note("Stopped. This exchange may still be saved; use Hard reset to clear it.");
    else note(err && err.message ? err.message : "No answer came back. Check the model is running.");
  }
  controller = null;
}

async function hardReset() {
  if (!current) { note("Pick a persona first."); return; }
  const name = refs.pick.selectedOptions[0] ? refs.pick.selectedOptions[0].textContent : current;
  const ok = window.confirm("Hard reset for " + name + "? This deletes its chat history and remembered facts. It cannot be undone.");
  if (!ok) return;
  try {
    await call("POST", "/api/chat/reset", { persona_id: current, confirm: true });
    refs.log.textContent = "";
    renderFacts([]);
    note("Hard reset done. " + name + " starts empty now.");
  } catch { note("Hard reset did not run."); }
}

export function mount(root) {
  root.textContent = "";
  const title = el("h2", "", "Home Chat");
  const pick = el("select", "chat-pick");
  pick.setAttribute("aria-label", "Persona");
  pick.addEventListener("change", () => { current = pick.value; refs.log.textContent = ""; loadFacts(); });
  const name = el("input", "chat-name"); name.setAttribute("placeholder", "New persona name");
  const sys = el("input", "chat-sys"); sys.setAttribute("placeholder", "Instructions for this persona");
  const model = el("input", "chat-model"); model.setAttribute("placeholder", "Preferred model (optional)");
  const createBtn = el("button", "act", "Create persona"); createBtn.setAttribute("type", "button");
  createBtn.addEventListener("click", create);
  const log = el("div", "chat-log");
  const msg = el("input", "chat-msg"); msg.setAttribute("placeholder", "Type a message");
  msg.setAttribute("aria-label", "Message");
  const sendBtn = el("button", "act", "Send"); sendBtn.setAttribute("type", "button");
  sendBtn.addEventListener("click", send);
  const stopBtn = el("button", "act", "Stop"); stopBtn.setAttribute("type", "button");
  stopBtn.addEventListener("click", () => { if (controller) controller.abort(); });
  const newBtn = el("button", "act", "New chat"); newBtn.setAttribute("type", "button");
  newBtn.addEventListener("click", () => { log.textContent = ""; });
  const resetBtn = el("button", "act", "Hard reset"); resetBtn.setAttribute("type", "button");
  resetBtn.addEventListener("click", hardReset);
  const fact = el("input", "chat-fact-input"); fact.setAttribute("placeholder", "Something the persona should know about you");
  fact.setAttribute("aria-label", "New fact");
  const rememberBtn = el("button", "act", "Remember this"); rememberBtn.setAttribute("type", "button");
  rememberBtn.addEventListener("click", rememberFact);
  const factsList = el("ul", "chat-facts");
  const noteP = el("p", "muted chat-note");
  root.append(title, pick, name, sys, model, createBtn, log, msg, sendBtn, stopBtn, newBtn, resetBtn,
    fact, rememberBtn, factsList, noteP);
  refs = { pick, name, sys, model, log, msg, fact, facts: factsList, note: noteP };
  refresh();
}

export function update() {}
