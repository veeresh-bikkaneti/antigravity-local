// The no-3D hero: a flat still of the same pyramid the hologram builds.
// Stops come from steps.js, bottom (Install) to top (Coding apps), so the two cannot drift.
import { STEPS } from "./steps.js";

const NS = "http://www.w3.org/2000/svg";
const CENTRE = 170, BASE = 512, ROW = 48, SLAB = 40, WIDEST = 150, NARROW = 10.5;

function add(parent, tag, attrs, text) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text) el.textContent = text;
  return parent.appendChild(el);
}

export function drawHeroStill() {
  const svg = document.querySelector("[data-hero-still]");
  if (!svg) return;
  STEPS.forEach((step, i) => {
    const top = BASE - ROW * (i + 1), low = WIDEST - NARROW * i, high = low - NARROW * 0.7, mid = top + SLAB / 2;
    const layer = add(svg, "g", { class: "ha-layer", style: `--i:${i}` });
    add(layer, "polygon", { class: "ha-face", points: `${CENTRE - low},${top + SLAB} ${CENTRE - high},${top} ${CENTRE + high},${top} ${CENTRE + low},${top + SLAB}` });
    add(layer, "text", { class: "ha-num", x: CENTRE, y: mid + 7, "text-anchor": "middle" }, String(i + 1));
    add(layer, "path", { class: "ha-lead", d: `M${CENTRE + (low + high) / 2 + 4} ${mid} H334` });
    add(layer, "text", { class: "ha-label", x: 342, y: mid + 7 }, step.name);
  });
  add(svg, "text", { class: "ha-caption", x: CENTRE, y: 545, "text-anchor": "middle" }, "your machine");
}
