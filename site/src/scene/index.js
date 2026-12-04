// The home page hologram: wires the vortex, the logos and the hero to the timeline, and owns
// the camera and the loop. It draws into whichever framed pane is on screen, one pass per frame.
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { STEPS } from "../steps.js";
import { finale, lasso, motes } from "./effects.js";
import { buildHero } from "./hero.js";
import { buildLogo } from "./logos3d.js";
import { createTimeline } from "./timeline.js";
import { buildWorld, cssVar, PERSON_POS, slot, SOURCES } from "./vortex.js";

const MAX_RATIO = 1.25, REST_Y = 0.07, FLAT = -Math.PI / 2 + 0.35; // flat on the ring, tipped to stay readable
const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x));
const inOut = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);
const out = (x) => 1 - (1 - x) ** 3;

const FOCUS = {
  overview: { cam: [4.5, 2.75, 7.6], look: [-0.5, 0.65, 0] },
  install: { cam: [3.9, 1.30, 7.10], look: [-0.05, -0.10, 0] },
  clone: { cam: [3.9, 1.45, 7.22], look: [-0.05, 0.07, 0] },
  env: { cam: [3.9, 1.60, 7.34], look: [-0.05, 0.24, 0] },
  server: { cam: [3.9, 1.75, 7.46], look: [-0.05, 0.41, 0] },
  homeport: { cam: [3.9, 1.90, 7.58], look: [-0.05, 0.58, 0] },
  pick: { cam: [3.9, 2.05, 7.70], look: [-0.05, 0.75, 0] },
  context: { cam: [3.9, 2.20, 7.82], look: [-0.05, 0.92, 0] },
  launch: { cam: [3.9, 2.35, 7.94], look: [-0.05, 1.09, 0] },
  onejob: { cam: [3.9, 2.50, 8.06], look: [-0.05, 1.26, 0] },
  apps: { cam: [3.9, 2.65, 8.18], look: [-0.05, 1.43, 0] },
};

function stage(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const key = new THREE.DirectionalLight(0xfff1e2, 2.4);
  key.position.set(3, 4, 5);
  const rim = new THREE.DirectionalLight(0x5fe3d6, 2.2);
  rim.position.set(-4, 2, -3);
  scene.add(new THREE.HemisphereLight(0xcfe9f2, 0x1a2733, 1.1), key, rim);
  return { renderer, scene, env, camera: new THREE.PerspectiveCamera(34, 1, 0.1, 80) };
}

function rings(world, color) {
  return STEPS.map((_, i) => {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.6, 0.012, 8, 56), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.25 }));
    ring.position.copy(slot(i));
    ring.rotation.x = Math.PI / 2;
    world.add(ring);
    return ring;
  });
}

/** A short comet tail behind the flying logo. Zero length switches it off. */
function tail(world, count, color) {
  const dots = Array.from({ length: count }, (_, i) => {
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.035 * (1 - i / count), 8, 6), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.6 * (1 - i / count), depthWrite: false }));
    dot.visible = false;
    world.add(dot);
    return dot;
  });
  return function follow(target) {
    for (let i = dots.length - 1; i >= 0; i--) {
      const lead = i ? dots[i - 1] : target;
      if (!target || !lead || (i && !lead.visible)) { dots[i].visible = false; continue; }
      if (!dots[i].visible) dots[i].position.copy(lead.position);
      else dots[i].position.lerp(lead.position, 0.55);
      dots[i].visible = true;
    }
  };
}

