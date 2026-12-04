// The armored hero: loads the Blender .glb and poses it from the timeline. Each clip's time is set
// by hand, and we crossfade between clips, so pausing and jumping never leave him mid-twitch.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
// The glTF build of the decoder, straight from node_modules; Vite copies both files into the site.
import decoderJs from "three/addons/libs/draco/gltf/draco_wasm_wrapper.js?url";
import decoderWasm from "three/addons/libs/draco/gltf/draco_decoder.wasm?url";

const PLACE = new THREE.Vector3(-0.35, 0, -0.7), SIZE = 1.45;
const LOAD_TIMEOUT_MS = 20000;

function standIn() { // a plain figure, so the bench never looks abandoned if the model cannot load
  const g = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ color: 0x8f161d, metalness: 0.5, roughness: 0.4 });
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.26, 0.9, 6, 20), mat);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 18), mat);
  body.position.y = 0.95; head.position.y = 1.8;
  g.add(body, head);
  return g;
}

function dress(model, env, glows) {
  model.traverse((o) => {
    if (!o.isMesh) return;
    o.frustumCulled = false;
    o.material.envMap = env;
    o.material.envMapIntensity = 0.65;
    if (o.material.name === "cyan_glow") { o.material.emissiveIntensity = 1.5; o.userData.holo = true; glows.push(o.material); }
  });
}

/** One paused action per clip; we set their time and weight ourselves. */
function puppet(gltf) {
  const mixer = new THREE.AnimationMixer(gltf.scene);
  const actions = new Map(), weights = new Map();
  for (const clip of gltf.animations) {
    const action = mixer.clipAction(clip).setLoop(THREE.LoopOnce).play();
    action.clampWhenFinished = true;
    action.paused = true;
    actions.set(clip.name, action);
    weights.set(clip.name, clip.name === "idle" ? 1 : 0);
  }
  return function pose(snap, now, dt) {
    const blend = dt > 0 ? Math.min(1, dt * 12) : 1; // dt of 0 means "snap": no crossfade
    let total = 0;
    for (const name of actions.keys()) {
      const w = weights.get(name) + ((name === snap.clip ? 1 : 0) - weights.get(name)) * blend;
      weights.set(name, w);
      total += w;
    }
    for (const [name, action] of actions) {
      action.weight = weights.get(name) / (total || 1);
      if (name !== snap.clip) continue;
      const length = action.getClip().duration;
      action.time = snap.clipU === null ? now % length : Math.min(snap.clipU, 0.999) * length;
    }
    mixer.update(0);
  };
}

export function buildHero(scene, env, onReady) {
  const root = new THREE.Group();
  root.position.copy(PLACE);
  root.scale.setScalar(SIZE);
  root.rotation.y = -0.1;
  scene.add(root);
  let pose = null, hand = null, hop = 0;
  const glows = [];

  const draco = new DRACOLoader().setDecoderPath({ js: decoderJs, wasm: decoderWasm });
  const loader = new GLTFLoader().setDRACOLoader(draco);
  const timeout = new Promise((_, fail) => setTimeout(() => fail(new Error("hero model timed out")), LOAD_TIMEOUT_MS));
  Promise.race([loader.loadAsync("hero/hero.glb"), timeout])
    .then((gltf) => {
      dress(gltf.scene, env, glows);
      root.add(gltf.scene);
      pose = puppet(gltf);
      hand = gltf.scene.getObjectByName("handR");
    })
    .catch((err) => { console.warn("Hero model unavailable; showing a stand-in.", err); root.add(standIn()); })
    .finally(() => { draco.dispose(); onReady(); });

  return {
    celebrate() { hop = 0.55; }, // one victory hop when the last layer lands
    update(snap, now, dt) {
      pose?.(snap, now, dt);
      // He hovers, the way the films' suit does: a slow bob and sway on the
      // root, so the posed clips ride on top of it. The reactor and eyes
      // (the cyan_glow material) breathe, and flare while he celebrates.
      let lift = Math.sin(now * 1.5) * 0.035;
      if (hop > 0) {
        hop = Math.max(0, hop - dt);
        lift += Math.sin((1 - hop / 0.55) * Math.PI) * 0.17;
      }
      root.position.y = PLACE.y + lift;
      root.rotation.z = Math.sin(now * 0.9) * 0.012;
      const pulse = 1.5 + Math.sin(now * 2.6) * 0.45 + (hop > 0 ? 1.1 : 0);
      for (const m of glows) m.emissiveIntensity = pulse;
    },
    handPosition(out) { return hand ? hand.getWorldPosition(out) : out.set(0.3, 1.9, -0.2); },
  };
}
