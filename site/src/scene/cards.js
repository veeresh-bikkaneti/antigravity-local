// The ten stop cards in two curved rows above the bench, and the beam that pulls one down.
import * as THREE from "three";
import { additive, holo, slabY, TABLE } from "./bench.js";

const CENTRE = new THREE.Vector3(0.6, 0, -0.3), RADIUS = 2.9;
const home = (i) => {
  const row = i < 5 ? 0 : 1, a = (row ? -0.95 : -1.25) + (2.5 * (i % 5)) / 4;
  return new THREE.Vector3(CENTRE.x + RADIUS * Math.sin(a), row ? 2.95 : 3.65, CENTRE.z - RADIUS * Math.cos(a));
};
const ease = (x) => { const c = Math.min(1, Math.max(0, x)); return c * c * (3 - 2 * c); };

export function buildCards(scene, faces) {
  const homes = faces.map((_, i) => home(i));
  const cards = faces.map((face) => {
    const map = new THREE.CanvasTexture(face);
    map.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(1.35, 0.54), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false }));
    scene.add(m);
    return m;
  });
  const beamGeo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
  const beam = holo(new THREE.Line(beamGeo, new THREE.LineBasicMaterial(additive(0.8))));
  beam.frustumCulled = false;
  scene.add(beam);
  const held = new THREE.Vector3(), target = new THREE.Vector3(), lift = new THREE.Vector3(0, 0.2, 0.1);

  function rest(card, i, snap, camera, now) {
    card.visible = i >= snap.placed;
    card.quaternion.copy(camera.quaternion);
    card.position.copy(homes[i]);
    card.position.y += Math.sin(now * 1.3 + i) * 0.04;
    card.scale.setScalar(1);
    card.material.opacity = i === snap.placed && snap.stop < 0 ? 1 : 0.66;
  }
  /** The chosen card: lights up, comes down to the hand, then gets flicked onto the stack. */
  function travel(card, snap, hand) {
    const t = snap.t;
    held.copy(hand).add(lift);
    card.material.opacity = 1;
    if (t < 0.68) {
      const pulled = ease((t - 0.3) / 0.25), lit = ease(t / 0.08);
      card.position.copy(homes[snap.stop]).lerp(held, pulled);
      card.scale.setScalar((1 + 0.18 * lit * (1 - pulled)) * (1 - 0.6 * pulled));
      beam.visible = t > 0.16 && pulled < 1;
      beamGeo.setFromPoints([hand, card.position]);
      return;
    }
    const p = ease((t - 0.68) / 0.22);
    target.set(TABLE.x, slabY(snap.stop) + 0.25, TABLE.z);
    card.position.copy(held).lerp(target, p);
    card.position.y += Math.sin(p * Math.PI) * 0.7;
    card.scale.setScalar(0.4 - 0.2 * p);
    card.material.opacity = 1 - ease((p - 0.6) / 0.4);
  }

  return {
    update(snap, hand, camera, now) {
      beam.visible = false;
      cards.forEach((card, i) => rest(card, i, snap, camera, now));
      if (cards[snap.stop]) travel(cards[snap.stop], snap, hand);
    },
  };
}