/** Where stop i's logo is right now. Every phase starts where the one before it ended. */
function flight(arc, bounce) {
  const held = new THREE.Vector3(), from = new THREE.Vector3(), over = new THREE.Vector3(), end = new THREE.Vector3();
  const a = new THREE.Vector3(), b = new THREE.Vector3();
  let releasing = -1;
  return function place(logo, i, snap, hand) {
    const { phase, u } = snap;
    end.copy(slot(i)).y += REST_Y + 0.14;
    logo.visible = true;
    let size = 1, spin = 0, tilt = 0, roll = 0, glow = 1.3;
    held.copy(hand).y += 0.12;
    if (phase !== "flick" && phase !== "land") releasing = -1;
    if (phase === "highlight" || phase === "reach") { logo.position.copy(SOURCES[i]); size = 0.9; glow = phase === "highlight" ? 0.1 + 1.2 * u : 1.3; }
    else if (phase === "pinch") { logo.position.copy(SOURCES[i]); size = 0.9 - Math.sin(u * Math.PI) * 0.12; }
    else if (phase === "pull") { logo.position.lerpVectors(SOURCES[i], held, inOut(u)); size = 0.9 + 0.25 * inOut(u); spin = u * 0.6; }
    else if (phase === "turn") { logo.position.copy(held); size = 1.15; spin = 0.6 + Math.sin(u * Math.PI) * 0.9; }
    else if (phase === "flick") {
      if (releasing !== i) { releasing = i; from.copy(logo.position); }
      over.lerpVectors(from, end, 0.45).y += arc;
      const v = inOut(u);
      a.lerpVectors(from, over, v); b.lerpVectors(over, end, v);
      logo.position.lerpVectors(a, b, v);
      size = 1.15 - 0.15 * v; spin = 0.6 * (1 - v); tilt = FLAT * v; roll = v * Math.PI * 2; glow = 1.3 - 0.95 * v; // one barrel roll
    } else if (phase === "land") { logo.position.copy(end).y -= 0.14 * out(u) + Math.sin(u * Math.PI * 2) * bounce * (1 - u); size = 1 + Math.sin(u * Math.PI) * bounce * 1.4; tilt = FLAT; glow = 0.35; }
    logo.scale.setScalar(Math.max(0.001, size));
    logo.rotation.set(tilt, spin, roll);
    logo.userData.glow(glow);
  };
}

