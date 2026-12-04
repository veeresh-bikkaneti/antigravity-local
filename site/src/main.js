import "@fontsource/big-shoulders-display/latin-800";
import "@fontsource/atkinson-hyperlegible-next/400.css";
import "@fontsource/atkinson-hyperlegible-next/700.css";
import "@fontsource/ibm-plex-mono/latin-500";
import "./styles.css";
// hologram feel, tuned for this page
const motion = { fade: 0.42, arc: 1.15, camera: 3.2, pulse: 1.7, bounce: 0.06, trail: 16 };
import { STEPS } from "./steps.js";
import { drawHeroStill } from "./hero-still.js";
import { markHtml } from "./stage-icons.js";
import { start } from "./scene/index.js";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const root = document.documentElement;
const status = $("#status");
const say = (msg) => { status.textContent = ""; requestAnimationFrame(() => { status.textContent = msg; }); };

/* ---- motion: respects the OS setting, and the visitor can pause or resume at any time ---- */
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const state = { paused: reduce.matches };
const isPaused = () => state.paused;
// The scene reads the OS setting once. If it asks for stillness, nothing flies, so offer no flight controls.
const stillOnly = reduce.matches;
const toggle = $("#motion-toggle");
toggle.hidden = stillOnly;
let scene = null;
function renderMotion() {
  toggle.setAttribute("aria-pressed", String(state.paused));
  toggle.textContent = state.paused ? "Resume motion" : "Pause motion";
  root.classList.toggle("motion-off", state.paused);
  scene?.redraw();
}
function setPaused(v) { state.paused = v; renderMotion(); say(state.paused ? "Motion paused" : "Motion playing"); }
toggle.addEventListener("click", () => setPaused(!state.paused));
reduce.addEventListener("change", (e) => { state.paused = e.matches; renderMotion(); });
renderMotion();

/* ---- copy buttons ---- */
for (const box of $$(".code")) {
  const btn = $(".copy", box);
  const code = $("code", box);
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code.textContent.trim());
      btn.textContent = "Copied";
      say("Copied to clipboard");
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const sel = getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      btn.textContent = "Selected";
      say("Selected. Press Ctrl+C or Cmd+C to copy");
    }
    setTimeout(() => { btn.textContent = "Copy"; }, 1600);
  });
}

/* ---- architecture tabs: a diagram loads only when the section is near the screen ---- */
const tabs = $$('[role="tab"]');
const frame = $("#diagram");
const panel = $("#panel");
const note = $("#diagram-note");
const openLink = $("#diagram-open");
let selected = tabs[0];
let frameLoaded = false;

function selectTab(tab, moveFocus = false) {
  selected = tab;
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
  }
  panel.setAttribute("aria-labelledby", tab.id);
  frame.title = `${tab.dataset.title} diagram`;
  note.textContent = tab.dataset.note;
  openLink.href = tab.dataset.src;
  if (frameLoaded) frame.src = tab.dataset.src;
  if (moveFocus) tab.focus();
}
tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => selectTab(tab));
  tab.addEventListener("keydown", (e) => {
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    selectTab(tabs[(next + tabs.length) % tabs.length], true);
  });
});
new IntersectionObserver((entries, obs) => {
  if (entries.some((e) => e.isIntersecting)) {
    frameLoaded = true;
    frame.src = selected.dataset.src;
    obs.disconnect();
  }
}, { rootMargin: "900px 0px" }).observe($("#architecture"));

/* ---- the hologram: strip, cards and the framed panes. Without WebGL the flat drawing and the strip stay. ---- */
const stops = $$("#strip .stop"), cards = $$(".steps .step"), panes = $$(".deck");
cards.forEach((card, i) => card.querySelector(".num")?.insertAdjacentHTML("afterend", `<span class="glyph">${markHtml(STEPS[i].logo3d)}</span>`));
function paint({ stop, landed }) {
  stops.forEach((el, i) => {
    el.classList.toggle("done", landed[i]);
    el.classList.toggle("now", i === stop);
  });
}
drawHeroStill();

function boot() {
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  panes[0].append(canvas);
  try {
    scene = start({ canvas, panes, motion, isPaused, onStop: paint });
  } catch (err) {
    console.warn("The 3D drawing is unavailable; the page still works without it.", err);
    canvas.remove();
    root.classList.add("no-3d");
    return;
  }
  root.classList.add("has-3d");
  window.hologram = scene;
  stops.forEach((b, i) => { b.disabled = stillOnly; b.addEventListener("click", () => scene.replay(i)); });
  // In the guide, the hologram stacks up to the card being read.
  const reading = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      cards.forEach((c) => c.classList.toggle("on", c === e.target));
      scene.show(cards.indexOf(e.target));
    }
  }, { rootMargin: "-55% 0px -44% 0px" });
  cards.forEach((c) => reading.observe(c));
  new IntersectionObserver(([e]) => {
    if (e.intersectionRatio <= 0.6) return;
    cards.forEach((c) => c.classList.remove("on"));
    scene.overview();
  }, { threshold: [0.6] }).observe(panes[0]);
}
boot();

/* ---- reveal: sections ease in the first time they reach the screen.
   Skipped entirely for reduced motion, so nothing ever starts hidden. ---- */
if (!reduce.matches && "IntersectionObserver" in window) {
  const items = $$(".sheet, .flow-node, .game, .watch, .limits li, .faq details");
  items.forEach((el) => el.setAttribute("data-reveal", ""));
  root.classList.add("reveal");
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) { e.target.classList.add("is-revealed"); io.unobserve(e.target); }
    }
  }, { rootMargin: "0px 0px -8% 0px" });
  items.forEach((el) => io.observe(el));
}
