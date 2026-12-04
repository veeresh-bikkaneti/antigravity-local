// The renderer and the lights. One plain render per frame: no bloom and no
// second pass (the #112 selective bloom rendered the scene twice every frame
// and swapped materials to do it, which is why the animation stuttered).
// Hologram parts glow through emissive materials instead. The pixel ratio is
// capped at 1.25, and the renderer is sized to the pane it sits in.
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { ROOM } from "./bench.js";

export const PIXEL_RATIO_CAP = 1.25;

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
  const camera = new THREE.PerspectiveCamera(46, 1, 0.1, 100);
  return {
    renderer, scene, env, camera,
    setSize(w, h) {
      const ratio = Math.min(devicePixelRatio || 1, PIXEL_RATIO_CAP);
      renderer.setPixelRatio(ratio);
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    },
    render() { renderer.render(scene, camera); },
  };
}
