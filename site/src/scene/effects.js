// The extra life in the hologram: the lasso from the hand to a logo, the motes and shimmer inside
// the vortex, and the short finale where the finished stack sends the hero back to the desk to code.
import * as THREE from "three";
import { CORE, LAYER_H, slot } from "./vortex.js";

const clamp = (x) => Math.min(1, Math.max(0, x));
const ease = (x) => x * x * (3 - 2 * x);
const glow = (color, opacity) => ({ color, transparent: true, opacity, depthWrite: false, blending: THREE.AdditiveBlending });

function line(world, color, points, Kind = THREE.Line) {
  const mesh = new Kind(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial(glow(color, 0.9)));
  mesh.frustumCulled = false;
  mesh.visible = false;
  world.add(mesh);
  return mesh;
}

/** A sagging rope from the hand to the logo, with a loop that closes on "pinch" and goes slack after "pull". */
export function lasso(world, color) {
  const SEGMENTS = 24;
  const rope = line(world, color, Array.from({ length: SEGMENTS + 1 }, () => new THREE.Vector3()));
  const loop = line(world, color, Array.from({ length: 32 }, (_, i) => {
    const a = (i / 32) * Math.PI * 2;
    return new THREE.Vector3(Math.cos(a) * 0.27, Math.sin(a) * 0.27, 0);
  }), THREE.LineLoop);
  const mid = new THREE.Vector3(), tip = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3();
  return function tie(snap, hand, logo, camera) {
    const { phase, u } = snap;
    const on = !!logo && ["reach", "pinch", "pull", "turn"].includes(phase);
    rope.visible = loop.visible = on;
    if (!on) return;
    const slack = phase === "turn" ? ease(u) : 0;
    if (phase === "reach") tip.lerpVectors(hand, logo.position, ease(u)); // the throw
    else tip.copy(logo.position);
    mid.lerpVectors(hand, tip, 0.5).y += phase === "reach" ? 0.35 : phase === "pinch" ? 0.12 : -0.06 - slack * 0.5;
    const points = rope.geometry.attributes.position;
    for (let i = 0; i <= SEGMENTS; i++) {
      const v = i / SEGMENTS;
      a.lerpVectors(hand, mid, v); b.lerpVectors(mid, tip, v); a.lerp(b, v);
      points.setXYZ(i, a.x, a.y, a.z);
    }
    points.needsUpdate = true;
    loop.position.copy(tip);
    loop.quaternion.copy(camera.quaternion);
    loop.scale.setScalar(phase === "reach" ? 1.7 : phase === "pinch" ? 1.7 - 0.7 * ease(u) : 1 + slack * 0.5);
    rope.material.opacity = loop.material.opacity = 0.9 * (1 - slack);
  };
}

/** Motes rising up the axis, brighter and faster per layer landed. */
export function motes(world, color, count) {
  const N = 90, base = CORE.y - 0.15, height = count * LAYER_H + 0.3;
  const seeds = Array.from({ length: N }, () => ({ r: Math.sqrt(Math.random()) * 0.5, a: Math.random() * Math.PI * 2, y: Math.random(), v: 0.8 + Math.random() * 0.5 }));
  const geo = new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(N * 3), 3));
  const cloud = new THREE.Points(geo, new THREE.PointsMaterial({ ...glow(color, 0.2), size: 0.035 }));
  cloud.frustumCulled = false;
  world.add(cloud);
  return function rise(dt, placed) {
    const power = placed / count;
    seeds.forEach((s, i) => {
      s.y = (s.y + (dt * s.v * (0.08 + power * 0.22))) % 1;
      geo.attributes.position.setXYZ(i, CORE.x + Math.cos(s.a) * s.r, base + s.y * height, CORE.z + Math.sin(s.a) * s.r);
    });
    geo.attributes.position.needsUpdate = true;
    cloud.material.opacity = 0.2 + power * 0.65;
  };
}

// The finale, in seconds from the tenth landing: hop, beam to the monitor, turn and type, tick, turn back.
const HOP = 0.55, BEAM = 0.45, TYPED = 2.4, END = 3;
const CODE = ["<!doctype html>", "<html>", "  <body>", "    <h1>Hello, local</h1>", "  </body>", "</html>"];

/** The agent writes workspace/index.html and it is checked. Plays once; cancel() puts the desk back. */
export function finale(world, color, screen, count) {
  const idle = screen.material.map;
  const cv = document.createElement("canvas");
  cv.width = 512; cv.height = 320;
  const page = new THREE.CanvasTexture(cv);
  page.colorSpace = THREE.SRGBColorSpace;
  const beam = line(world, color, [new THREE.Vector3(), new THREE.Vector3()]);
  const target = new THREE.Vector3();
  let t = -1, drawn = "";

  function write(chars, tick) {
    const key = `${chars}:${tick}`;
    if (key === drawn) return;
    drawn = key;
    const c = cv.getContext("2d");
    c.fillStyle = "#101820"; c.fillRect(0, 0, 512, 320);
    c.font = "600 26px 'IBM Plex Mono', monospace";
    c.fillStyle = "#5fe3d6"; c.fillText("workspace/index.html", 18, 40);
    c.fillStyle = "#eafffb";
    let left = chars;
    CODE.forEach((text, i) => { if (left > 0) c.fillText(text.slice(0, left), 18, 86 + i * 34); left -= text.length; });
    if (tick) {
      c.strokeStyle = "#28c840"; c.lineWidth = 14;
      c.beginPath(); c.moveTo(390, 250); c.lineTo(425, 285); c.lineTo(485, 205); c.stroke();
    }
    page.needsUpdate = true;
    screen.material.map = page;
  }

  return {
    start() { t = 0; drawn = ""; },
    cancel() { t = -1; beam.visible = false; screen.material.map = idle; },
    state: () => ({ t, file: screen.material.map === page, done: t >= END }),
    /** Returns how far the hero has turned to the desk (0 to 1) and the typing nod. */
    tick(dt) {
      if (t < 0) return { turn: 0, nod: 0 };
      t = Math.min(END, t + dt);
      const s = t - HOP;
      beam.visible = s > 0 && t < TYPED;
      if (beam.visible) {
        screen.getWorldPosition(target);
        world.worldToLocal(target);
        const top = slot(count - 1);
        beam.geometry.setFromPoints([top, top.clone().lerp(target, ease(clamp(s / BEAM)))]);
      }
      const typing = clamp((s - BEAM) / (TYPED - HOP - BEAM));
      if (s > BEAM) write(Math.floor(typing * CODE.join("").length), t >= TYPED);
      return { turn: ease(clamp(s / BEAM)) * (1 - ease(clamp((t - TYPED - 0.2) / (END - TYPED - 0.2)))), nod: typing > 0 && typing < 1 ? Math.sin(t * 22) * 0.025 : 0 };
    },
  };
}
