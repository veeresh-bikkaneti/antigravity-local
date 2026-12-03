// Inspector: the numbers of one request, the picked bar or else the newest.
// Layer: components. Imports only ../ui/dom.js. Labels only; every value comes from view.requests.rows.
import { el } from "../ui/dom.js";

const FIELDS = [
  ["Agent", "agent", ""],
  ["Endpoint", "endpoint", ""],
  ["Model", "model", ""],
  ["Result", "status", ""],
  ["Prompt tokens", "prompt", ""],
  ["Reused from cache", "reuse_pct", "%"],
  ["Answer tokens", "answer", ""],
  ["Reading time", "read_s", " s"],
  ["Writing time", "write_s", " s"],
  ["Speed", "speed", " tokens per second"],
];
let refs = null;
let tab = "Request";
let last = null;
const TABS = ["Request", "Agents", "Log", "Models"];

// One tab's lines of text. Every word comes from the view.
function lines(view, name) {
  if (name === "Agents") {
    const rows = (view.tiles && view.tiles.agents && view.tiles.agents.rows) || [];
    return rows.map((r) => r.line);
  }
  if (name === "Models") {
    return (view.models || []).map((m) => m.line);
  }
  const log = view.log || {};
  return log.heading ? [log.heading, ...(log.lines || [])] : [];
}

function tiles(view) {
  refs.tiles.textContent = "";
  for (const tile of Object.values(view.tiles || {})) {
    const item = el("div", "tile");
    item.append(el("strong", null, tile.title), el("p", null, tile.text), el("p", "tile-raw", tile.raw));
    refs.tiles.append(item);
  }
}

function show(value, unit) {
  return value === null || value === undefined ? "not reported" : String(value) + unit;
}

export function mount(root) {
  root.textContent = "";
  const box = el("section", "insp");
  box.setAttribute("aria-label", "Request");
  box.setAttribute("aria-live", "polite");
  const list = el("dl", "kv");
  const nav = el("div", "tabs");
  for (const name of TABS) {
    const button = el("button", "tab", name);
    button.setAttribute("type", "button");
    button.addEventListener("click", () => {
      tab = name;
      if (last) update(last);
    });
    nav.append(button);
  }
  const text = el("pre", "tab-text");
  const strip = el("div", "tiles");
  box.setAttribute("aria-label", "Details");
  box.append(nav, list, text);
  root.append(strip, box);
  refs = { box, list, text, nav, tiles: strip };
}

export function update(view) {
  if (!refs) return;
  last = view;
  tiles(view);
  for (const button of refs.nav.children) button.setAttribute("aria-pressed", String(button.textContent === tab));
  refs.list.hidden = tab !== "Request";
  refs.text.hidden = tab === "Request";
  if (tab !== "Request") refs.text.textContent = lines(view, tab).join("\n");
  const rows = (view.requests && view.requests.rows) || [];
  const row = rows[view.picked] || rows[0];
  refs.list.textContent = "";
  if (!row) return;
  for (const [label, key, unit] of FIELDS) {
    refs.list.append(el("dt", null, label), el("dd", null, show(row[key], unit)));
  }
}
