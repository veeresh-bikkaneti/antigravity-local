// The vortex bench: the old hologram from the #111 page, rebuilt inside the
// #112 module split and recolored cyan for the slate theme. A stack platform
// with a dashed axis through it; ten ghost rings wait as empty slots, and each
// stop's logo lands as one ring layer with its nameplate. To the left stands
// the desk the logos are pulled from (monitor, keyboard, files, mug, tower);
// up to the right floats the cloud, dashed and never used.
import * as THREE from "three";
import { GLOW, INK } from "./logos.js";

export const ROOM = 0x2e4256; // slate blue-gray, matches the page theme
export const TABLE = new THREE.Vector3(1.35, 0.95, 0.3);
const TOP = TABLE.y + 0.04, LAYER_H = 0.2, GAP = 0.04, SPARKS = 60;
export const slabY = (i) => TOP + 0.02 + LAYER_H / 2 + i * (LAYER_H + GAP);
export const slabEdge = (i, out) => out.set(TABLE.x + 1.06, slabY(i), TABLE.z + 0.3);
const CYAN = new THREE.Color(GLOW);
const EMBER = new THREE.Color(0xee6a5c);
const FLAG = new THREE.Color(0xb9a58f); // the cloud that is not used

/** Marks an object as hologram (kept from #112; the flights use it for the beam). */
export const holo = (obj) => { obj.userData.holo = true; return obj; };
export const additive = (opacity, color = GLOW) => ({ color, opacity, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false });

const wire = (geo, opacity = 0.7, color = CYAN) => new THREE.LineSegments(
  new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color, transparent: true, opacity }));
const fill = (geo, opacity = 0.12, color = CYAN) => new THREE.Mesh(geo,
  new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false }));
const at = (obj, x, y, z) => { obj.position.set(x, y, z); return obj; };

/** Code on the monitor: dark screen, bars of code in the scene's colours. */
function codeTexture() {
  const c = document.createElement("canvas");
  c.width = 512; c.height = 320;
  const x = c.getContext("2d");
  x.fillStyle = "#0d1620"; x.fillRect(0, 0, 512, 320);
  x.fillStyle = "rgba(255,255,255,.08)"; x.fillRect(0, 0, 512, 26);
  ["#ff5f57", "#febc2e", "#28c840"].forEach((col, i) => { x.fillStyle = col; x.beginPath(); x.arc(16 + i * 20, 13, 5, 0, 7); x.fill(); });
  const cols = ["#5fe3d6", "#dffcf8", "#ee6a5c", "#9fd8d2", "#5fe3d6", "#7fa8b8"];
  for (let i = 0; i < 11; i++) {
    const y = 44 + i * 24;
    x.fillStyle = cols[i % cols.length];
    const len = 40 + ((i * 67 + 31) % 150);
    x.fillRect(14 + (i % 3) * 16, y, len, 9);
    if (i % 2) { x.fillStyle = cols[(i + 2) % cols.length]; x.fillRect(30 + len, y, 50, 9); }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** A stop's name on a small plate at the front of its ring, so stacked layers never cover each other's names. */
function makePlate(text) {
  const cv = document.createElement("canvas");
  cv.width = 1024; cv.height = 112;
  const x = cv.getContext("2d");
  x.fillStyle = "rgba(13, 26, 36, 0.92)";
  x.strokeStyle = GLOW; x.lineWidth = 4;
  x.beginPath(); x.roundRect(6, 14, cv.width - 12, cv.height - 28, 26); x.fill(); x.stroke();
  x.font = "700 52px 'Atkinson Hyperlegible Next', system-ui, sans-serif";
  x.textAlign = "center"; x.textBaseline = "middle";
  x.fillStyle = INK;
  x.fillText(text.toUpperCase(), cv.width / 2, cv.height / 2 + 2);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0 }));
  sp.scale.set(1.55, 0.17, 1);
  return sp;
}

