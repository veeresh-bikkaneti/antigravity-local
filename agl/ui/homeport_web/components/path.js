// Request path: the stations as a row of cards, each with a status dot.
// Layer: components. Imports only ../ui/dom.js.
import { el } from "../ui/dom.js";

let list = null;

export function mount(root) {
  root.textContent = "";
  const box = el("section", "path");
  box.setAttribute("aria-label", "Request path");
  box.append(el("h2", null, "Request path"));
  list = el("ol", "stations");
  box.append(list);
  root.append(box);
}

export function update(view) {
  if (!list) return;
  list.textContent = "";
  for (const st of view.stations || []) {
    const card = el("li", "station");
    card.setAttribute("data-id", st.id || "");
    const head = el("div", "station-head");
    const dot = el("span", "dot");
    dot.setAttribute("data-dot", st.dot || "off");
    head.append(dot, el("b", "station-title", st.title || ""));
    card.append(head, el("p", "station-value num", st.value || ""), el("p", "station-sub muted", st.sub || ""));
    list.append(card);
  }
}
