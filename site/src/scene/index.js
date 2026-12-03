// The home page hologram: wires the bench, cards and hero to the timeline, and owns the camera and loop.
import * as THREE from "three";
import { STEPS } from "../steps.js";
import { buildBench, slabEdge } from "./bench.js";
import { buildCards } from "./cards.js";
import { buildHero } from "./hero.js";
import { cardFace, iconTile } from "./logos.js";
import { buildStage, selectiveBloom } from "./stage.js";
import { createTimeline } from "./timeline.js";

// What each guide step and page section does: `stop` builds that stop; `turn` and `zoom` nudge the camera.
const FOCUS = {
  overview: { turn: 0, zoom: 1 },
  ollama: { stop: 0, turn: 0, zoom: 1 },
  model: { stop: 5, turn: 0.08, zoom: 0.96 },
  repo: { stop: 1, turn: -0.08, zoom: 0.96 },
  app: { stop: 9, turn: 0.12, zoom: 0.96 },
  venv: { stop: 2, turn: -0.1, zoom: 0.94 },
  agent: { stop: 7, turn: 0.06, zoom: 0.94 },
  job: { stop: 8, turn: 0.14, zoom: 0.92 },
  editor: { stop: 9, turn: -0.04, zoom: 0.96 },
  person: { turn: -0.25, zoom: 0.85 },
  pillars: { turn: 0.2, zoom: 1.05 },
  cloud: { turn: -0.15, zoom: 1.15 },
  showcase: { turn: 0.25, zoom: 1.05 },
  assembly: { all: true, turn: 0, zoom: 1 },
};
const LOOK = new THREE.Vector3(0.6, 1.95, 0), DISTANCE = 7.8, HEIGHT = 0.1;
const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

/** The camera: eases toward the focused view, plus whatever the visitor dragged or zoomed. */
function cameraRig(camera) {
  const aim = { turn: 0, zoom: 1 }, eased = { turn: 0, zoom: 1 }, drag = { turn: 0, zoom: 1 };
  return {
    aim, drag,
    place(blend) {
      eased.turn += (aim.turn - eased.turn) * blend;
      eased.zoom += (aim.zoom - eased.zoom) * blend;
      const turn = eased.turn + drag.turn;
      const far = DISTANCE * eased.zoom * drag.zoom * Math.max(1, 1.15 / camera.aspect);
      camera.position.set(LOOK.x + Math.sin(turn) * far, LOOK.y + HEIGHT, LOOK.z + Math.cos(turn) * far);
      camera.lookAt(LOOK);
      camera.updateMatrixWorld();
    },
  };
}

/** Drag the empty space to look around; Ctrl + scroll zooms. Plain scrolling stays with the page. */
function orbit(canvas, drag, changed) {
  let grab = null;
  canvas.addEventListener("pointerdown", (e) => { grab = { x: e.clientX, turn: drag.turn }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (!grab) return;
    drag.turn = clamp(grab.turn - (e.clientX - grab.x) * 0.004, -0.7, 0.7);
    changed();
  });
  for (const type of ["pointerup", "pointercancel"]) canvas.addEventListener(type, () => { grab = null; });
  canvas.addEventListener("wheel", (e) => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    drag.zoom = clamp(drag.zoom * (1 + Math.sign(e.deltaY) * 0.08), 0.7, 1.4);
    changed();
  }, { passive: false });
}

/** Names beside the slabs, one per placed stop. */
function tagPlacer(tags, camera) {
  const at = new THREE.Vector3();
  return (snap, width, height) => {
    for (const tag of tags) {
      const i = STEPS.findIndex((s) => s.key === tag.dataset.anchor);
      const show = i >= 0 && i < snap.placed;
      tag.classList.toggle("is-visible", show);
      tag.classList.toggle("is-active", show && i === snap.placed - 1);
      if (!show) continue;
      slabEdge(i, at).project(camera);
      tag.style.transform = `translate(${(((at.x + 1) / 2) * width + 6).toFixed(1)}px, ${(((1 - at.y) / 2) * height).toFixed(1)}px) translate(0, -50%)`;
    }
  };
}

