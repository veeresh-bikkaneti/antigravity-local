// The vortex hologram workbench: rings round a dashed axis, the stack platform, the desk
// and the cloud that is never used. The stand-in person shows only if the hero cannot load.
import * as THREE from "three";

export const FLOOR = -1.5;
export const CORE = new THREE.Vector3(0.75, -1.15, -0.2);
export const LAYER_H = 0.5;
export const slot = (i) => new THREE.Vector3(CORE.x, CORE.y + i * LAYER_H, CORE.z);
export const PERSON_POS = new THREE.Vector3(-1.35, FLOOR, 0.95);
const CLOUD_POS = new THREE.Vector3(2.7, 2.9, -1.7);
/** Where each stop's logo appears in the workspace, in stop order. */
export const SOURCES = [
  [-1.6, -0.2, -0.45], [-2.78, 0.62, -0.62], [-2.05, -0.22, 0.14], [-2.46, 0.66, -0.66], [-2.2, 0.62, -0.74],
  [-2.76, 0.28, -0.58], [-2.44, 0.26, -0.64], [-1.72, -0.22, 0.04], [-1.22, -0.2, -0.62], [-2.14, 0.24, -0.7],
].map((p) => new THREE.Vector3(...p));
export const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export function buildWorld(world, count) {
  const colors = { line: new THREE.Color(), signal: new THREE.Color(), flag: new THREE.Color() };
  const readColors = () => {
    colors.line.set(cssVar("--line"));
    colors.signal.set(cssVar("--signal"));
    colors.flag.set(cssVar("--flag"));

  };
  readColors();


  // --- themed materials: linework follows the site's CSS vars, light and dark.
  const lineMats = [], signalMats = [], flagMats = [];
  const reg = (list, mat, base) => { mat.userData.base = base ?? mat.opacity; list.push(mat); return mat; };
  const wire = (geo, opacity = 0.9) => new THREE.LineSegments(new THREE.EdgesGeometry(geo), reg(lineMats, new THREE.LineBasicMaterial({ transparent: true, opacity }), opacity));
  const fill = (geo, opacity = 0.16) => new THREE.Mesh(geo, reg(lineMats, new THREE.MeshBasicMaterial({ transparent: true, opacity, depthWrite: false }), opacity));
  const fillSignal = (geo, opacity = 0.85) => new THREE.Mesh(geo, reg(signalMats, new THREE.MeshBasicMaterial({ transparent: true, opacity, depthWrite: false }), opacity));
  const at = (obj, x, y, z) => { obj.position.set(x, y, z); return obj; };

  // --- code on a screen: dark terminal, bars of code in the site's colours.
  function codeTexture(lines) {
    const c = document.createElement("canvas");
    c.width = 512; c.height = 320;
    const x = c.getContext("2d");
    x.fillStyle = "#101820"; x.fillRect(0, 0, 512, 320);
    x.fillStyle = "rgba(255,255,255,.08)"; x.fillRect(0, 0, 512, 26);
    ["#ff5f57", "#febc2e", "#28c840"].forEach((col, i) => { x.fillStyle = col; x.beginPath(); x.arc(16 + i * 20, 13, 5, 0, 7); x.fill(); });
    const cols = ["#ee6a5c", "#e4ddcf", "#a8281e", "#d9d2c2", "#ee6a5c", "#b4ad9c"];
    lines.forEach((n, i) => {
      const y = 44 + i * 24;
      x.fillStyle = cols[i % cols.length];
      const len = 40 + ((i * 67 + n * 31) % 150);
      x.fillRect(14 + (i % 3) * 16, y, len, 9);
      if (i % 2) { x.fillStyle = cols[(i + 2) % cols.length]; x.fillRect(30 + len, y, 50, 9); }
    });
    return new THREE.CanvasTexture(c);
  }

  // --- nameplate: the piece's name on its front, so stacked layers never
  // cover each other's names. Redrawn when the colour scheme changes.
  const plates = [];
  function drawPlate(cv, text) {
    const x = cv.getContext("2d");
    x.clearRect(0, 0, cv.width, cv.height);
    x.fillStyle = cssVar("--panel") || "rgba(236,230,216,0.92)";
    x.strokeStyle = cssVar("--signal") || "#a8281e";
    x.lineWidth = 4;
    const r = 26;
    x.beginPath();
    x.roundRect(6, 14, cv.width - 12, cv.height - 28, r);
    x.fill(); x.stroke();
    x.font = "700 52px 'Atkinson Hyperlegible Next', system-ui, sans-serif";
    x.textAlign = "center"; x.textBaseline = "middle";
    x.fillStyle = cssVar("--signal") || "#a8281e";
    x.fillText(text, cv.width / 2, cv.height / 2 + 2);
  }
  function makePlate(text) {
    const cv = document.createElement("canvas");
    cv.width = 1024; cv.height = 112;
    drawPlate(cv, text);
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
    sp.scale.set(1.6, 0.175, 1);
    plates.push({ cv, text, tex });
    return sp;
  }
  function redrawPlates() { for (const p of plates) { drawPlate(p.cv, p.text); p.tex.needsUpdate = true; } }

  // --- floor + the bench the stack grows on
  const floor = new THREE.GridHelper(11, 11, 0xffffff, 0xffffff);
  floor.position.y = FLOOR;
  floor.material.transparent = true;
  floor.material.opacity = 0.22;
  world.add(floor);
  const benchDisc = at(fill(new THREE.CylinderGeometry(1.5, 1.5, 0.08, 48), 0.08), CORE.x, FLOOR + 0.06, CORE.z);
  const benchEdge = at(wire(new THREE.CylinderGeometry(1.5, 1.5, 0.08, 48), 0.5), CORE.x, FLOOR + 0.06, CORE.z);
  world.add(benchDisc, benchEdge);
  const pedestal = at(fillSignal(new THREE.CylinderGeometry(0.95, 1.05, 0.12, 36), 0.18), CORE.x, FLOOR + 0.16, CORE.z);
  world.add(pedestal);
  const guidePts = [new THREE.Vector3(CORE.x, FLOOR + 0.4, CORE.z - 0.95), new THREE.Vector3(CORE.x, CORE.y + (count - 1) * LAYER_H + 0.55, CORE.z - 0.95)];
  const guideLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(guidePts), reg(lineMats, new THREE.LineDashedMaterial({ dashSize: 0.14, gapSize: 0.1, transparent: true, opacity: 0.6 }), 0.6));
  guideLine.computeLineDistances();
  world.add(guideLine);

  // --- the developer workspace: desk, monitor with code, keyboard, mug, PC tower
  const workspace = new THREE.Group();
  world.add(workspace);
  const deskTop = at(fill(new THREE.BoxGeometry(2.6, 0.08, 1.2), 0.12), -2.3, -0.5, -0.6);
  const deskEdge = at(wire(new THREE.BoxGeometry(2.6, 0.08, 1.2), 0.7), -2.3, -0.5, -0.6);
  workspace.add(deskTop, deskEdge);
  for (const [lx, lz] of [[-3.5, -1.1], [-3.5, -0.1], [-1.1, -1.1], [-1.1, -0.1]]) {
    workspace.add(at(wire(new THREE.BoxGeometry(0.08, 1.0, 0.08), 0.7), lx, -1.0, lz));
  }
  // monitor: stand, frame, and a screen full of code
  const monitor = new THREE.Group();
  monitor.position.set(-2.5, -0.46, -0.85);
  monitor.rotation.y = 0.35;
  workspace.add(monitor);
  monitor.add(at(wire(new THREE.BoxGeometry(0.34, 0.3, 0.06), 0.8), 0, 0.15, -0.05));
  monitor.add(at(fill(new THREE.BoxGeometry(1.42, 0.92, 0.06), 0.2), 0, 0.78, 0));
  monitor.add(at(wire(new THREE.BoxGeometry(1.42, 0.92, 0.06), 0.9), 0, 0.78, 0));
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 0.8), new THREE.MeshBasicMaterial({ map: codeTexture([3, 5, 2, 6, 4, 3, 5, 2, 4, 6, 3]) }));
  screen.position.set(0, 0.78, 0.035);
  monitor.add(screen);
  // keyboard: base plus a grid of real keys, in front of the monitor
  const keyboard = new THREE.Group();
  keyboard.position.set(-2.0, -0.44, 0.05);
  keyboard.rotation.y = 0.3;
  keyboard.rotation.x = -0.06;
  workspace.add(keyboard);
  keyboard.add(at(fill(new THREE.BoxGeometry(0.98, 0.05, 0.36), 0.2), 0, 0, 0));
  keyboard.add(at(wire(new THREE.BoxGeometry(0.98, 0.05, 0.36), 0.8), 0, 0, 0));
  for (let kr = 0; kr < 3; kr++) for (let kc = 0; kc < 11; kc++) {
    keyboard.add(at(wire(new THREE.BoxGeometry(0.07, 0.03, 0.07), 0.6), -0.42 + kc * 0.084, 0.035, -0.11 + kr * 0.1));
  }
  keyboard.add(at(wire(new THREE.BoxGeometry(0.4, 0.03, 0.07), 0.6), 0, 0.035, 0.12));
  // mouse, mug, a folder of files, PC tower with a glowing strip
  const mouse = at(fill(new THREE.SphereGeometry(0.075, 12, 10), 0.25), -1.45, -0.44, 0.1);
  mouse.scale.set(1, 0.55, 1.35);
  workspace.add(mouse);
  const mug = at(fillSignal(new THREE.CylinderGeometry(0.07, 0.06, 0.14, 14), 0.85), -3.15, -0.39, -0.15);
  workspace.add(mug);
  const folder = at(fill(new THREE.BoxGeometry(0.46, 0.05, 0.34), 0.25), -1.6, -0.44, -0.55);
  folder.rotation.y = -0.3;
  workspace.add(folder, at(wire(new THREE.BoxGeometry(0.46, 0.05, 0.34), 0.8), -1.6, -0.44, -0.55));
  const tower = new THREE.Group();
  tower.position.set(-3.35, -1.04, -0.7);
  workspace.add(tower);
  tower.add(at(fill(new THREE.BoxGeometry(0.42, 0.92, 0.85), 0.2), 0, 0, 0));
  tower.add(at(wire(new THREE.BoxGeometry(0.42, 0.92, 0.85), 0.9), 0, 0, 0));
  tower.add(at(fillSignal(new THREE.BoxGeometry(0.03, 0.8, 0.06), 0.9), 0.22, 0, 0.18));

  // --- the cloud: dashed and disconnected on purpose
  const cloud = new THREE.Group();
  cloud.position.copy(CLOUD_POS);
  world.add(cloud);
  const cloudPts = [];
  for (let a = 0; a <= 64; a++) { const t = (a / 64) * Math.PI * 2; cloudPts.push(new THREE.Vector3(Math.cos(t) * 0.62, Math.sin(t) * 0.42, 0)); }
  const cloudRing = new THREE.Line(new THREE.BufferGeometry().setFromPoints(cloudPts), reg(flagMats, new THREE.LineDashedMaterial({ dashSize: 0.12, gapSize: 0.09, transparent: true, opacity: 0.85 }), 0.85));
  cloudRing.computeLineDistances();
  cloud.add(cloudRing);
  cloud.add(at(wire(new THREE.SphereGeometry(0.3, 10, 8), 0.35), 0, 0, 0));

  // --- the man from the photo: short brown hair, big eyes, warm smile, blue
  // polo with a small white chest badge, blue jeans, blue sneakers. One hand
  // presents the stack; the other rests on his hip. Flat colours, like the
  // rest of the drawing - the polo blue is the one object colour, so he reads
  // as the man, not as another wireframe.
  const matSkin = new THREE.MeshBasicMaterial({ color: 0xe8b48c });
  const matHair = new THREE.MeshBasicMaterial({ color: 0x6e452a });
  const matPolo = new THREE.MeshBasicMaterial({ color: 0x2f6fb2 });
  const matPoloDark = new THREE.MeshBasicMaterial({ color: 0x25598f });
  const matJeans = new THREE.MeshBasicMaterial({ color: 0x4e6f8e });
  const matJeansDark = new THREE.MeshBasicMaterial({ color: 0x3f5d78 });
  const matShoe = new THREE.MeshBasicMaterial({ color: 0x2f6fb2 });
  const matWhite = new THREE.MeshBasicMaterial({ color: 0xf4efe3 });
  const matDark = new THREE.MeshBasicMaterial({ color: 0x2b211c });
  const matCheek = new THREE.MeshBasicMaterial({ color: 0xf5a183, transparent: true, opacity: 0.55 });
  const person = new THREE.Group();
  person.position.copy(PERSON_POS);
  person.rotation.y = 1.25; // facing the stack, open to the camera
  world.add(person);
  const part = (parent, geo, mat, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); parent.add(m); return m; };
  const limb = (r, len, mat) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.86, len, 12), mat); m.position.y = -len / 2; const g = new THREE.Group(); g.add(m); return g; };
  for (const x of [-0.13, 0.13]) {
    part(person, new THREE.CylinderGeometry(0.088, 0.08, 0.86, 12), matJeans, x, 0.55, 0);
    part(person, new THREE.CylinderGeometry(0.086, 0.086, 0.09, 12), matJeansDark, x, 0.155, 0);
    const shoe = new THREE.Group();
    shoe.position.set(x, 0, 0.03);
    person.add(shoe);
    part(shoe, new THREE.BoxGeometry(0.19, 0.055, 0.36), matWhite, 0, 0.028, 0.03);
    part(shoe, new THREE.BoxGeometry(0.18, 0.1, 0.3), matShoe, 0, 0.1, 0);
    const toe = part(shoe, new THREE.SphereGeometry(0.088, 12, 10), matShoe, 0, 0.085, 0.15);
    toe.scale.set(1, 0.72, 1);
  }
  part(person, new THREE.CylinderGeometry(0.285, 0.27, 0.24, 16), matJeans, 0, 1.02, 0).scale.z = 0.82;
  const torso = part(person, new THREE.CylinderGeometry(0.27, 0.315, 0.68, 18), matPolo, 0, 1.44, 0);
  torso.scale.z = 0.8;
  part(person, new THREE.SphereGeometry(0.27, 18, 12), matPolo, 0, 1.76, 0).scale.set(1, 0.55, 0.8);
  part(person, new THREE.CylinderGeometry(0.318, 0.318, 0.07, 18), matPoloDark, 0, 1.12, 0).scale.z = 0.8;
  part(person, new THREE.BoxGeometry(0.05, 0.24, 0.014), matPoloDark, 0, 1.64, 0.222);
  part(person, new THREE.CylinderGeometry(0.015, 0.015, 0.012, 10), matWhite, 0, 1.7, 0.228).rotation.x = Math.PI / 2;
  part(person, new THREE.CylinderGeometry(0.015, 0.015, 0.012, 10), matWhite, 0, 1.595, 0.232).rotation.x = Math.PI / 2;
  const colL = part(person, new THREE.BoxGeometry(0.17, 0.05, 0.02), matPoloDark, -0.075, 1.815, 0.175);
  colL.rotation.set(-0.35, 0.25, 0.55);
  const colR = part(person, new THREE.BoxGeometry(0.17, 0.05, 0.02), matPoloDark, 0.075, 1.815, 0.175);
  colR.rotation.set(-0.35, -0.25, -0.55);
  part(person, new THREE.BoxGeometry(0.3, 0.05, 0.02), matPoloDark, 0, 1.83, -0.185);
  const badge = part(person, new THREE.CircleGeometry(0.062, 24), matWhite, 0.145, 1.55, 0.198);
  badge.rotation.y = 0.62; badge.rotation.x = -0.06;
  const badgeDot = part(person, new THREE.CircleGeometry(0.028, 18), matPolo, 0.152, 1.55, 0.208);
  badgeDot.rotation.y = 0.62; badgeDot.rotation.x = -0.06;
  part(person, new THREE.CylinderGeometry(0.085, 0.095, 0.14, 12), matSkin, 0, 1.86, 0);
  const headGroup = new THREE.Group();
  headGroup.position.y = 2.04;
  person.add(headGroup);
  const head = part(headGroup, new THREE.SphereGeometry(0.24, 24, 20), matSkin, 0, 0, 0);
  head.scale.set(0.96, 1.06, 0.94);
  part(headGroup, new THREE.SphereGeometry(0.055, 10, 8), matSkin, -0.225, 0, 0).scale.set(0.55, 1, 0.8);
  part(headGroup, new THREE.SphereGeometry(0.055, 10, 8), matSkin, 0.225, 0, 0).scale.set(0.55, 1, 0.8);
  part(headGroup, new THREE.SphereGeometry(0.045, 10, 8), matSkin, 0, -0.015, 0.215).scale.set(0.8, 0.7, 0.7);
  for (const x of [-0.088, 0.088]) {
    const ew = part(headGroup, new THREE.SphereGeometry(0.056, 14, 12), matWhite, x, 0.055, 0.195);
    ew.scale.set(0.82, 1.2, 0.55);
    part(headGroup, new THREE.SphereGeometry(0.027, 10, 8), matDark, x, 0.05, 0.228);
    part(headGroup, new THREE.SphereGeometry(0.01, 8, 6), matWhite, x + 0.01, 0.068, 0.248);
    const brow = part(headGroup, new THREE.BoxGeometry(0.105, 0.02, 0.014), matHair, x, 0.155, 0.205);
    brow.rotation.z = x < 0 ? 0.14 : -0.14;
  }
  const smile = part(headGroup, new THREE.TorusGeometry(0.072, 0.014, 8, 24, Math.PI), matDark, 0, -0.045, 0.208);
  smile.rotation.z = Math.PI; smile.rotation.x = -0.12;
  part(headGroup, new THREE.SphereGeometry(0.038, 10, 8), matCheek, -0.135, -0.045, 0.185).scale.set(1, 0.7, 0.4);
  part(headGroup, new THREE.SphereGeometry(0.038, 10, 8), matCheek, 0.135, -0.045, 0.185).scale.set(1, 0.7, 0.4);
  const hair = part(headGroup, new THREE.SphereGeometry(0.248, 24, 16, 0, Math.PI * 2, 0, 1.3), matHair, 0, 0.045, 0);
  hair.scale.set(0.98, 1.02, 0.96);
  const quiff = part(headGroup, new THREE.SphereGeometry(0.2, 18, 12), matHair, 0.035, 0.175, 0.085);
  quiff.scale.set(1.05, 0.52, 0.85); quiff.rotation.z = -0.18;
  part(headGroup, new THREE.BoxGeometry(0.03, 0.11, 0.16), matHair, -0.225, 0.085, 0.01);
  part(headGroup, new THREE.BoxGeometry(0.03, 0.11, 0.16), matHair, 0.225, 0.085, 0.01);
  // right arm presents the stack; left hand rests on his hip
  const armR = limb(0.088, 0.3, matPolo);
  armR.position.set(0.37, 1.7, 0.02);
  armR.rotation.set(-1.1, 0, 0.25);
  person.add(armR);
  const foreR = limb(0.058, 0.34, matSkin);
  foreR.position.y = -0.3;
  foreR.rotation.set(-0.35, 0, 0);
  armR.add(foreR);
  const handR = new THREE.Group();
  handR.position.y = -0.38;
  foreR.add(handR);
  const palm = part(handR, new THREE.SphereGeometry(0.085, 14, 10), matSkin, 0, 0, 0);
  palm.scale.set(1.2, 0.42, 1.35);
  [-0.055, -0.018, 0.018, 0.055].forEach((x, i) => {
    const f = part(handR, new THREE.CylinderGeometry(0.015, 0.013, 0.085, 8), matSkin, x, -0.01, 0.125);
    f.rotation.x = Math.PI / 2.25; f.rotation.z = (i - 1.5) * 0.14;
  });
  const thumb = part(handR, new THREE.CylinderGeometry(0.015, 0.013, 0.07, 8), matSkin, 0.105, 0, 0.03);
  thumb.rotation.z = -1.1; thumb.rotation.x = 0.4;
  const armL = limb(0.088, 0.3, matPolo);
  armL.position.set(-0.37, 1.7, 0.02);
  armL.rotation.set(0.08, 0, -0.6);
  person.add(armL);
  const foreL = limb(0.058, 0.34, matSkin);
  foreL.position.y = -0.3;
  foreL.rotation.set(0.15, 0, 1.5);
  armL.add(foreL);
  part(foreL, new THREE.SphereGeometry(0.072, 12, 10), matSkin, 0, -0.36, 0).scale.set(1, 0.8, 1.15);

  for (const m of lineMats) m.color.copy(colors.line);
  for (const m of signalMats) m.color.copy(colors.signal);
  for (const m of flagMats) m.color.copy(colors.flag);
  floor.material.color.copy(colors.line);
  return { colors, cloud, person, handR, screen, makePlate };
}
