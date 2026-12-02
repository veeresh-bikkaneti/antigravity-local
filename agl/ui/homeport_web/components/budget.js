// Memory budget: VRAM and context bars, each with its raw numbers.
// Layer: components. Imports only ../ui/dom.js.
import { el, clampPct } from "../ui/dom.js";

let list = null;

export function mount(root) {
  root.textContent = "";
  const box = el("section", "budget");
  box.setAttribute("aria-label", "Memory budget");
  box.append(el("h2", null, "Memory budget"));
  list = el("div", "bars");
  box.append(list);
  root.append(box);
}

function bar(data) {
  const row = el("div", "bar");
  row.setAttribute("data-tone", data.tone || "muted");
  const track = el("div", "track");
  const fill = el("span", "fill");
  fill.style.width = clampPct(data.pct) + "%";
  track.append(fill);
  row.append(el("b", "bar-label", data.label || ""), track, el("p", "bar-raw num muted", data.raw || ""));
  return row;
}

export function update(view) {
  if (!list) return;
  list.textContent = "";
  const budget = view.budget || {};
  for (const key of ["vram", "context"]) {
    if (budget[key]) list.append(bar(budget[key]));
  }
}
