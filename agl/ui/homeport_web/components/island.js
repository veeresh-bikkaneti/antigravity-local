// Island scene and the story lines under it.
// Layer: components. Imports only ../ui/dom.js.
import { el, svg, button } from "../ui/dom.js";

let refs = null;

function scene() {
  const root = svg("svg", { class: "scene", viewBox: "0 0 320 180", role: "img", "aria-label": "A small island with a workshop on the shore" });
  root.append(
    svg("rect", { class: "sky", x: 0, y: 0, width: 320, height: 110 }),
    svg("rect", { class: "sea", x: 0, y: 110, width: 320, height: 70 }),
    svg("path", { class: "land", d: "M40 112 Q90 70 160 80 Q230 70 280 112 Z" }),
    svg("path", { class: "roof", d: "M122 76 L158 48 L194 76 Z" }),
    svg("rect", { class: "wall", x: 130, y: 76, width: 56, height: 36 }),
  );
  const win = svg("rect", { class: "window", x: 148, y: 88, width: 20, height: 16 });
  root.append(win);
  const boat = svg("g", { transform: "translate(60 132)" });
  const moving = svg("g", { class: "boat" });
  moving.append(
    svg("path", { class: "hull", d: "M0 0 H34 L28 8 H6 Z" }),
    svg("path", { class: "sail", d: "M16 0 V-26 L30 -4 Z" }),
  );
  boat.append(moving);
  root.append(boat);
  return { root, win };
}

export function mount(root) {
  root.textContent = "";
  const box = el("section", "island");
  box.setAttribute("aria-label", "Island");
  const drawn = scene();
  const list = el("ol", "story");
  box.append(drawn.root, list);
  root.append(box);
  refs = { box, win: drawn.win, list };
}

export function update(view) {
  if (!refs) return;
  refs.box.setAttribute("data-state", view.state || "");
  const lit = view.state === "IDLE" || view.state === "GEN";
  refs.win.setAttribute("data-lit", lit ? "yes" : "no");
  refs.list.textContent = "";
  for (const line of view.lines || []) {
    const item = el("li", "line");
    item.setAttribute("data-tone", line.tone || "muted");
    item.append(el("p", "line-plain", line.plain || ""), el("p", "line-raw", line.raw || ""));
    if (line.action) item.append(button(line.action.label || "", line.action.cmd || ""));
    refs.list.append(item);
  }
}
