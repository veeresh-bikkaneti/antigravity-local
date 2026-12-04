// The flights: for each stop, ONE 3D logo waits in the workspace - on the
// monitor, the keyboard or the files folder, as in the old drawing. When its
// stop comes, the hero's hand draws it out: it travels with his hand, turns,
// and is flicked into the vortex, where it lands flat on its ring layer.
// Marks are extruded from the site's own SVG files at runtime; brands with no
// cleared logo file fly as name tiles, never as their mark.
import * as THREE from "three";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { STEPS } from "../steps.js";
import { additive, holo, slabY, TABLE } from "./bench.js";
import { chipTile, logoUrl } from "./logos.js";

// Where each stop's logo waits in the workspace (monitor, keyboard, files folder on the desk).
const SOURCES = [
  new THREE.Vector3(-1.6, 1.16, -0.42),   // 1 Install: the files folder
  new THREE.Vector3(-2.62, 1.88, -0.58),  // 2 Clone and run: the monitor
  new THREE.Vector3(-2.05, 1.18, 0.12),   // 3 Environment: the keyboard
  new THREE.Vector3(-2.36, 1.7, -0.6),    // 4 Server: the monitor
  new THREE.Vector3(-2.5, 1.84, -0.58),   // 5 Homeport: the monitor, centre
  new THREE.Vector3(-2.6, 1.64, -0.58),   // 6 Model: the monitor
  new THREE.Vector3(-1.9, 1.18, 0.02),    // 7 Context: the keyboard
  new THREE.Vector3(-2.44, 1.94, -0.58),  // 8 Launch: the monitor
  new THREE.Vector3(-1.5, 1.16, -0.56),   // 9 One job: the files folder
  new THREE.Vector3(-2.16, 1.18, 0.18),   // 10 Coding apps: the keyboard
];
const SLOT = (i) => new THREE.Vector3(TABLE.x, slabY(i) + 0.15, TABLE.z);
const ease = (x) => { const c = Math.min(1, Math.max(0, x)); return c * c * (3 - 2 * c); };

function faceMaterial() {
  return new THREE.MeshStandardMaterial({ color: 0x9ff5ea, emissive: 0x22d3ee, emissiveIntensity: 0.5, metalness: 0.15, roughness: 0.35 });
}
function sideMaterial() {
  return new THREE.MeshStandardMaterial({ color: 0x0e3a44, emissive: 0x0a2e38, emissiveIntensity: 0.3, metalness: 0.3, roughness: 0.5 });
}

/** A name tile: an extruded rounded slab with the brand's name on its face. A name, never a mark. */
function chipLogo(name) {
  const tex = new THREE.CanvasTexture(chipTile(name));
  tex.colorSpace = THREE.SRGBColorSpace;
  const face = new THREE.MeshStandardMaterial({ map: tex, emissive: 0x22d3ee, emissiveIntensity: 0.25, emissiveMap: tex, roughness: 0.4 });
  const side = sideMaterial();
  const m = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.44, 0.07), [side, side, side, side, face, side]);
  const edges = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry),
    new THREE.LineBasicMaterial({ color: 0x5fe3d6, transparent: true, opacity: 0.85 }));
  const g = new THREE.Group();
  g.add(m, edges);
  return g;
}

/** A mark extruded from its SVG file: cyan emissive face, darker side, centred on its own origin. */
async function markLogo(mark) {
  const text = await (await fetch(logoUrl(mark))).text();
  const data = new SVGLoader().parse(text);
  const shapes = data.paths.flatMap((p) => p.toShapes(true));
  if (!shapes.length) throw new Error(`no shapes in ${mark}`);
  const face = faceMaterial(), side = sideMaterial();
  const flip = new THREE.Group();
  flip.scale.y = -1; // SVG space is y-down; the scene is y-up
  for (const shape of shapes) {
    const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.05, bevelEnabled: true, bevelThickness: 0.01, bevelSize: 0.01, bevelSegments: 1, curveSegments: 8, steps: 1 });
    flip.add(new THREE.Mesh(geo, [face, side]));
  }
  const box = new THREE.Box3().setFromObject(flip);
  const size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  const centred = new THREE.Group();
  flip.position.set(-centre.x, -centre.y, -centre.z);
  centred.add(flip);
  const holder = new THREE.Group();
  holder.add(centred);
  holder.scale.setScalar(0.55 / Math.max(size.x, size.y));
  return holder;
}