/** Everything the page buttons and the guide scroll can ask of the build. */
function director({ line, rig, isPaused, emit }) {
  let wanted = null; // a request made before the model finished loading
  function jump(i) {
    const k = clamp(i, 0, STEPS.length - 1);
    wanted = k + 1;
    line.pause();
    if (isPaused()) line.setPlaced(k + 1);
    else line.jump(k);
    emit("jump");
  }
  function stepTo(n) {
    if (n === line.snapshot().placed + 1) { jump(n - 1); return; }
    wanted = n;
    line.setPlaced(n);
    emit("set");
  }
  return {
    jump,
    stepTo,
    begin() {
      line.ready();
      if (wanted !== null) line.setPlaced(wanted);
      else if (isPaused()) line.setPlaced(STEPS.length);
      else line.jump(4); // the mockup opens mid-build, with Homeport on its way
      emit("ready");
    },
    focus(name) {
      const f = FOCUS[name] ?? FOCUS.overview;
      Object.assign(rig.aim, { turn: f.turn, zoom: f.zoom });
      if (f.all) stepTo(STEPS.length);
      else if (f.stop !== undefined) jump(f.stop);
      else emit("look");
    },
    getCount: () => line.snapshot().placed,
    play() {
      if (line.snapshot().playing) line.pause();
      else if (isPaused()) line.setPlaced(STEPS.length);
      else line.play();
      emit("play");
    },
    replay() { jump(Math.max(0, line.snapshot().placed - 1)); },
    reset() { Object.assign(rig.drag, { turn: 0, zoom: 1 }); Object.assign(rig.aim, FOCUS.overview); stepTo(0); },
  };
}

export function start({ canvas, tags, isPaused, onStack }) {
  const { renderer, scene, env, camera } = buildStage(canvas); // throws without WebGL; main.js handles that
  const bloom = selectiveBloom(renderer, scene, camera);
  const line = createTimeline({ count: STEPS.length, reduced: matchMedia("(prefers-reduced-motion: reduce)").matches });
  const rig = cameraRig(camera);
  const placeTags = tagPlacer(tags, camera);
  const view = { ox: -0.24 };
  const wide = matchMedia("(min-width: 62em)");
  const hand = new THREE.Vector3();
  let parts = null, dirty = true, width = 1, height = 1;

  function emit(event) {
    const s = line.snapshot();
    dirty = true;
    if (s.phase !== "loading") onStack({ count: s.placed, top: s.placed - 1, landing: s.stop, playing: s.playing, event });
  }
  const direct = director({ line, rig, isPaused, emit });

  const heroLoaded = new Promise((done) => { parts = { hero: buildHero(scene, env, done) }; });
  Promise.all([Promise.all(STEPS.map(iconTile)), heroLoaded]).then(([tiles]) => {
    parts.bench = buildBench(scene, tiles);
    parts.cards = buildCards(scene, STEPS.map((s, i) => cardFace(s, i, tiles[i])));
    direct.begin();
  });

  function applyView() {
    camera.aspect = width / height;
    // Wide screens slide the bench right of the text; narrow ones lift it above the text.
    camera.setViewOffset(width, height, (wide.matches ? view.ox : 0) * width, (wide.matches ? 0 : 0.22) * height, width, height);
    camera.updateProjectionMatrix();
    dirty = true;
  }
  function resize() {
    width = Math.max(1, innerWidth); height = Math.max(1, innerHeight);
    const ratio = Math.min(devicePixelRatio || 1, 1.75);
    renderer.setPixelRatio(ratio);
    renderer.setSize(width, height, false);
    bloom.setSize(width, height, ratio);
    applyView();
  }
  addEventListener("resize", resize);
  wide.addEventListener("change", applyView);
  resize();
  orbit(canvas, rig.drag, () => { dirty = true; });

  function draw(dt, clock, still) {
    const event = line.tick(dt);
    const snap = line.snapshot();
    if (event === "landed") { parts.bench.burst(snap.placed - 1); emit("landed"); }
    else if (snap.playing && snap.phase === "highlight") emit("next");
    rig.place(still ? 1 : Math.min(1, dt * 2.5));
    parts.hero.update(snap, clock, dt);
    scene.updateMatrixWorld();
    parts.cards.update(snap, parts.hero.handPosition(hand), camera, clock);
    parts.bench.update(snap, clock, dt);
    placeTags(snap, width, height);
    bloom.render();
  }
  let last = performance.now() / 1000, clock = 0;
  function frame(ms) {
    requestAnimationFrame(frame);
    const t = ms / 1000, dt = clamp(t - last, 0, 0.05);
    last = t;
    const still = isPaused();
    if (!parts.bench || document.hidden || (still && !dirty)) return;
    dirty = false;
    clock += still ? 0 : dt;
    draw(still ? 0 : dt, clock, still);
  }
  requestAnimationFrame(frame);

  return { ...direct, view, redraw() { dirty = true; }, refresh: applyView };
}
