// Home Chat: persona cards, a chat, and a "fridge" of saved facts beside it, with an inline Hard reset check.
// Layer: components. Imports only ../ui/dom.js. Talks to /api/chat on this same page origin.
// When Home Chat is off, the personas call fails and this panel says so in plain words.
import { el } from "../ui/dom.js";

// These mirror agl/core/home_chat.py. A test keeps the two in step, so change them together.
const MAX_FACTS = 30;
const FACTS_BUDGET = 2000;  // characters of facts that go out with one request
const FACT_OVERHEAD = 3;    // the "- " and the line break in front of each fact

let refs = null;
let current = null;
let people = [];
let controller = null;
let busy = false;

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

function personaName() {
  const person = people.find((p) => p.id === current);
  return person ? person.name : "";
}

function addLine(speaker, text) {
  const mine = speaker === "You";
  const row = el("div", "chat-row " + (mine ? "me" : "them"));
  row.append(el("span", "chat-who", mine ? "YOU" : (personaName() || "MODEL").toUpperCase()), el("p", "chat-line", text));
  refs.log.append(row);
  refs.log.scrollTop = refs.log.scrollHeight;
}

function setBusy(on) {
  busy = on;
  refs.send.disabled = on;
  refs.stop.disabled = !on;
  refs.thinking.hidden = !on;
  refs.thinking.textContent = (personaName() || "The persona").toUpperCase() + " IS THINKING";
}

// The persona cards: who you are talking to, and what it was told to be.
function renderCards() {
  refs.cards.textContent = "";
  for (const p of people) {
    const card = el("button", "chat-card");
    card.setAttribute("type", "button");
    card.setAttribute("aria-pressed", p.id === current ? "true" : "false");
    const text = el("span", "chat-card-text");
    const head = el("span", "chat-card-head", p.name);
    if (p.model) head.append(" ", el("span", "chat-mono", p.model));
    text.append(head, el("span", "chat-card-sub", p.system_prompt || "No instructions yet."));
    card.append(el("span", "chat-initial", String(p.name || "?").charAt(0).toUpperCase()), text);
    card.addEventListener("click", () => select(p.id));
    refs.cards.append(card);
  }
  const add = el("button", "chat-card chat-new", refs.create.hidden ? "New persona" : "Close");
  add.setAttribute("type", "button");
  add.addEventListener("click", () => { refs.create.hidden = !refs.create.hidden; renderCards(); });
  refs.cards.append(add);
}

function select(id) {
  current = id;
  controller = null;  // a reply still on its way is ignored below; it can no longer land in this persona's page
  setBusy(false);
  refs.confirm.hidden = true;
  note("");
  renderCards();
  loadDetail();
}

// The facts list: sticky notes drawn as plain text (textContent), each with a Forget button, and a budget bar.
function renderFacts(facts) {
  refs.notes.textContent = "";
  refs.count.textContent = facts.length + " of " + MAX_FACTS + " notes";
  if (!facts.length) {
    refs.notes.append(el("p", "muted", "Nothing on the fridge yet. Stick up a note and " + (personaName() || "the persona") + " will keep it in mind."));
  }
  facts.forEach((text, index) => {
    const sticky = el("div", "chat-sticky");
    sticky.append(el("span", "chat-fact", String(text)));
    const btn = el("button", "chat-forget", "Forget");
    btn.setAttribute("type", "button");
    btn.setAttribute("aria-label", "Forget this note");
    btn.addEventListener("click", () => forgetFact(index, String(text)));
    sticky.append(btn);
    refs.notes.append(sticky);
  });
  let used = 0;
  let sent = 0;
  for (let i = facts.length - 1; i >= 0; i--) {  // the newest facts that fit are the ones that go out
    const cost = String(facts[i]).length + FACT_OVERHEAD;
    if (used + cost > FACTS_BUDGET) break;
    used += cost;
    sent += 1;
  }
  refs.fill.style.width = Math.round((used / FACTS_BUDGET) * 100) + "%";
  refs.budget.textContent = "Room on the fridge: " + used + " of " + FACTS_BUDGET + " characters go out with each request."
    + (facts.length > sent ? " " + (facts.length - sent) + " oldest stay saved but are left out." : "");
}

// One persona's saved page: its chat so far and its notes. Only the persona that is still selected draws.
async function loadDetail() {
  if (!current) { refs.log.textContent = ""; renderFacts([]); return; }
  const mine = current;
  try {
    const data = await call("GET", "/api/chat/personas/" + encodeURIComponent(mine));
    if (mine !== current) return;
    refs.log.textContent = "";
    for (const row of data.history || []) addLine(row.role === "user" ? "You" : "Model", String(row.content));
    renderFacts(data.facts || []);
  } catch { /* the note line already says what went wrong */ }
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
    loadDetail();  // the list may be out of date; show what is really saved
  }
}

async function refresh() {
  try {
    const data = await call("GET", "/api/chat/personas");
    people = data.personas || [];
    if (!people.some((p) => p.id === current)) current = people.length ? people[0].id : null;
    renderCards();
    note(people.length ? "" : "No personas yet. Create one with New persona.");
    loadDetail();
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
    refs.name.value = ""; refs.sys.value = ""; refs.model.value = "";
    refs.create.hidden = true;
    await refresh();
    note("Persona created: " + data.persona.name);
  } catch { note("Could not create that persona. Give it a name and try again."); }
}

