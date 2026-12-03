// Command bar: one input, completion from the engine's list (view.commands), and a Run button.
// Layer: components. Imports only ../ui/dom.js. The shell reads the form and posts the line.
import { el } from "../ui/dom.js";

let refs = null;
let latest = { commands: [], choices: {} };

// The full lines the typed text could become: the same rule as the engine's complete(line, choices).
export function complete(line, commands, choices) {
  const text = line.trimStart();
  const space = text.indexOf(" ");
  if (space < 0) return commands.filter((name) => name.startsWith(text.toLowerCase()));
  const name = text.slice(0, space).toLowerCase();
  const rest = text.slice(space + 1).toLowerCase();
  return (choices[name] || []).filter((word) => word.toLowerCase().startsWith(rest)).map((word) => name + " " + word);
}

// Tab takes the first match; with nothing left to add it moves the focus as usual.
function onTab(event) {
  if (event.key !== "Tab" || event.shiftKey || !event.target.value) return;
  const found = complete(event.target.value, latest.commands, latest.choices)[0];
  if (!found || found === event.target.value) return;
  event.preventDefault();
  event.target.value = found;
}

export function mount(root) {
  root.textContent = "";
  const form = el("form", "cmd");
  form.setAttribute("data-cmd-form", "1");
  form.setAttribute("autocomplete", "off");
  const input = el("input", "cmd-input");
  for (const [key, value] of [["name", "line"], ["type", "text"], ["list", "cmd-list"], ["aria-label", "Command"],
    ["placeholder", "Type a command"], ["spellcheck", "false"]]) input.setAttribute(key, value);
  input.addEventListener("keydown", onTab);
  const list = el("datalist");
  list.setAttribute("id", "cmd-list");
  const run = el("button", "act", "Run");
  run.setAttribute("type", "submit");
  form.append(input, list, run);
  const login = el("label", "login");
  const box = el("input");
  box.setAttribute("type", "checkbox");
  box.setAttribute("id", "login-toggle");
  const label = el("span", "login-label");
  const note = el("span", "login-note");
  login.append(box, label, note);
  root.append(form, login);
  refs = { list, box, label, note };
}

// The start-at-login toggle. The words come from view.login. Click sends "login on" or "login off" through
// the shell (data-cmd); when the engine says it is not available the box is disabled and carries no command.
function showLogin(login) {
  const { box, label, note } = refs;
  label.textContent = login.label || "";
  box.checked = Boolean(login.on);
  box.disabled = !login.available;
  if (login.available) box.setAttribute("data-cmd", login.on ? "login off" : "login on");
  else box.removeAttribute("data-cmd");
  note.textContent = login.available ? "" : `Not available yet. ${login.reason || ""}`;
}

export function update(view) {
  if (!refs) return;
  refs.list.textContent = "";
  latest = { commands: view.commands || [], choices: view.choices || {} };
  const argued = Object.entries(latest.choices).flatMap(([name, words]) => words.map((word) => name + " " + word));
  for (const name of [...latest.commands, ...argued]) {
    const option = el("option");
    option.setAttribute("value", name);
    refs.list.append(option);
  }
  if (view.login) showLogin(view.login);
}
