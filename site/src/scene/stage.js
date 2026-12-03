// The renderer, the lights, and a bloom pass that only the hologram parts get to join.
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { ROOM } from "./bench.js";

const MIX = {
  uniforms: { tDiffuse: { value: null }, glow: { value: null } },
  vertexShader: "varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: "uniform sampler2D tDiffuse; uniform sampler2D glow; varying vec2 vUv; void main() { gl_FragColor = texture2D(tDiffuse, vUv) + texture2D(glow, vUv); }",
};

/** Bloom for hologram parts only: black out everything else, blur what is left, add it back. */
export function selectiveBloom(renderer, scene, camera) {
  const glow = new EffectComposer(renderer);
  glow.renderToScreen = false;
  glow.addPass(new RenderPass(scene, camera));
  glow.addPass(new UnrealBloomPass(new THREE.Vector2(512, 512), 0.6, 0.4, 0.1));
  const final = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 }));
  final.addPass(new RenderPass(scene, camera));
  const mix = new ShaderPass(MIX);
  final.addPass(mix);
  final.addPass(new OutputPass());
  const dark = new THREE.MeshBasicMaterial({ color: 0x000000 });

  function glowPass() {
    const sky = scene.background, fog = scene.fog, swapped = [];
    scene.background = null; scene.fog = null;
    scene.traverse((o) => {
      if (!o.material || o.userData.holo) return;
      swapped.push([o, o.material, o.visible]);
      if (o.isMesh) o.material = dark;
      else o.visible = false;
    });
    glow.render();
    for (const [o, material, visible] of swapped) { o.material = material; o.visible = visible; }
    scene.background = sky; scene.fog = fog;
  }
  return {
    setSize(w, h, ratio) { for (const c of [glow, final]) { c.setPixelRatio(ratio); c.setSize(w, h); } },
    render() {
      glowPass();
      mix.uniforms.glow.value = glow.readBuffer.texture;
      final.render();
    },
  };
}

export function buildStage(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.toneMapping = THREE.NeutralToneMapping;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(ROOM);
  scene.fog = new THREE.Fog(ROOM, 22, 46);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(new RoomEnvironment(), 0.04).texture; // reflections for the suit only
  pmrem.dispose();
  const light = (l, x, y, z) => { l.position.set(x, y, z); scene.add(l); };
  light(new THREE.HemisphereLight(0xdff2ff, 0x26333c, 1.1), 0, 5, 0);
  light(new THREE.DirectionalLight(0xfff1e2, 2.2), -2, 3.5, 5); // front key on the hero
  light(new THREE.DirectionalLight(0x5fe3d6, 1.2), -2, 3, -5);
  light(new THREE.PointLight(0x5fe3d6, 5, 8), 1.35, 1.6, 0.3);
  return { renderer, scene, env, camera: new THREE.PerspectiveCamera(48, 1, 0.1, 100) };
}
