// Drift checker for the ten hologram stops and the eight guide steps. src/steps.js is the single source of
// truth; this script fails the build whenever the step data embedded anywhere
// else drifts from it: the hero labels and stack readout in site/index.html,
// and the checkpoint list (HOPS) in site/public/game/index.html. It also
// fails if scene.js or main.js ever declare their own step arrays again
// instead of importing steps.js. Node built-ins only; no dependencies.
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const siteRoot = dirname(dirname(fileURLToPath(import.meta.url)));
const read = (...parts) => readFileSync(join(siteRoot, ...parts), "utf8");
const problems = [];
const expect = (ok, message) => { if (!ok) problems.push(message); };

// --- the source of truth ---
const { STEPS, GUIDE } = await import(pathToFileURL(join(siteRoot, "src", "steps.js")).href);
expect(STEPS.length === 10, `site/src/steps.js: expected 10 stops, found ${STEPS.length}`);
for (const step of STEPS) {
  for (const mark of step.logos.filter((m) => !m.startsWith("txt:"))) {
    const file = mark === "homeport" ? ["public", "brand", "homeport-mark.svg"] : ["public", "brand", "logos", `${mark}.svg`];
    expect(existsSync(join(siteRoot, ...file)), `site/${file.join("/")}: logo listed by stop "${step.key}" is missing`);
  }
}
const stepAnchors = STEPS.map((s) => s.key);

// scene.js and main.js must derive their step data from steps.js.
for (const file of ["src/scene/index.js", "src/main.js"]) {
  expect(/import\s+[^;]*steps\.js/.test(read(file)),
    `site/${file}: no "steps.js" import - step arrays must come from src/steps.js, not be declared again`);
}

// --- site/index.html: the hero labels and the stack readout ---
const indexHtml = read("index.html");

// Hero labels: the .tag spans. The ten stop keys must appear in guide
// order, and each tag's label must be the step's short.
const labelsStart = indexHtml.indexOf('<div id="labels"');
if (labelsStart < 0) problems.push('site/index.html: the hero labels block (<div id="labels">) was not found');
else {
  const labelsHtml = indexHtml.slice(labelsStart, indexHtml.indexOf("</div>", labelsStart));
  const stepTags = [...labelsHtml.matchAll(/<span class="tag[^"]*" data-anchor="([^"]+)">([^<]*)<\/span>/g)]
    .filter((m) => stepAnchors.includes(m[1]))
    .map((m) => ({ anchor: m[1], label: m[2] }));
  expect(stepTags.length === STEPS.length,
    `site/index.html: found ${stepTags.length} step data-anchor hero tags, but steps.js has ${STEPS.length} steps`);
  STEPS.forEach((step, i) => {
    const tag = stepTags[i];
    if (!tag) return;
    expect(tag.anchor === step.key,
      `site/index.html: hero data-anchor ${i + 1} is "${tag.anchor}", but steps.js step ${i + 1} anchors to "${step.key}"`);
    expect(tag.label === step.name,
      `site/index.html: hero label for anchor "${step.key}" is "${tag.label}", but steps.js short is "${step.name}"`);
  });
}

// Stack readout: one .stack-item per step, layers counted top-down (10..1),
// each .lname carrying the step's short.
const listStart = indexHtml.indexOf('<ol class="stack-list"');
if (listStart < 0) problems.push('site/index.html: the stack readout (<ol class="stack-list">) was not found');
else {
  const listHtml = indexHtml.slice(listStart, indexHtml.indexOf("</ol>", listStart));
  const stackItems = [...listHtml.matchAll(/<li class="stack-item" data-layer="(\d+)"><span class="lnum">\d+<\/span><span class="lname">([^<]*)<\/span>/g)]
    .map((m) => ({ layer: Number(m[1]), lname: m[2] }));
  expect(stackItems.length === STEPS.length,
    `site/index.html: stack-list has ${stackItems.length} layers, but steps.js has ${STEPS.length} steps`);
  const wantedLayers = STEPS.map((_, i) => STEPS.length - i).join(","); // 10,9,...,1: top of the stack first
  expect(stackItems.map((s) => s.layer).join(",") === wantedLayers,
    `site/index.html: stack-list data-layer order is [${stackItems.map((s) => s.layer).join(",")}], but steps.js guide order wants [${wantedLayers}]`);
  stackItems.forEach((item) => {
    const step = STEPS[item.layer - 1];
    if (!step) return;
    expect(item.lname === step.name,
      `site/index.html: stack-list lname for layer ${item.layer} is "${item.lname}", but steps.js short is "${step.name}"`);
  });
}

// --- site/public/game/index.html: the HOPS checkpoint list ---
const gameHtml = read("public", "game", "index.html");
const hopsStart = gameHtml.indexOf("var HOPS=");
const orderStart = gameHtml.indexOf("var ORDER=");
if (hopsStart < 0 || orderStart <= hopsStart) {
  problems.push('site/public/game/index.html: the HOPS block ("var HOPS=..." up to "var ORDER=") was not found');
} else {
  const hopsBlock = gameHtml.slice(hopsStart, orderStart);
  const hops = [...hopsBlock.matchAll(/\{\s*short:\s*'([^']*)'\s*,\s*step:\s*(\d+)\s*,/g)]
    .map((m) => ({ short: m[1], step: Number(m[2]) }));
  expect(hops.length === GUIDE.length,
    `site/public/game/index.html: HOPS has ${hops.length} checkpoints, but the guide in steps.js has ${GUIDE.length} steps`);
  // Steps 1 and 2 keep the game's own approved on-screen phrasings.
  const gameShorts = { 1: "Install Python, Git and Ollama", 2: "Choose a model (optional)" };
  hops.forEach((hop, i) => {
    const step = GUIDE[i];
    if (!step) return;
    expect(hop.step === i + 1,
      `site/public/game/index.html: HOPS entry ${i + 1} is step ${hop.step}, but steps.js guide order wants step ${i + 1} there`);
    const wanted = gameShorts[i + 1] ?? step.name;
    expect(hop.short === wanted,
      `site/public/game/index.html: HOPS step ${hop.step} short is "${hop.short}", but expected "${wanted}"`);
  });
}


// --- logo3d: every stop names the one 3D logo the hero pulls, and a named mark must exist ---
for (const step of STEPS) {
  expect(typeof step.logo3d === "string" && step.logo3d.length > 0, `site/src/steps.js: stop "${step.key}" has no logo3d`);
  if (step.logo3d && !step.logo3d.startsWith("txt:")) {
    const file = step.logo3d === "homeport" ? ["public", "brand", "homeport-mark.svg"] : ["public", "brand", "logos", `${step.logo3d}.svg`];
    expect(existsSync(join(siteRoot, ...file)), `site/${file.join("/")}: logo3d listed by stop "${step.key}" is missing`);
  }
}

// --- verdict ---
if (problems.length) {
  console.error(`check-steps: ${problems.length} drift problem(s) with the guide steps:`);
  for (const problem of problems) console.error(`  - ${problem}`);
  process.exitCode = 1;
} else {
  console.log(`check-steps: ${STEPS.length} stops match the page, and ${GUIDE.length} guide steps match the game HOPS.`);
}
