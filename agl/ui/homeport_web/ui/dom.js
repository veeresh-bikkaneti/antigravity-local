// Tiny DOM helpers. Components import only this file.
// Data goes in with textContent and setAttribute. Markup is never built from strings.

// createElementNS needs this namespace id. It is an identifier, not an address: a browser
// never fetches it. The URL gate in the tests allowlists the two w3.org namespace constants.
const SVG_NS = "http://www.w3.org/2000/svg";

export function $(id) {
  return document.getElementById(id);
}

export function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

export function svg(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
  return node;
}

// An action button. The shell turns it off until commands are ready.
export function button(label, cmd) {
  const btn = el("button", "act", label);
  btn.setAttribute("type", "button");
  btn.setAttribute("data-cmd", cmd);
  return btn;
}

export function clampPct(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return 0;
  return Math.min(100, Math.max(0, n));
}