async function send() {
  const text = refs.msg.value.trim();
  if (!text || !current) { note("Pick or create a persona first."); return; }
  if (busy) return;
  addLine("You", text);
  refs.msg.value = "";
  const mine = new AbortController();
  controller = mine;
  setBusy(true);
  const who = current;
  try {
    const data = await call("POST", "/api/chat", { persona_id: who, message: text });
    if (who === current) addLine("Model", data.reply || "");  // the reader may have switched persona while it thought
  } catch (err) {
    if (err && err.name === "AbortError") note("Stopped. This exchange may still be saved; use Hard reset to clear it.");
    else note(err && err.message ? err.message : "No answer came back. Check the model is running.");
  }
  if (controller === mine) { controller = null; setBusy(false); }
}

// Hard reset asks first, right on the page: the question names the persona, and nothing is deleted until Yes.
function askReset() {
  if (!current) { note("Pick a persona first."); return; }
  refs.confirmText.textContent = "";
  refs.confirmText.append(el("strong", "", "Hard reset for " + personaName() + "? "),
    "This deletes its chat history and remembered facts. It cannot be undone.");
  refs.yes.textContent = "Yes, reset " + personaName();
  refs.confirm.hidden = false;
}

async function hardReset() {
  if (!current) { note("Pick a persona first."); return; }
  const name = personaName();
  refs.confirm.hidden = true;
  try {
    await call("POST", "/api/chat/reset", { persona_id: current, confirm: true });
    refs.log.textContent = "";
    renderFacts([]);
    note("Hard reset done. " + name + " starts empty now.");
  } catch { note("Hard reset did not run."); }
}

function field(cls, placeholder, label) {
  const input = el("input", cls);
  input.setAttribute("placeholder", placeholder);
  input.setAttribute("aria-label", label || placeholder);
  return input;
}

function onEnter(input, run) {
  input.addEventListener("keydown", (ev) => { if (ev.key === "Enter") run(); });
}

export function mount(root) {
  root.textContent = "";
  root.classList.add("home-chat");
  const title = el("h2", "", "Home Chat");
  const cards = el("div", "chat-cards");

  const name = field("chat-name", "New persona name");
  const sys = field("chat-sys", "Instructions for this persona");
  const model = field("chat-model", "Preferred model (optional)");
  const createBtn = el("button", "act", "Create persona"); createBtn.setAttribute("type", "button");
  createBtn.addEventListener("click", create);
  const createBox = el("div", "chat-create");
  createBox.hidden = true;
  createBox.append(name, sys, model, createBtn);

  const log = el("div", "chat-log");
  log.setAttribute("role", "log");
  log.setAttribute("aria-live", "polite");
  const thinking = el("p", "chat-thinking");
  thinking.hidden = true;

  const confirmText = el("span", "chat-confirm-text");
  const yesBtn = el("button", "act chat-danger"); yesBtn.setAttribute("type", "button");
  yesBtn.addEventListener("click", hardReset);
  const keepBtn = el("button", "act", "Keep it"); keepBtn.setAttribute("type", "button");
  const confirmBox = el("div", "chat-confirm");
  confirmBox.setAttribute("role", "alert");
  confirmBox.hidden = true;
  keepBtn.addEventListener("click", () => { confirmBox.hidden = true; });
  confirmBox.append(confirmText, yesBtn, keepBtn);

  const msg = field("chat-msg", "Type a message", "Message");
  onEnter(msg, send);
  const sendBtn = el("button", "act", "Send"); sendBtn.setAttribute("type", "button");
  sendBtn.addEventListener("click", send);
  const stopBtn = el("button", "act", "Stop"); stopBtn.setAttribute("type", "button");
  stopBtn.disabled = true;
  stopBtn.addEventListener("click", () => { if (controller) controller.abort(); });
  const newBtn = el("button", "act", "New chat"); newBtn.setAttribute("type", "button");
  newBtn.addEventListener("click", () => { log.textContent = ""; });
  const resetBtn = el("button", "act chat-danger-ghost", "Hard reset"); resetBtn.setAttribute("type", "button");
  resetBtn.addEventListener("click", askReset);
  const compose = el("div", "chat-compose");
  const sendRow = el("div", "chat-send");
  sendRow.append(msg, sendBtn, stopBtn);
  const moreRow = el("div", "chat-more");
  moreRow.append(newBtn, resetBtn);
  compose.append(sendRow, moreRow);
  const main = el("section", "chat-main");
  main.setAttribute("aria-label", "Conversation");
  main.append(log, thinking, confirmBox, compose);

  const count = el("span", "muted");
  const fridgeHead = el("div", "chat-fridge-head");
  fridgeHead.append(el("span", "chat-mono", "THE FRIDGE"), count);
  const notes = el("div", "chat-notes");
  const fact = field("chat-fact-input", "A note about you", "New fact");
  onEnter(fact, rememberFact);
  const rememberBtn = el("button", "act", "Remember this"); rememberBtn.setAttribute("type", "button");
  rememberBtn.addEventListener("click", rememberFact);
  const factRow = el("div", "chat-fact-row");
  factRow.append(fact, rememberBtn);
  const fill = el("div", "chat-meter-fill");
  const meter = el("div", "chat-meter");
  meter.append(fill);
  const budget = el("p", "muted chat-budget");
  const noteP = el("p", "muted chat-status");
  noteP.setAttribute("role", "status");
  const fridge = el("aside", "chat-fridge");
  fridge.setAttribute("aria-label", "Saved facts");
  fridge.append(fridgeHead, notes, factRow, meter, budget, noteP);

  const grid = el("div", "chat-grid");
  grid.append(main, fridge);
  root.append(title, cards, createBox, grid);
  refs = { cards, create: createBox, name, sys, model, log, thinking, confirm: confirmBox, confirmText, yes: yesBtn,
    msg, send: sendBtn, stop: stopBtn, fact, notes, count, fill, budget, note: noteP };
  refresh();
}

export function update() {}
