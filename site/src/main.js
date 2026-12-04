import "@fontsource/shippori-mincho/latin-500.css";
import "@fontsource/atkinson-hyperlegible-next/400.css";
import "@fontsource/atkinson-hyperlegible-next/700.css";
import "./styles.css";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { STEPS } from "./steps.js";

gsap.registerPlugin(ScrollTrigger);

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const root = document.documentElement;
const status = $("#status");
const say = (msg) => { status.textContent = ""; requestAnimationFrame(() => { status.textContent = msg; }); };

/* ---- phone menu ---- */
const menuBtn = $("#menu-toggle");
menuBtn?.addEventListener("click", () => {
  const open = document.body.classList.toggle("nav-open");
  menuBtn.setAttribute("aria-expanded", String(open));
});
$$(".bar nav a").forEach((a) => a.addEventListener("click", () => document.body.classList.remove("nav-open")));

/* ---- motion: respects the OS setting, and the visitor can pause or resume at any time ---- */
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const state = { paused: reduce.matches };
const isPaused = () => state.paused;
const toggle = $("#motion-toggle");
const heroPause = $("#hero-pause");
let scene = null;
function renderMotion() {
  toggle.setAttribute("aria-pressed", String(state.paused));
  toggle.textContent = state.paused ? "Resume motion" : "Pause motion";
  if (heroPause) {
    heroPause.setAttribute("aria-pressed", String(state.paused));
    heroPause.textContent = state.paused ? "▶ Resume motion" : "❚❚ Pause motion";
  }
  root.classList.toggle("motion-off", state.paused);
  scene?.redraw();
}
function setPaused(v) { state.paused = v; renderMotion(); say(state.paused ? "Motion paused" : "Motion playing"); }
toggle.addEventListener("click", () => setPaused(!state.paused));
heroPause?.addEventListener("click", () => setPaused(!state.paused));
reduce.addEventListener("change", (e) => { state.paused = e.matches; renderMotion(); });
renderMotion();

