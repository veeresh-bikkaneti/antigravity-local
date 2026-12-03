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

function show(value, unit) {
  return value === null || value === undefined ? "not reported" : String(value) + unit;
}

export function mount(root) {
  root.textContent = "";
  const box = el("section", "insp");
  box.setAttribute("aria-label", "Request");
  box.setAttribute("aria-live", "polite");
  const list = el("dl", "kv");
  box.append(el("h2", null, "Request"), list);
  root.append(box);
  refs = { box, list };
}

export function update(view) {
  if (!refs) return;
  const rows = (view.requests && view.requests.rows) || [];
  const row = rows[view.picked] || rows[0];
  refs.list.textContent = "";
  refs.box.hidden = !row;
  if (!row) return;
  for (const [label, key, unit] of FIELDS) {
    refs.list.append(el("dt", null, label), el("dd", null, show(row[key], unit)));
  }
}
