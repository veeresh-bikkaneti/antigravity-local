// The room, the hologram workbench, the stack that grows on it, and the sparks of a landing.
import * as THREE from "three";
import { GLOW, INK } from "./logos.js";

export const ROOM = 0x34495a; // a lighter blue-gray than the mockup
export const TABLE = new THREE.Vector3(1.35, 0.95, 0.3);
const TOP = TABLE.y + 0.04, SLAB_H = 0.2, GAP = 0.04, WIDE = 1.35, SPARKS = 60;
export const slabY = (i) => TOP + 0.02 + SLAB_H / 2 + i * (SLAB_H + GAP);
export const slabEdge = (i, out) => out.set(TABLE.x + WIDE / 2 + 0.05, slabY(i), TABLE.z + WIDE / 2);

/** Marks an object as hologram: only these bleed light in the bloom pass. */
export const holo = (obj) => { obj.userData.holo = true; return obj; };
export const additive = (opacity, color = GLOW) => ({ color, opacity, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false });

function table(scene) {
  const add = (geo, mat, y) => { const m = new THREE.Mesh(geo, mat); m.position.set(TABLE.x, y, TABLE.z); scene.add(m); return m; };
  const metal = (color) => new THREE.MeshStandardMaterial({ color, metalness: 0.6, roughness: 0.4 });
  const flat = (geo, opacity, lift) => {
    const m = holo(add(geo, new THREE.MeshBasicMaterial({ ...additive(opacity), side: THREE.DoubleSide }), TOP + lift));
    m.rotation.x = -Math.PI / 2;
    return m;
  };
  const grid = new THREE.GridHelper(16, 32, GLOW, GLOW);
  Object.assign(grid.material, { transparent: true, opacity: 0.14 });
  scene.add(grid);
  add(new THREE.CylinderGeometry(0.5, 0.75, TABLE.y, 32), metal(0x2a363f), TABLE.y / 2);
  add(new THREE.CylinderGeometry(1.6, 1.55, 0.08, 64), metal(0x33434e), TABLE.y);
  return {
    disc: flat(new THREE.CircleGeometry(1.5, 64), 0.1, 0.002),
    arc: flat(new THREE.RingGeometry(1.18, 1.24, 64, 1, 0, Math.PI * 1.3), 0.6, 0.006),
  };
}

function slab(scene, tile) {
  const g = new THREE.Group();
  const geo = new THREE.BoxGeometry(WIDE, SLAB_H, WIDE);
  const face = new THREE.CanvasTexture(tile);
  face.colorSpace = THREE.SRGBColorSpace;
  const decal = new THREE.Mesh(new THREE.PlaneGeometry(SLAB_H * 0.95, SLAB_H * 0.95), new THREE.MeshBasicMaterial({ map: face, transparent: true }));
  decal.position.set(-WIDE / 2 + 0.16, 0, WIDE / 2 + 0.003);
  g.add(holo(new THREE.Mesh(geo, new THREE.MeshBasicMaterial(additive(0.13)))),
    holo(new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: INK, transparent: true, opacity: 0.9 }))),
    decal);
  scene.add(g);
  return g;
}

function sparkBurst(scene) {
  const at = new Float32Array(SPARKS * 3), speed = Array.from({ length: SPARKS }, () => new THREE.Vector3());
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(at, 3));
  const points = holo(new THREE.Points(geo, new THREE.PointsMaterial({ ...additive(0.9), size: 0.05 })));
  points.visible = false;
  points.frustumCulled = false;
  scene.add(points);
  let age = 0;
  return {
    start(y) {
      for (let k = 0; k < SPARKS; k++) {
        at.set([TABLE.x + (Math.random() - 0.5) * 1.4, y, TABLE.z + (Math.random() - 0.5) * 1.4], k * 3);
        speed[k].set((Math.random() - 0.5) * 1.8, Math.random() * 3, (Math.random() - 0.5) * 1.8);
      }
      age = 0; points.visible = true;
    },
    update(dt) {
      if (!points.visible) return;
      age += dt;
      for (let k = 0; k < SPARKS; k++) {
        at[k * 3] += speed[k].x * dt; at[k * 3 + 1] += speed[k].y * dt; at[k * 3 + 2] += speed[k].z * dt;
        speed[k].y -= 10 * dt;
      }
      geo.attributes.position.needsUpdate = true;
      points.material.opacity = Math.max(0, 0.9 - age * 1.6);
      points.visible = age < 0.6;
    },
  };
}

export function buildBench(scene, tiles) {
  const { disc, arc } = table(scene);
  const slabs = tiles.map((tile) => slab(scene, tile));
  const sparks = sparkBurst(scene);
  return {
    burst(i) { sparks.start(slabY(i)); },
    update(snap, now, dt) {
      disc.material.opacity = 0.08 + Math.sin(now * 2) * 0.02;
      arc.rotation.z = now * 0.5;
      // The new layer starts to form halfway through the flick.
      let forming = 0;
      if (snap.phase === "land") forming = 0.5 + snap.u / 2;
      else if (snap.phase === "flick") forming = snap.u - 0.5;
      slabs.forEach((g, i) => {
        const arriving = i === snap.stop && forming > 0;
        const q = arriving ? Math.min(1, forming) : 1;
        g.visible = i < snap.placed || arriving;
        g.position.set(TABLE.x, slabY(i) + (1 - q) * 0.45, TABLE.z);
        g.scale.set(0.2 + 0.8 * q, 1, 0.2 + 0.8 * q);
      });
      sparks.update(dt);
    },
  };
}
