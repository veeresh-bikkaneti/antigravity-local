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
    note("Hard reset done. " + name + " starts empty now.");
  } catch { note("Hard reset did not run."); }
}

export function mount(root) {
  root.textContent = "";
  const title = el("h2", "", "Home Chat");
  const pick = el("select", "chat-pick");
  pick.setAttribute("aria-label", "Persona");
  pick.addEventListener("change", () => { current = pick.value; refs.log.textContent = ""; });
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
  const noteP = el("p", "muted chat-note");
  root.append(title, pick, name, sys, model, createBtn, log, msg, sendBtn, stopBtn, newBtn, resetBtn, noteP);
  refs = { pick, name, sys, model, log, msg, note: noteP };
  refresh();
}

export function update() {}
