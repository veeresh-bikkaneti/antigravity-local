// Command bar: one input, completion from the engine's list (view.commands), and a Run button.
// Layer: components. Imports only ../ui/dom.js. The shell reads the form and posts the line.
import { el } from "../ui/dom.js";

let refs = null;

export function mount(root) {
  root.textContent = "";
  const form = el("form", "cmd");
  form.setAttribute("data-cmd-form", "1");
  form.setAttribute("autocomplete", "off");
  const input = el("input", "cmd-input");
  for (const [key, value] of [["name", "line"], ["type", "text"], ["list", "cmd-list"], ["aria-label", "Command"],
    ["placeholder", "Type a command"], ["spellcheck", "false"]]) input.setAttribute(key, value);
  const list = el("datalist");
  list.setAttribute("id", "cmd-list");
  const run = el("button", "act", "Run");
  run.setAttribute("type", "submit");
  form.append(input, list, run);
  root.append(form);
  refs = { list };
}

export function update(view) {
  if (!refs) return;
  refs.list.textContent = "";
  for (const name of view.commands || []) {
    const option = el("option");
    option.setAttribute("value", name);
    refs.list.append(option);
  }
}
