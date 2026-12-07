// Plays assets/island/island.glb on the Homeport page. The shell calls playIsland.
// Bundled to agl/ui/homeport_web/scene/island-view.js so the page has no bare imports.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const MODEL = "models/island.glb";

function motionOff() {
  const mode = document.documentElement.getAttribute("data-motion");
  if (mode === "off") return true;
  if (mode === "on") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function playIsland(canvas) {
  if (!(canvas instanceof HTMLCanvasElement)) return;
  if (canvas.dataset.islandReady === "yes") return;
  canvas.dataset.islandReady = "yes";

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xd3e5de);
  const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 200);
  const hemi = new THREE.HemisphereLight(0xfff6e4, 0x46958a, 1.1);
  const sun = new THREE.DirectionalLight(0xfff1d0, 2.2);
  sun.position.set(4, 8, 6);
  scene.add(hemi, sun);

  const clock = new THREE.Clock();
  let mixer = null;
  let alive = true;

  function fit() {
    const w = canvas.clientWidth || 720;
    const h = canvas.clientHeight || 360;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(1, h);
    camera.updateProjectionMatrix();
  }

  function frame(root) {
    const box = new THREE.Box3().setFromObject(root);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(size.x, size.y, size.z, 0.1) * 0.7;
    camera.position.set(center.x + radius * 0.2, center.y + radius * 0.45, center.z + radius * 2.2);
    camera.lookAt(center);
    camera.near = Math.max(0.01, radius / 80);
    camera.far = radius * 30;
    camera.updateProjectionMatrix();
  }

  function draw() {
    if (!alive) return;
    if (mixer && !motionOff()) mixer.update(clock.getDelta());
    renderer.render(scene, camera);
    if (!motionOff()) requestAnimationFrame(draw);
  }

  new ResizeObserver(fit).observe(canvas);
  fit();
  const loader = new GLTFLoader();
  loader.load(MODEL, (gltf) => {
    const root = gltf.scene;
    scene.add(root);
    frame(root);
    const clip = gltf.animations && gltf.animations[0];
    if (clip) {
      mixer = new THREE.AnimationMixer(root);
      mixer.clipAction(clip).play();
      if (motionOff()) mixer.setTime(0);
    }
    draw();
  });
}
