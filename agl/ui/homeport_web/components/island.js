// Island scene and the story lines under it.
// Layer: components. Imports only ../ui/dom.js.
import { el, button } from "../ui/dom.js";

let refs = null;

function scene() {
  const canvas = el("canvas", "scene");
  canvas.setAttribute("data-island-view", "models/island.glb");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "A small island with a workshop on the shore");
  return canvas;
}

export function mount(root) {
  root.textContent = "";
  const box = el("section", "island");
  box.setAttribute("aria-label", "Island");
  const drawn = scene();
  const list = el("ol", "story");
  box.append(drawn, list);
  root.append(box);
  refs = { box, list };
}

export function update(view) {
  if (!refs) return;
  refs.box.setAttribute("data-state", view.state || "");
  refs.list.textContent = "";
  for (const line of view.lines || []) {
    const item = el("li", "line");
    item.setAttribute("data-tone", line.tone || "muted");
    item.append(el("p", "line-plain", line.plain || ""), el("p", "line-raw", line.raw || ""));
    if (line.action) item.append(button(line.action.label || "", line.action.cmd || ""));
    refs.list.append(item);
  }
}
