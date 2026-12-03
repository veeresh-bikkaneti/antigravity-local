// Timeline: one bar per request, drawn from view.requests.bars (oldest on the left).
// Layer: components. Imports only ../ui/dom.js. A bar with a row carries data-req for the shell to route.
import { el, svg } from "../ui/dom.js";

const WIDTH = 900;
const HEIGHT = 110;
const GAP = 3;
const MAX_BAR = 26;
const BASELINE = 6;
let refs = null;

export function mount(root) {
  root.textContent = "";
  const box = el("section", "timeline");
  box.setAttribute("aria-label", "Timeline");
  const chart = svg("svg", { viewBox: `0 0 ${WIDTH} ${HEIGHT}`, role: "group", "aria-label": "Requests, oldest on the left" });
  box.append(el("h2", null, "Timeline"), chart);
  root.append(box);
  refs = { chart };
}

export function update(view) {
  if (!refs) return;
  const panel = view.requests || {};
  const bars = panel.bars || [];
  const rows = panel.rows || [];
  refs.chart.textContent = "";
  const count = bars.length;
  if (count === 0) return;
  const width = Math.min(MAX_BAR, (WIDTH - GAP * (count - 1)) / count);
  bars.forEach((pct, i) => {
    const index = count - 1 - i; // rows are newest first, bars oldest first
    const row = rows[index];
    const height = Math.max(2, ((HEIGHT - BASELINE) * Number(pct)) / 100);
    const cls = ["bar", row && row.status === "Cut" ? "cut" : "", row && index === view.picked ? "sel" : ""];
    const node = svg("rect", { x: i * (width + GAP), y: HEIGHT - BASELINE - height, width, height, class: cls.join(" ").trim() });
    if (row) {
      node.setAttribute("data-req", index);
      node.setAttribute("tabindex", "0");
      node.setAttribute("role", "button");
      node.setAttribute("aria-label", `${row.agent || "request"} ${row.status || ""}`.trim());
    }
    refs.chart.append(node);
  });
}
