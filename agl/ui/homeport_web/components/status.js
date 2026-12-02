// Status lamp, state word and one-line verdict.
// Layer: components. Imports only ../ui/dom.js.
import { el } from "../ui/dom.js";

let refs = null;

export function mount(root) {
  root.textContent = "";
  const box = el("section", "status");
  box.setAttribute("aria-label", "Status");
  const lamp = el("span", "lamp");
  lamp.setAttribute("aria-hidden", "true");
  const text = el("div", "status-text");
  const word = el("b", "status-word");
  const verdict = el("p", "status-verdict");
  text.append(word, verdict);
  box.append(lamp, text);
  root.append(box);
  refs = { box, word, verdict };
}

export function update(view) {
  if (!refs) return;
  refs.box.setAttribute("data-state", view.state || "");
  refs.word.textContent = view.word || "";
  refs.verdict.textContent = view.verdict || "";
}