async function buildLogo(stop) {
  const spec = stop.logo3d ?? "txt:" + stop.name;
  try {
    return spec.startsWith("txt:") ? chipLogo(spec.slice(4)) : await markLogo(spec);
  } catch (err) {
    console.warn(`Logo for "${stop.key}" fell back to a name tile.`, err);
    return chipLogo(stop.name);
  }
}

function setGlow(logo, k) {
  logo.traverse((o) => {
    if (!o.isMesh || !o.material) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (m.emissiveIntensity !== undefined) {
        if (m.userData.baseGlow === undefined) m.userData.baseGlow = m.emissiveIntensity;
        m.emissiveIntensity = m.userData.baseGlow * (0.4 + k);
      }
    }
  });
}

export async function buildFlights(scene) {
  const logos = await Promise.all(STEPS.map(buildLogo));
  logos.forEach((logo, i) => {
    logo.userData.restScale = logo.scale.x; // mark holders arrive pre-scaled to fit; chips are 1
    logo.position.copy(SOURCES[i]);
    scene.add(logo);
  });
  const beamGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
  const beam = holo(new THREE.Line(beamGeo, new THREE.LineBasicMaterial(additive(0.8))));
  beam.frustumCulled = false;
  beam.visible = false;
  scene.add(beam);
  const held = new THREE.Vector3(), from = new THREE.Vector3(), to = new THREE.Vector3();

  // A short cyan contrail behind a flicked logo: points are born at the logo,
  // drift down, and fade to black (additive blending makes black invisible).
  const TRAIL = 110, TRAIL_LIFE = 0.45;
  const tPos = new Float32Array(TRAIL * 3), tCol = new Float32Array(TRAIL * 3);
  const tVel = Array.from({ length: TRAIL }, () => new THREE.Vector3());
  const tLife = new Float32Array(TRAIL);
  for (let k = 0; k < TRAIL; k++) tPos[k * 3 + 1] = -10;
  const tGeo = new THREE.BufferGeometry();
  tGeo.setAttribute("position", new THREE.BufferAttribute(tPos, 3));
  tGeo.setAttribute("color", new THREE.BufferAttribute(tCol, 3));
  const trailPts = new THREE.Points(tGeo, new THREE.PointsMaterial({
    size: 0.06, vertexColors: true, transparent: true, opacity: 0.9,
    blending: THREE.AdditiveBlending, depthWrite: false,
  }));
  trailPts.frustumCulled = false;
  scene.add(trailPts);
  let tCursor = 0, lastNow = null;
  function emitTrail(p, n) {
    for (let j = 0; j < n; j++) {
      const k = tCursor; tCursor = (tCursor + 1) % TRAIL;
      tPos.set([p.x + (Math.random() - 0.5) * 0.09, p.y + (Math.random() - 0.5) * 0.09, p.z + (Math.random() - 0.5) * 0.09], k * 3);
      tVel[k].set((Math.random() - 0.5) * 0.3, -0.2 - Math.random() * 0.2, (Math.random() - 0.5) * 0.3);
      tLife[k] = TRAIL_LIFE;
    }
  }
  function stepTrail(dt) {
    if (dt <= 0) return;
    for (let k = 0; k < TRAIL; k++) {
      if (tLife[k] <= 0) continue;
      tLife[k] -= dt;
      tPos[k * 3] += tVel[k].x * dt; tPos[k * 3 + 1] += tVel[k].y * dt; tPos[k * 3 + 2] += tVel[k].z * dt;
      const f = Math.max(0, tLife[k] / TRAIL_LIFE);
      tCol.set([0.37 * f, 0.89 * f, 0.84 * f], k * 3);
      if (tLife[k] <= 0) tPos[k * 3 + 1] = -10;
    }
    tGeo.attributes.position.needsUpdate = true;
    tGeo.attributes.color.needsUpdate = true;
  }

  function rest(logo, i, snap, now) {
    if (i < snap.placed) { // landed: lying on its ring in the vortex
      logo.position.copy(SLOT(i));
      logo.position.y += Math.sin(now * 1.2 + i) * 0.008;
      logo.rotation.set(-Math.PI / 2 + 0.35, 0, 0);
      logo.scale.setScalar(logo.userData.restScale ?? 1);
      setGlow(logo, 0.35);
      return;
    }
    logo.position.copy(SOURCES[i]); // waiting in the workspace
    logo.position.y += Math.sin(now * 1.1 + i * 1.7) * 0.015;
    logo.rotation.set(0, Math.sin(now * 0.4 + i) * 0.12, 0);
    logo.scale.setScalar(logo.userData.restScale ?? 1);
    setGlow(logo, 0.1);
  }

  /** The active logo: lit at its source, drawn to the hand, turned, flicked into the vortex, landed. */
  function travel(logo, snap, hand, now) {
    const i = snap.stop, u = snap.u;
    held.copy(hand).add(new THREE.Vector3(0, 0.2, 0.06));
    const restScale = logo.userData.restScale ?? 1;
    if (snap.phase === "highlight" || snap.phase === "reach" || snap.phase === "pinch") {
      const lit = snap.phase === "highlight" ? ease(u) : 1;
      logo.position.copy(SOURCES[i]);
      logo.position.y += Math.sin(now * 2 + i) * 0.02;
      logo.rotation.set(0, 0, 0);
      logo.scale.setScalar(restScale * (1 + 0.16 * lit));
      setGlow(logo, 0.4 + 0.9 * lit);
      beam.visible = snap.phase !== "highlight";
      if (beam.visible) beamGeo.setFromPoints([hand, logo.position]);
      return;
    }
    if (snap.phase === "pull") {
      const p = ease(u);
      logo.position.copy(SOURCES[i]).lerp(held, p);
      logo.rotation.set(0, p * 0.6, 0);
      logo.scale.setScalar(restScale * (1.16 - 0.16 * p));
      setGlow(logo, 1.3);
      beam.visible = p < 1;
      if (beam.visible) beamGeo.setFromPoints([hand, logo.position]);
      return;
    }
    if (snap.phase === "turn") {
      const a = u * Math.PI * 0.9;
      logo.position.set(held.x + Math.sin(a) * 0.26, held.y + Math.sin(u * Math.PI) * 0.05, held.z + Math.cos(a) * 0.1 - 0.1);
      logo.rotation.set(0, a * 1.6, 0);
      setGlow(logo, 1.3);
      return;
    }
    if (snap.phase === "flick") {
      const a = Math.PI * 0.9;
      from.set(held.x + Math.sin(a) * 0.26, held.y, held.z + Math.cos(a) * 0.1 - 0.1);
      const p = ease(u);
      logo.position.copy(from).lerp(SLOT(i), p);
      logo.position.y += Math.sin(p * Math.PI) * 0.7;
      // One full barrel roll across the arc, back to flat exactly at the ring.
      logo.rotation.set((-Math.PI / 2 + 0.35) * p, a * 1.6 * (1 - p) + Math.sin(p * Math.PI) * 1.5, 0);
      setGlow(logo, 1.3 - 0.6 * p);
      emitTrail(logo.position, 3);
      return;
    }
    // land: a small settle bounce on the ring, then the timeline counts it placed
    logo.position.copy(SLOT(i));
    logo.position.y += Math.abs(Math.sin(u * Math.PI * 2)) * 0.045 * (1 - u);
    logo.rotation.set(-Math.PI / 2 + 0.35, 0, 0);
    setGlow(logo, 0.7 - 0.35 * u);
  }

  return {
    update(snap, hand, now) {
      beam.visible = false;
      stepTrail(lastNow === null ? 0 : Math.min(0.05, Math.max(0, now - lastNow)));
      lastNow = now;
      logos.forEach((logo, i) => { if (i !== snap.stop) rest(logo, i, snap, now); });
      if (logos[snap.stop]) travel(logos[snap.stop], snap, hand, now);
    },
  };
}
