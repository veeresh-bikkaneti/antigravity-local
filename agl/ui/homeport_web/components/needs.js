// Needs you list and the event log.
// Layer: components. Imports only ../ui/dom.js.
import { el, button } from "../ui/dom.js";

let refs = null;

export function mount(root) {
  root.textContent = "";
  const box = el("section", "needs");
  box.setAttribute("aria-label", "Needs you");
  const needsList = el("div", "needs-list");
  const events = el("ol", "events");
  box.append(el("h2", null, "Needs you"), needsList, el("h2", null, "Events"), events);
  root.append(box);
  refs = { needsList, events };
}

export function update(view) {
  if (!refs) return;
  const needs = view.needs || [];
  refs.needsList.textContent = "";
  if (needs.length === 0) {
    refs.needsList.append(el("p", "muted", "Nothing needs you. All healthy."));
  }
  for (const need of needs) {
    const item = el("div", "need");
    item.append(el("p", "need-text", need.text || ""));
    if (need.action) item.append(button(need.action.label || "", need.action.cmd || ""));
    refs.needsList.append(item);
  }
  refs.events.textContent = "";
  for (const ev of view.events || []) {
    const li = el("li", "event");
    li.setAttribute("data-level", ev.level || "info");
    li.append(
      el("span", "event-t num muted", ev.t || ""),
      el("span", "event-level", ev.level || ""),
      el("span", "event-text", ev.text || ""),
    );
    refs.events.append(li);
  }
}
