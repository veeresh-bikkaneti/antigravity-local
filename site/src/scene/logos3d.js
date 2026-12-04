// One 3D logo per stop. SVG marks are extruded from the existing files in public/brand/;
// brands without a cleared logo file get a name chip.
import * as THREE from "three";
import { SVGLoader } from "three/addons/loaders/SVGLoader.js";
import { logoUrl } from "./logos.js";
import { iconSvg, isIcon } from "../stage-icons.js";

const DEPTH = 0.07, SIZE = 0.42;

function materials(cyan) {
  const face = new THREE.MeshStandardMaterial({ color: cyan, emissive: cyan, emissiveIntensity: 0.75, roughness: 0.4, metalness: 0.2 });
  const side = new THREE.MeshStandardMaterial({ color: cyan.clone().multiplyScalar(0.35), emissive: cyan, emissiveIntensity: 0.18, roughness: 0.6 });
  const plate = new THREE.MeshStandardMaterial({ color: 0x0f1f27, emissive: cyan, emissiveIntensity: 0.06, roughness: 0.7 });
  return { face, side, plate };
}
const extrude = (shapes, depth, bevel) => new THREE.ExtrudeGeometry(shapes, { depth, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 2, curveSegments: 8 });

/** A stroked line segment as a flat capsule, so it can be extruded like a filled shape. */
function capsule(a, b, r) {
  const angle = Math.atan2(b.y - a.y, b.x - a.x);
  const s = new THREE.Shape();
  s.absarc(a.x, a.y, r, angle + Math.PI / 2, angle + Math.PI * 1.5, false);
  s.absarc(b.x, b.y, r, angle - Math.PI / 2, angle + Math.PI / 2, false);
  return s;
}

/** Centre a group on its own origin and scale its widest side to `size`. SVG y runs down, so turn it over. */
function settle(inner, size) {
  inner.rotation.x = Math.PI;
  const box = new THREE.Box3().setFromObject(inner);
  const dim = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
  const k = size / Math.max(dim.x, dim.y);
  inner.scale.set(k, k, k);
  inner.position.copy(mid).multiplyScalar(-k);
  const outer = new THREE.Group();
  outer.add(inner);
  return outer;
}

async function fromSvg(mark, mats) {
  const loader = new SVGLoader();
  const data = isIcon(mark) ? loader.parse(iconSvg(mark)) : await loader.loadAsync(logoUrl(mark));
  const box = data.xml.viewBox.baseVal.width || 24;
  const unit = box / 24;
  const inner = new THREE.Group();
  for (const path of data.paths) {
    const style = path.userData.style;
    if (style.fill && style.fill !== "none") {
      const dark = new THREE.Color().setStyle(style.fill).getHSL({}).l < 0.1;
      const mesh = new THREE.Mesh(extrude(path.toShapes(), (dark ? 1.4 : 2.6) * unit, 0.25 * unit), dark ? [mats.plate, mats.plate] : [mats.face, mats.side]);
      if (!dark) mesh.position.z = -1.2 * unit;
      inner.add(mesh);
    }
    if (style.stroke && style.stroke !== "none") {
      const r = (style.strokeWidth || 1) / 2;
      const shapes = path.subPaths.flatMap((sub) => {
        const pts = sub.getPoints(8);
        return pts.slice(1).flatMap((p, i) => (p.distanceTo(pts[i]) > 0.01 ? [capsule(pts[i], p, r)] : []));
      });
      if (!shapes.length) continue;
      const mesh = new THREE.Mesh(extrude(shapes, 2.6 * unit, 0.15 * unit), [mats.face, mats.side]);
      mesh.position.z = -1.2 * unit;
      inner.add(mesh);
    }
  }
  // SVG text (the "16K") is not a path, so it is drawn on a thin card in front.
  for (const text of data.xml.querySelectorAll("text")) {
    const card = label(text.textContent, 12 * unit, 8 * unit);
    card.rotation.x = Math.PI;
    card.position.set(12 * unit, 12 * unit, -2 * unit);
    inner.add(card);
  }
  return settle(inner, SIZE);
}

function label(text, width, height) {
  const cv = document.createElement("canvas");
  cv.width = 512; cv.height = Math.round((512 * height) / width);
  const c = cv.getContext("2d");
  let px = cv.height * 0.8;
  do { c.font = `700 ${px--}px 'IBM Plex Mono', monospace`; } while (c.measureText(text).width > cv.width * 0.86 && px > 10);
  c.fillStyle = "#eafffb"; c.textAlign = "center"; c.textBaseline = "middle";
  c.fillText(text, cv.width / 2, cv.height / 2);
  const map = new THREE.CanvasTexture(cv);
  map.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Mesh(new THREE.PlaneGeometry(width, height), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false }));
}

function chip(text, mats) {
  const w = Math.max(0.46, 0.18 + text.length * 0.052), h = 0.29, r = 0.08;
  const s = new THREE.Shape();
  s.moveTo(-w / 2 + r, -h / 2);
  s.lineTo(w / 2 - r, -h / 2); s.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
  s.lineTo(w / 2, h / 2 - r); s.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2);
  s.lineTo(-w / 2 + r, h / 2); s.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r);
  s.lineTo(-w / 2, -h / 2 + r); s.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
  const g = new THREE.Group();
  const tile = new THREE.Mesh(extrude(s, DEPTH, 0.012), [mats.plate, mats.side]);
  tile.position.z = -DEPTH / 2;
  const front = label(text, w * 0.94, h * 0.8);
  front.position.z = DEPTH / 2 + 0.016;
  g.add(tile, front);
  return g;
}

export async function buildLogo(mark, cyan) {
  const mats = materials(cyan);
  const logo = await shape(mark, mats);
  logo.userData.glow = (level) => { mats.face.emissiveIntensity = level; mats.side.emissiveIntensity = level * 0.25; };
  return logo;
}

async function shape(mark, mats) {
  if (mark.startsWith("txt:")) return chip(mark.slice(4), mats);
  try { return await fromSvg(mark, mats); } catch (err) { console.warn(`Logo ${mark} unavailable; showing its name.`, err); return chip(mark, mats); }
}