/* ---- copy buttons ---- */
for (const box of $$(".code")) {
  const btn = $(".copy", box);
  const code = $("code", box);
  if (!btn || !code) continue;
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

/* ---- scroll story: guide cards ask the hologram for their stop; sections only move the camera ---- */
function activate(step) {
  $$(".step.is-active, .stop-card.is-active").forEach((s) => s.classList.remove("is-active"));
  step?.classList.add("is-active");
  if (!step) return;
  if (step.dataset.focus) scene?.focus(step.dataset.focus);
  else if (step.dataset.stop !== undefined) scene?.jump(Number(step.dataset.stop));
}
for (const step of $$(".step, .stop-card")) {
  ScrollTrigger.create({ trigger: step, start: "top 62%", end: "bottom 38%", onToggle: (self) => { if (self.isActive) activate(step); } });
}
const sectionFocus = [
  ["#game", "person"],
  [".pillars", "pillars"],
  ["#limits", "cloud"],
  ["#faq", "showcase"],
  ["footer", "assembly"],
];
for (const [sel, focusName] of sectionFocus) {
  const el = $(sel);
  if (!el) continue;
  const zoom = () => { $$(".step.is-active, .stop-card.is-active").forEach((s) => s.classList.remove("is-active")); scene?.focus(focusName); };
  ScrollTrigger.create({ trigger: el, start: "top 55%", onEnter: zoom, onEnterBack: zoom });
}
ScrollTrigger.create({ trigger: ".hero", start: "top top", end: "bottom 55%", onToggle: (self) => { if (self.isActive) activate(null); } });

/* ---- one canvas, two homes: the pane starts in the hero and moves into the
   guide's sticky slot while the guide is on screen, then moves back. The
   scene never restarts; only the wrapper changes parent. ---- */
const wrap = $("#stage-wrap");
const heroSlot = $("#pane-slot-hero");
const guideSlot = $("#pane-slot-guide");
function movePane(toGuide) {
  const target = toGuide ? guideSlot : heroSlot;
  if (target && wrap && wrap.parentElement !== target) {
    target.append(wrap);
    scene?.redraw();
  }
}
ScrollTrigger.create({
  trigger: "#guide", start: "top 60%", end: "bottom 40%",
  onToggle: (self) => movePane(self.isActive),
});

/* ---- hero hologram controls + stack readout ---- */
const LAYER_NAMES = STEPS.map((s) => s.name);
const stackList = $("#stack-list");
const stackCount = $("#stack-count");
const stackJust = $("#stack-just");
function updateStack({ count, top, landing, playing, event }) {
  if (!stackList) return;
  stackCount.textContent = `${count} / ${LAYER_NAMES.length}`;
  if (landing >= 0) stackJust.innerHTML = `Now adding <b>stop ${landing + 1} · ${LAYER_NAMES[landing]}</b>…`;
  else if (top >= 0) stackJust.innerHTML = `Just added: <b>stop ${top + 1} · ${LAYER_NAMES[top]}</b>`;
  else stackJust.textContent = "Nothing stacked yet - stop 1 is the base.";
  for (const li of $$(".stack-item", stackList)) {
    const layer = Number(li.dataset.layer) - 1;
    const st = $(".lstate", li);
    li.classList.remove("is-in", "is-top", "is-landing");
    if (landing === layer) { li.classList.add("is-landing"); st.textContent = "▼ LANDING"; }
    else if (layer === top && top >= 0) { li.classList.add("is-top"); st.textContent = "TOP · JUST ADDED"; }
    else if (layer < count) { li.classList.add("is-in"); st.textContent = ""; }
    else st.textContent = "";
  }
  $("#hero-prev").disabled = count === 0;
  $("#hero-next").disabled = count >= LAYER_NAMES.length;
  $("#hero-replay").disabled = count === 0;
  $("#hero-play").textContent = playing ? "⏸ Playing - tap to stop" : "▶ Play the assembly";
  if (event === "landed" && top >= 0) say(`Stop ${top + 1} of ${LAYER_NAMES.length} landed: ${LAYER_NAMES[top]}. ${count} stops stacked so far.`);
}
function wireHeroControls() {
  for (const li of $$(".stack-item", stackList)) { // each stop is a button: click it to watch it again
    li.tabIndex = 0;
    li.setAttribute("role", "button");
    const go = () => scene?.jump(Number(li.dataset.layer) - 1);
    li.addEventListener("click", go);
    li.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
  }
  $("#hero-prev").addEventListener("click", () => scene?.stepTo(scene.getCount() - 1));
  $("#hero-next").addEventListener("click", () => scene?.stepTo(scene.getCount() + 1));
  $("#hero-play").addEventListener("click", () => scene?.play());
  $("#hero-replay").addEventListener("click", () => scene?.replay());
  $("#hero-reset").addEventListener("click", () => scene?.reset());
}

/* ---- no WebGL: the ten stops as a plain list, with the same logos as the hologram ---- */
function listStopsFlat() {
  const list = document.createElement("ol");
  list.className = "flat-stops";
  list.setAttribute("aria-label", "The ten setup stops");
  for (const [i, step] of STEPS.entries()) {
    const li = document.createElement("li");
    li.append(`${step.name}: ${step.line}`);
    const logos = $(`.stack-item[data-layer="${i + 1}"] .llogos`);
    if (logos) li.append(logos.cloneNode(true));
    list.append(li);
  }
  heroSlot?.append(list);
}

/* ---- the 3D drawing loads after the page has painted ---- */
async function boot() {
  const canvas = $("#stage");
  try {
    const { start } = await import("./scene/index.js");
    scene = start({ canvas, tags: $$(".tag"), isPaused, onStack: updateStack });
    wireHeroControls();
    ScrollTrigger.refresh();
    root.classList.add("has-3d");
  } catch (err) {
    console.warn("The 3D drawing is unavailable; the page still works without it.", err);
    wrap?.remove();
    guideSlot?.remove();
    listStopsFlat();
    root.classList.add("no-3d");
    $$(".hero-controls .btn").forEach((b) => { b.disabled = true; });
  }
}
if ("requestIdleCallback" in window) requestIdleCallback(boot, { timeout: 1500 });
else setTimeout(boot, 300);

/* ---- reveal: sections ease in the first time they reach the screen.
   Skipped entirely for reduced motion, so nothing ever starts hidden. ---- */
if (!reduce.matches && "IntersectionObserver" in window) {
  const items = $$(".panel, .flow-node, .game, .watch, .limits li, .faq details, .stop-card, .pillar, .prep-item");
  items.forEach((el) => el.setAttribute("data-reveal", ""));
  root.classList.add("reveal");
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting) { e.target.classList.add("is-revealed"); io.unobserve(e.target); }
    }
  }, { rootMargin: "0px 0px -8% 0px" });
  items.forEach((el) => io.observe(el));
}

/* ---- architecture tabs: a diagram loads only when the section is near the screen ---- */
const tabs = $$('[role="tab"]');
const frame = $("#diagram");
if (tabs.length && frame) {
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
}
