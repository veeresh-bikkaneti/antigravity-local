// Shell: owns the page states, the poll loop, the clock and the command gate.
// Components import only ../ui/dom.js. The shell imports the components and mounts them.
import * as status from "../components/status.js";
import * as island from "../components/island.js";
import * as path from "../components/path.js";
import * as budget from "../components/budget.js";
import * as needs from "../components/needs.js";
import * as timeline from "../components/timeline.js";
import * as inspector from "../components/inspector.js";
import * as commandBar from "../components/command-bar.js";
import * as homeChat from "../components/home-chat.js";
import { say, ask, post } from "../ui/actions.js";
import { $ } from "../ui/dom.js";
import { playIsland } from "../scene/island-view.js";

// Actions stay disabled until the command endpoint exists. It does now.
const COMMANDS_READY = true;

const SLOTS = [
  ["status", status],
  ["island", island],
  ["path", path],
  ["budget", budget],
  ["needs", needs],
  ["timeline", timeline],
  ["inspector", inspector],
  ["command-bar", commandBar],
  ["home-chat", homeChat],
];
const MIN_DELAY_MS = 500;
const RETRY_MS = 3000;
const MOTION_VALUES = ["auto", "on", "off"];
const THEME_VALUES = ["auto", "light", "dark"];

// The token is read once and only sent back in a header. It is never printed.
let token = "";
let mounted = false;
let state = "connecting";
let lastView = null;
let picked = null; // the request row the user opened, by position in view.requests.rows

function readToken() {
  const meta = document.querySelector('meta[name="homeport-token"]');
  token = meta ? meta.getAttribute("content") || "" : "";
}

function slotEl(name) {
  return document.querySelector(`[data-slot="${name}"]`);
}

async function getJson(url) {
  const res = await fetch(url, { cache: "no-store", headers: { "X-Homeport-Token": token } });
  if (!res.ok) throw new Error("HTTP " + res.status);
  return res.json();
}

async function loadSnapshot() {
  try {
    const snap = await getJson("/api/snapshot");
    const settings = snap.settings || {};
    const root = document.documentElement;
    root.setAttribute("data-motion", MOTION_VALUES.includes(settings.motion) ? settings.motion : "auto");
    root.setAttribute("data-theme", THEME_VALUES.includes(settings.theme) ? settings.theme : "auto");
  } catch {
    // Defaults from index.html stay in place. The poll loop reports a real outage.
  }
}

function setPage(next) {
  state = next;
  document.body.setAttribute("data-page", next);
  $("deck").classList.toggle("dim", next === "stale");
  $("notice").textContent = next === "stale" ? "Lost contact with Homeport. Retrying." : "";
}

function showConnecting() {
  setPage("connecting");
  for (const [name] of SLOTS) {
    const slot = slotEl(name);
    slot.textContent = "";
    const note = document.createElement("p");
    note.className = "muted connecting";
    note.textContent = "Connecting...";
    slot.append(note);
  }
}

function mountAll() {
  for (const [name, comp] of SLOTS) comp.mount(slotEl(name));
  mounted = true;
  const island = document.querySelector("[data-island-view]");
  if (island) playIsland(island);
}

// Buttons come from the components. The gate runs after every render.
function applyGate() {
  for (const btn of document.querySelectorAll("[data-cmd]")) {
    if (COMMANDS_READY) {
      btn.disabled = false;
      btn.removeAttribute("title");
    } else {
      btn.disabled = true;
      btn.setAttribute("title", "Available in a later step");
    }
  }
}

function render(view) {
  if (!mounted) mountAll();
  lastView = view;
  const shown = { ...view, picked };
  for (const [, comp] of SLOTS) comp.update(shown);
  applyGate();
}

function stamp() {
  $("clock").textContent = "Updated " + new Date().toLocaleTimeString();
}

// One request at a time: the next poll starts only after this one ends.
async function poll() {
  let delay = RETRY_MS;
  let view = null;
  try {
    view = await getJson("/api/view");
  } catch {
    if (state === "live") setPage("stale");
  }
  if (view) {
    render(view);
    setPage("live");
    stamp();
    const secs = Number(view.refresh_s) || 1;
    delay = Math.max(MIN_DELAY_MS, Math.round(secs * 1000));
  }
  window.setTimeout(poll, delay);
}

// One command at a time is the engine's rule; the page just posts and shows what comes back.
async function route(line, confirm = false) {
  if (!COMMANDS_READY || !line) return;
  try {
    const reply = await post(token, line, confirm);
    if (reply.ask) {
      const alt = reply.alt && { label: reply.alt.label, pick: () => route(reply.alt.line, true) };
      ask(reply.ask, () => route(line, true), reply.raw, alt);
    } else say(reply.msg || "");
  } catch (error) {
    say(String(error.message));
  }
}

function pick(node) {
  picked = Number(node.getAttribute("data-req"));
  if (lastView) render(lastView);
}

document.addEventListener("click", (event) => {
  const bar = event.target.closest("[data-req]");
  if (bar) {
    pick(bar);
    return;
  }
  const btn = event.target.closest("[data-cmd]");
  if (!btn || btn.disabled) return;
  route(btn.getAttribute("data-cmd"));
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" && event.key !== " ") return;
  const bar = event.target.closest("[data-req]");
  if (!bar) return;
  event.preventDefault();
  pick(bar);
});

document.addEventListener("submit", (event) => {
  const form = event.target.closest("form[data-cmd-form]");
  if (!form) return;
  event.preventDefault();
  const input = form.elements.namedItem("line");
  const line = input.value.trim();
  input.value = "";
  route(line);
});

readToken();
showConnecting();
loadSnapshot();
poll();