function platform(scene) {
  const metal = (color) => new THREE.MeshStandardMaterial({ color, metalness: 0.6, roughness: 0.4 });
  const add = (geo, mat, y) => { const m = new THREE.Mesh(geo, mat); m.position.set(TABLE.x, y, TABLE.z); scene.add(m); return m; };
  const grid = new THREE.GridHelper(16, 32, GLOW, GLOW);
  Object.assign(grid.material, { transparent: true, opacity: 0.13 });
  scene.add(grid);
  add(new THREE.CylinderGeometry(0.5, 0.75, TABLE.y, 32), metal(0x223140), TABLE.y / 2);
  add(new THREE.CylinderGeometry(1.6, 1.55, 0.08, 64), metal(0x2c3f52), TABLE.y);
  const flat = (geo, opacity, lift) => {
    const m = holo(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ ...additive(opacity), side: THREE.DoubleSide })));
    m.rotation.x = -Math.PI / 2;
    m.position.set(TABLE.x, TOP + lift, TABLE.z);
    scene.add(m);
    return m;
  };
  return {
    disc: flat(new THREE.CircleGeometry(1.5, 64), 0.1, 0.002),
    arc: flat(new THREE.RingGeometry(1.18, 1.24, 64, 1, 0, Math.PI * 1.3), 0.6, 0.006),
  };
}

/** The dashed axis the rings stack around, from the platform to above the top slot. */
function axis(scene, count) {
  const pts = [new THREE.Vector3(TABLE.x, TOP, TABLE.z), new THREE.Vector3(TABLE.x, slabY(count - 1) + 0.8, TABLE.z)];
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineDashedMaterial({ color: CYAN, dashSize: 0.14, gapSize: 0.1, transparent: true, opacity: 0.55 }));
  line.computeLineDistances();
  scene.add(line);
  return line;
}

/** The desk the hero pulls each logo from: monitor with code, keyboard, files, mug, mouse, tower. */
function desk(scene) {
  const g = new THREE.Group();
  scene.add(g);
  g.add(at(fill(new THREE.BoxGeometry(2.6, 0.08, 1.2), 0.1), -2.3, 1.0, -0.55));
  g.add(at(wire(new THREE.BoxGeometry(2.6, 0.08, 1.2), 0.65), -2.3, 1.0, -0.55));
  for (const [lx, lz] of [[-3.5, -1.1], [-3.5, 0.0], [-1.1, -1.1], [-1.1, 0.0]]) {
    g.add(at(wire(new THREE.BoxGeometry(0.08, 1.0, 0.08), 0.6), lx, 0.5, lz));
  }
  const monitor = new THREE.Group();
  monitor.position.set(-2.5, 1.04, -0.8);
  monitor.rotation.y = 0.35;
  g.add(monitor);
  monitor.add(at(wire(new THREE.BoxGeometry(0.34, 0.3, 0.06), 0.8), 0, 0.15, -0.05));
  monitor.add(at(fill(new THREE.BoxGeometry(1.42, 0.92, 0.06), 0.18), 0, 0.78, 0));
  monitor.add(at(wire(new THREE.BoxGeometry(1.42, 0.92, 0.06), 0.9), 0, 0.78, 0));
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 0.8), new THREE.MeshBasicMaterial({ map: codeTexture() }));
  screen.position.set(0, 0.78, 0.035);
  monitor.add(screen);
  const keyboard = new THREE.Group();
  keyboard.position.set(-2.0, 1.06, 0.05);
  keyboard.rotation.y = 0.3;
  keyboard.rotation.x = -0.06;
  g.add(keyboard);
  keyboard.add(at(fill(new THREE.BoxGeometry(0.98, 0.05, 0.36), 0.18), 0, 0, 0));
  keyboard.add(at(wire(new THREE.BoxGeometry(0.98, 0.05, 0.36), 0.8), 0, 0, 0));
  for (let kr = 0; kr < 3; kr++) for (let kc = 0; kc < 11; kc++) {
    keyboard.add(at(wire(new THREE.BoxGeometry(0.07, 0.03, 0.07), 0.55), -0.42 + kc * 0.084, 0.035, -0.11 + kr * 0.1));
  }
  keyboard.add(at(wire(new THREE.BoxGeometry(0.4, 0.03, 0.07), 0.55), 0, 0.035, 0.12));
  const mouse = at(fill(new THREE.SphereGeometry(0.075, 12, 10), 0.22), -1.45, 1.05, 0.1);
  mouse.scale.set(1, 0.55, 1.35);
  g.add(mouse);
  g.add(at(fill(new THREE.CylinderGeometry(0.07, 0.06, 0.14, 14), 0.85, EMBER), -3.15, 1.11, -0.15));
  const folder = at(fill(new THREE.BoxGeometry(0.46, 0.05, 0.34), 0.22), -1.6, 1.05, -0.5);
  folder.rotation.y = -0.3;
  g.add(folder, at(wire(new THREE.BoxGeometry(0.46, 0.05, 0.34), 0.8), -1.6, 1.05, -0.5));
  const tower = new THREE.Group();
  tower.position.set(-3.35, 0.46, -0.7);
  g.add(tower);
  tower.add(at(fill(new THREE.BoxGeometry(0.42, 0.92, 0.85), 0.18), 0, 0, 0));
  tower.add(at(wire(new THREE.BoxGeometry(0.42, 0.92, 0.85), 0.9), 0, 0, 0));
  tower.add(at(fill(new THREE.BoxGeometry(0.03, 0.8, 0.06), 0.9, EMBER), 0.22, 0, 0.18));
}

