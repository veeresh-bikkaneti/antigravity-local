// The armored hero, standing where the old person stood. Clip times follow the timeline and
// clips crossfade with eased weights; idle keeps breathing between stops.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import decoderJs from "three/addons/libs/draco/gltf/draco_wasm_wrapper.js?url";
import decoderWasm from "three/addons/libs/draco/gltf/draco_decoder.wasm?url";

const HEIGHT = 2.3, FACING = 1.0;
const LOAD_TIMEOUT_MS = 20000;
const ease = (x) => x * x * (3 - 2 * x);

/** One paused action per clip; we set their time and weight ourselves. */
function puppet(model, clips, fade) {
  const mixer = new THREE.AnimationMixer(model);
  const tracks = clips.map((clip) => {
    const action = mixer.clipAction(clip).setLoop(THREE.LoopOnce).play();
    action.clampWhenFinished = true;
    action.paused = true;
    return { name: clip.name, action, length: clip.duration, k: clip.name === "idle" ? 1 : 0 };
  });
  return function pose(snap, clock, dt) {
    let total = 0;
    for (const tr of tracks) {
      const target = tr.name === snap.clip ? 1 : 0;
      tr.k = dt > 0 ? Math.min(1, Math.max(0, tr.k + Math.sign(target - tr.k) * (dt / fade))) : target;
      total += ease(tr.k);
    }
    for (const tr of tracks) {
      tr.action.weight = ease(tr.k) / (total || 1);
      if (tr.name === "idle") tr.action.time = clock % tr.length;
      else if (tr.name === snap.clip) tr.action.time = Math.min(snap.clipU ?? 0, 0.999) * tr.length;
    }
    mixer.update(0);
  };
}

export function buildHero(world, { position, env, fallback, fade = 0.3 }) {
  const root = new THREE.Group();
  root.position.copy(position);
  root.rotation.y = FACING;
  world.add(root);
  fallback.person.visible = false;
  let pose = null, hand = null;
  const draco = new DRACOLoader().setDecoderPath({ js: decoderJs, wasm: decoderWasm });
  const loader = new GLTFLoader().setDRACOLoader(draco);
  const timeout = new Promise((_, fail) => setTimeout(() => fail(new Error("hero model timed out")), LOAD_TIMEOUT_MS));
  const loaded = Promise.race([loader.loadAsync("hero/hero.glb"), timeout])
    .then((gltf) => {
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        o.frustumCulled = false;
        o.material.envMap = env;
        o.material.envMapIntensity = 0.9;
        if (o.material.name === "cyan_glow") o.material.emissiveIntensity = 2;
      });
      const box = new THREE.Box3().setFromObject(gltf.scene);
      const k = HEIGHT / (box.max.y - box.min.y);
      gltf.scene.scale.setScalar(k);
      gltf.scene.position.y = -box.min.y * k;
      root.add(gltf.scene);
      pose = puppet(gltf.scene, gltf.animations, fade);
      hand = gltf.scene.getObjectByName("handR");
    })
    .catch((err) => { console.warn("Hero model unavailable; showing the stand-in.", err); fallback.person.visible = true; })
    .finally(() => draco.dispose());
  return {
    loaded,
    update(snap, clock, dt) { pose?.(snap, clock, dt); },
    handPosition(out) { return (hand ?? fallback.handR).getWorldPosition(out); },
  };
}