export function start({ canvas, panes, isPaused, onStop, motion = {} }) {
  const { fade = 0.3, arc = 0.75, camera: follow = 2.2, pulse = 1, bounce = 0, trail = 0 } = motion;
  const { renderer, scene, env, camera } = stage(canvas); // throws without WebGL; the page handles that
  const world = new THREE.Group();
  scene.add(world);
  const bench = buildWorld(world, STEPS.length);
  const slots = rings(world, bench.colors.line);
  const flash = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.02, 8, 56), new THREE.MeshBasicMaterial({ color: bench.colors.signal, transparent: true, opacity: 0 }));
  flash.rotation.x = Math.PI / 2;
  world.add(flash);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const line = createTimeline({ count: STEPS.length, reduced });
  const hero = buildHero(world, { position: PERSON_POS, env, fallback: bench, fade });
  const place = flight(arc, bounce);
  const comet = tail(world, trail, bench.colors.line);
  const tie = lasso(world, bench.colors.line);
  const rise = motes(world, bench.colors.line, STEPS.length);
  const coding = finale(world, bench.colors.line, bench.screen, STEPS.length);
  const hand = new THREE.Vector3(), cam = new THREE.Vector3(...FOCUS.overview.cam), look = new THREE.Vector3(...FOCUS.overview.look);
  let view = FOCUS.overview, logos = [], plates = [], flashT = 1, dirty = true, shown = "";

  const cyan = new THREE.Color(cssVar("--line"));
  Promise.all([Promise.all(STEPS.map((s) => buildLogo(s.logo3d, cyan))), hero.loaded, document.fonts.ready]).then(([built]) => {
    logos = built;
    plates = STEPS.map((s, i) => {
      const plate = bench.makePlate(`${i + 1} · ${s.name.toUpperCase()}`);
      plate.position.copy(slot(i)).add(new THREE.Vector3(0.98, 0.03, 0.05));
      plate.material.depthTest = false; // rings must not strike through the name
      plate.renderOrder = 10;
      world.add(plate);
      return plate;
    });
    for (const logo of logos) { logo.visible = false; world.add(logo); }
    line.ready();
    hold();
  });

  /** Something changed: draw again. While paused, whatever was asked to fly lands at once. */
  function hold() {
    if (isPaused()) line.settle();
    dirty = true;
  }

  function report(snap) {
    const now = `${snap.stop}:${snap.landed.map(Number).join("")}`;
    if (now === shown) return;
    shown = now;
    onStop({ stop: snap.stop, landed: [...snap.landed] });
  }
  function dress(snap, clock) {
    logos.forEach((logo, i) => {
      const flying = snap.stop === i, down = snap.landed[i];
      if (flying) place(logo, i, snap, world.worldToLocal(hero.handPosition(hand)));
      else { // resting: flat on its ring once landed, otherwise waiting on the desk
        const bob = reduced ? 0 : Math.sin(clock * (down ? 1.3 : 1.1) + i * 1.7) * 0.012 * pulse;
        logo.visible = true;
        logo.position.copy(down ? slot(i) : SOURCES[i]).y += (down ? REST_Y : 0) + bob;
        logo.rotation.set(down ? FLAT : 0, reduced ? 0 : Math.sin(clock * 0.5 + i) * 0.12, 0);
        logo.scale.setScalar(down ? 1 : 0.55);
        logo.userData.glow(down ? 0.35 : 0.1);
      }
      const lit = down || (flying && snap.reading === i); // the card being read lights its own layer at once
      plates[i].visible = lit;
      slots[i].material.opacity = lit ? 0.8 : flying ? 0.5 + Math.sin(clock * 7) * 0.25 : 0.2 + (reduced ? 0 : Math.sin(clock * 2 + i * 0.7) * 0.055);
    });
  }
  function draw(dt, clock) {
    const flown = line.snapshot().stop;
    const landing = line.tick(dt) === "landed";
    if (landing) { flashT = 0; flash.position.copy(slot(flown)); } // not the highest layer: a replay lands lower down
    const snap = line.snapshot();
    if (landing && flown === STEPS.length - 1 && snap.landed.every(Boolean)) { hero.celebrate(); coding.start(); }
    hero.update(snap, clock, dt, reduced, coding.tick(dt));
    scene.updateMatrixWorld();
    dress(snap, clock);
    comet(["pull", "turn", "flick"].includes(snap.phase) ? logos[snap.stop] : null);
    tie(snap, world.worldToLocal(hero.handPosition(hand)), logos[snap.stop], camera);
    rise(dt, snap.landed.filter(Boolean).length);
    flashT = Math.min(1, flashT + dt * 1.5);
    flash.scale.setScalar(0.7 + flashT * 1.3);
    flash.material.opacity = 0.85 * (1 - flashT);
    bench.cloud.rotation.y += dt * 0.15;
    const blend = dt > 0 ? 1 - Math.exp(-dt * follow) : 1;
    cam.lerp(new THREE.Vector3(...view.cam), blend);
    look.lerp(new THREE.Vector3(...view.look), blend);
    // Narrow panes step back so the desk, the hero and the vortex all stay in frame.
    camera.position.copy(cam).sub(look).multiplyScalar(Math.max(1, 1.3 / camera.aspect) ** 0.8).add(look);
    camera.lookAt(look);
    renderer.render(scene, camera);
    report(snap);
  }

  function resize() {
    const box = canvas.parentElement.getBoundingClientRect();
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, MAX_RATIO));
    renderer.setSize(Math.max(1, box.width), Math.max(1, box.height), false);
    camera.aspect = Math.max(1, box.width) / Math.max(1, box.height);
    camera.updateProjectionMatrix();
    dirty = true;
  }
  const sizer = new ResizeObserver(resize);
  panes.forEach((p) => sizer.observe(p));
  // One canvas, moved into whichever pane shows the most.
  const seen = new Map();
  const watcher = new IntersectionObserver((entries) => {
    for (const e of entries) seen.set(e.target, e.intersectionRect.height);
    const [best, height] = [...seen].sort((x, y) => y[1] - x[1])[0];
    if (height > 0 && canvas.parentElement !== best) { best.append(canvas); resize(); }
  }, { threshold: [0, 0.2, 0.4, 0.6, 0.8, 1] });
  panes.forEach((p) => watcher.observe(p));
  resize();

  let last = performance.now() / 1000, clock = 0;
  function frame(ms) {
    requestAnimationFrame(frame);
    const t = ms / 1000, dt = clamp(t - last, 0, 0.05);
    last = t;
    const still = isPaused() || reduced;
    if (document.hidden || (still && !dirty)) return;
    dirty = false;
    clock += still ? 0 : dt;
    draw(still ? 0 : dt, clock);
  }
  requestAnimationFrame(frame);

  return {
    show(i) { view = FOCUS[STEPS[i].key]; coding.cancel(); line.show(i); hold(); },
    overview() { view = FOCUS.overview; coding.cancel(); line.resume(); dirty = true; },
    state: () => ({ ...line.snapshot(), landed: [...line.snapshot().landed], shown: logos.flatMap((l, i) => (l.visible && (line.snapshot().landed[i] || line.snapshot().stop === i) ? [i] : [])), finale: coding.state() }),
    replay(i) { coding.cancel(); line.replay(i); hold(); },
    redraw() { dirty = true; },
    seek(i, f) { coding.cancel(); line.seek(i, f); dirty = true; },
    ready: () => logos.length > 0,
  };
}