/** The cloud: dashed and disconnected on purpose, labelled so nobody mistakes it for part of the stack. */
function cloud(scene) {
  const g = new THREE.Group();
  g.position.set(2.9, 3.7, -1.6);
  scene.add(g);
  const pts = [];
  for (let a = 0; a <= 64; a++) { const t = (a / 64) * Math.PI * 2; pts.push(new THREE.Vector3(Math.cos(t) * 0.62, Math.sin(t) * 0.42, 0)); }
  const ring = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineDashedMaterial({ color: FLAG, dashSize: 0.12, gapSize: 0.09, transparent: true, opacity: 0.85 }));
  ring.computeLineDistances();
  g.add(ring);
  g.add(wire(new THREE.SphereGeometry(0.3, 10, 8), 0.35, FLAG));
  const plate = makePlate("Cloud - not used");
  plate.position.set(0, -0.62, 0);
  plate.material.opacity = 0.9;
  g.add(plate);
  return g;
}

/** One ring layer of the vortex: a flat cyan ring, its rim, and its nameplate. */
function ringLayer(scene, name) {
  const g = new THREE.Group();
  const face = holo(new THREE.Mesh(new THREE.RingGeometry(0.4, 0.98, 48),
    new THREE.MeshBasicMaterial({ ...additive(0.16), side: THREE.DoubleSide })));
  face.rotation.x = -Math.PI / 2;
  const rim = (r, tube, opacity) => {
    const m = holo(new THREE.Mesh(new THREE.TorusGeometry(r, tube, 8, 48),
      new THREE.MeshBasicMaterial({ ...additive(opacity) })));
    m.rotation.x = Math.PI / 2;
    return m;
  };
  const plate = makePlate(name);
  plate.position.set(0, 0, 1.06);
  g.add(face, rim(0.98, 0.016, 0.95), rim(0.4, 0.01, 0.6), plate);
  g.visible = false;
  scene.add(g);
  return { g, face, plate };
}

function sparkBurst(scene) {
  const pos = new Float32Array(SPARKS * 3), speed = Array.from({ length: SPARKS }, () => new THREE.Vector3());
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const points = holo(new THREE.Points(geo, new THREE.PointsMaterial({ ...additive(0.9), size: 0.05 })));
  points.visible = false;
  points.frustumCulled = false;
  scene.add(points);
  let age = 0;
  return {
    start(y) {
      for (let k = 0; k < SPARKS; k++) {
        pos.set([TABLE.x + (Math.random() - 0.5) * 1.4, y, TABLE.z + (Math.random() - 0.5) * 1.4], k * 3);
        speed[k].set((Math.random() - 0.5) * 1.8, Math.random() * 3, (Math.random() - 0.5) * 1.8);
      }
      age = 0; points.visible = true;
    },
    update(dt) {
      if (!points.visible) return;
      age += dt;
      for (let k = 0; k < SPARKS; k++) {
        pos[k * 3] += speed[k].x * dt; pos[k * 3 + 1] += speed[k].y * dt; pos[k * 3 + 2] += speed[k].z * dt;
        speed[k].y -= 10 * dt;
      }
      geo.attributes.position.needsUpdate = true;
      points.material.opacity = Math.max(0, 0.9 - age * 1.6);
      points.visible = age < 0.6;
    },
  };
}

/** Energy motes rising inside the vortex axis; the more layers landed, the brighter and faster they climb. */
function energyStream(scene, count) {
  const N = 110, base = TOP + 0.05, topY = slabY(count - 1) + 0.85;
  const pos = new Float32Array(N * 3), speed = new Float32Array(N);
  for (let k = 0; k < N; k++) {
    const r = Math.sqrt(Math.random()) * 0.5, a = Math.random() * Math.PI * 2;
    pos.set([Math.cos(a) * r, base + Math.random() * (topY - base), Math.sin(a) * r], k * 3);
    speed[k] = 0.8 + Math.random() * 0.5;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const points = holo(new THREE.Points(geo, new THREE.PointsMaterial({ ...additive(0.2), size: 0.045 })));
  points.position.set(TABLE.x, 0, TABLE.z);
  points.frustumCulled = false;
  scene.add(points);
  return {
    update(dt, placed) {
      points.rotation.y += dt * (0.3 + placed * 0.05);
      const climb = dt * (0.22 + placed * 0.05);
      for (let k = 0; k < N; k++) {
        pos[k * 3 + 1] += climb * speed[k];
        if (pos[k * 3 + 1] > topY) pos[k * 3 + 1] = base;
      }
      geo.attributes.position.needsUpdate = true;
      points.material.opacity = Math.min(0.6, 0.16 + placed * 0.045);
    },
  };
}

export function buildBench(scene, names) {
  const { disc, arc } = platform(scene);
  const ax = axis(scene, names.length);
  const stream = energyStream(scene, names.length);
  desk(scene);
  const cloudGroup = cloud(scene);
  const ghosts = names.map((_, i) => {
    const gh = new THREE.Mesh(new THREE.TorusGeometry(0.68, 0.012, 8, 44),
      new THREE.MeshBasicMaterial({ color: CYAN, transparent: true, opacity: 0.22 }));
    gh.rotation.x = Math.PI / 2;
    gh.position.set(TABLE.x, slabY(i), TABLE.z);
    scene.add(gh);
    return gh;
  });
  const highlight = new THREE.Mesh(new THREE.TorusGeometry(0.74, 0.025, 10, 48),
    new THREE.MeshBasicMaterial({ color: EMBER, transparent: true, opacity: 0 }));
  highlight.rotation.x = Math.PI / 2;
  scene.add(highlight);
  const layers = names.map((name) => ringLayer(scene, name));
  const sparks = sparkBurst(scene);
  return {
    burst(i) { sparks.start(slabY(i)); },
    update(snap, now, dt) {
      disc.material.opacity = 0.08 + Math.sin(now * 2) * 0.02;
      arc.rotation.z = now * 0.5;
      ax.material.opacity = 0.45 + Math.sin(now * 1.6) * 0.12;
      cloudGroup.rotation.y += dt * 0.15;
      // A layer starts to form halfway through the flick, like the slabs did.
      let forming = 0;
      if (snap.phase === "land") forming = 0.5 + snap.u / 2;
      else if (snap.phase === "flick") forming = snap.u - 0.5;
      layers.forEach((layer, i) => {
        const arriving = i === snap.stop && forming > 0;
        const q = arriving ? Math.min(1, forming) : 1;
        layer.g.visible = i < snap.placed || arriving;
        layer.g.position.set(TABLE.x, slabY(i) + (1 - q) * 0.45, TABLE.z);
        layer.g.scale.set(0.2 + 0.8 * q, 1, 0.2 + 0.8 * q);
        layer.face.material.opacity = 0.16 * q + (i < snap.placed ? 0.05 : 0);
        layer.plate.material.opacity = i < snap.placed ? 0.95 : q * 0.9;
        ghosts[i].visible = i >= snap.placed && !arriving;
        ghosts[i].material.opacity = 0.2 + Math.sin(now * 2 + i * 0.7) * 0.055; // empty slots shimmer while they wait
      });
      stream.update(dt, snap.placed);
      const top = snap.stop >= 0 && forming > 0 ? snap.stop : snap.placed - 1;
      highlight.visible = top >= 0;
      if (top >= 0) {
        highlight.position.set(TABLE.x, slabY(top) + 0.03, TABLE.z);
        highlight.material.opacity = 0.55 + Math.sin(now * 3.4) * 0.25;
      }
      sparks.update(dt);
    },
  };
}
