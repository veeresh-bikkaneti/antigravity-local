// Drift checker for the ten setup stops. src/steps.js is the single source of
// truth; this script fails the build whenever the step data embedded anywhere
// else drifts from it: the strip under the hologram in site/index.html,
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
const { STEPS } = await import(pathToFileURL(join(siteRoot, "src", "steps.js")).href);
expect(STEPS.length === 10, `site/src/steps.js: expected 10 stops, found ${STEPS.length}`);
for (const step of STEPS) {
  for (const mark of step.logos.filter((m) => !m.startsWith("txt:"))) {
    const file = mark === "homeport" ? ["public", "brand", "homeport-mark.svg"] : ["public", "brand", "logos", `${mark}.svg`];
    expect(existsSync(join(siteRoot, ...file)), `site/${file.join("/")}: logo listed by stop "${step.key}" is missing`);
  }
}
const stepAnchors = STEPS.map((s) => s.key); // the game names its scenes after these

// src/scene/ and main.js must derive their step data from steps.js.
for (const file of ["src/scene/index.js", "src/main.js"]) {
  expect(/import\s+[^;]*steps\.js/.test(read(file)),
    `site/${file}: no "steps.js" import - step arrays must come from src/steps.js, not be declared again`);
}

// --- site/index.html: the strip under the hologram ---
const indexHtml = read("index.html");

// Strip: one .stack-item per stop, in guide order 1..10, each .lname carrying the step's name.
const listStart = indexHtml.indexOf('<ol class="stack-list');
if (listStart < 0) problems.push('site/index.html: the stack readout (<ol class="stack-list">) was not found');
else {
  const listHtml = indexHtml.slice(listStart, indexHtml.indexOf("</ol>", listStart));
  const stackItems = [...listHtml.matchAll(/<li class="stack-item" data-layer="(\d+)">.*?<span class="lname">([^<]*)<\/span>/g)]
    .map((m) => ({ layer: Number(m[1]), lname: m[2] }));
  const wantedLayers = STEPS.map((_, i) => i + 1).join(",");
  expect(stackItems.map((s) => s.layer).join(",") === wantedLayers,
    `site/index.html: stack-list data-layer order is [${stackItems.map((s) => s.layer).join(",")}], but steps.js guide order wants [${wantedLayers}]`);
  stackItems.forEach((item) => {
    const step = STEPS[item.layer - 1];
    if (!step) return;
    expect(item.lname === step.name,
      `site/index.html: stack-list lname for layer ${item.layer} is "${item.lname}", but steps.js name is "${step.name}"`);
  });
}

// Every stop flies one 3D logo: our own icon, or an SVG that exists on disk.
const { iconSvg, isIcon } = await import(pathToFileURL(join(siteRoot, "src", "stage-icons.js")).href);
for (const step of STEPS) {
  const mark = step.logo3d;
  if (!mark) { problems.push(`site/src/steps.js: stop "${step.key}" has no logo3d`); continue; }
  if (isIcon(mark)) {
    try { iconSvg(mark); } catch (err) { problems.push(`site/src/stage-icons.js: ${err.message}`); }
  } else {
    const file = mark === "homeport" ? ["public", "brand", "homeport-mark.svg"] : ["public", "brand", "logos", `${mark}.svg`];
    expect(existsSync(join(siteRoot, ...file)), `site/${file.join("/")}: the 3D logo of stop "${step.key}" is missing`);
  }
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
  expect(hops.length === STEPS.length,
    `site/public/game/index.html: HOPS has ${hops.length} checkpoints, but steps.js has ${STEPS.length} stops`);
  // Stops 1 and 2 use the longer titles the guide cards show.
  const gameShorts = { 1: "Install Python, Git and Ollama", 2: "Clone and run the bootstrap" };
  hops.forEach((hop, i) => {
    const step = STEPS[i];
    if (!step) return;
    expect(hop.step === i + 1,
      `site/public/game/index.html: HOPS entry ${i + 1} is step ${hop.step}, but steps.js order wants step ${i + 1} there`);
    const wanted = gameShorts[i + 1] ?? step.name;
    expect(hop.short === wanted,
      `site/public/game/index.html: HOPS step ${hop.step} short is "${hop.short}", but expected "${wanted}"`);
  });
  const scenes = [...hopsBlock.matchAll(/scene:\s*'([^']*)'/g)].map((m) => m[1]).join(",");
  expect(scenes === stepAnchors.join(","),
    `site/public/game/index.html: HOPS scenes are [${scenes}], but steps.js wants [${stepAnchors.join(",")}]`);
}

// --- site/public/game/index.html: what each checkpoint says ---
// Python range: every version range in the HOPS block must match run.bat's own words.
const runBat = join(siteRoot, "..", "run.bat");
const pythonWanted = existsSync(runBat)
  ? (readFileSync(runBat, "utf8").match(/Please install Python \(([^)]*)\)/) ?? [])[1]
  : "3.11, 3.12, or 3.13"; // run.bat:29 when the repo is not checked out whole
if (!pythonWanted) problems.push("run.bat: the Python range line (\"Please install Python (...)\") was not found");
if (hopsStart >= 0 && orderStart > hopsStart) {
  const block = gameHtml.slice(hopsStart, orderStart);
  const ranges = [...block.matchAll(/Python (3\.\d+(?:, 3\.\d+)*(?:,? or 3\.\d+)?(?: or newer)?)/g)].map((m) => m[1]);
  expect(ranges.length > 0, "site/public/game/index.html: no Python version range found in the HOPS block");
  for (const range of ranges) {
    expect(range === pythonWanted.replace(", or ", " or "),
      `site/public/game/index.html: HOPS says "Python ${range}", but run.bat says "Python (${pythonWanted})"`);
  }

  // Stops that run on their own (auto:true, or "Nothing to type") must not ask for a key.
  // A stop that can really ask (asks:true) is allowed the words, but its where line must say you answer.
  const askWords = [[/\benter\b/i, "Enter"], [/\by\b/, "y"], [/\boffer/i, "offers"]];
  block.split("{short:").slice(1).forEach((entry, i) => {
    const label = `HOPS step ${i + 1}${STEPS[i] ? ` (${STEPS[i].name})` : ""}`;
    const text = Object.fromEntries([...entry.matchAll(/\b(kicker|arrow|body|cmd|where|result):'((?:[^'\\]|\\.)*)'/g)]
      .map((m) => [m[1], m[2]]));
    const where = text.where ?? "";
    const auto = /\bauto:true\b/.test(entry);
    const asks = /\basks:true\b/.test(entry);
    const nothing = /nothing to type/i.test(where);
    if (asks) expect(/answer/i.test(where), `site/public/game/index.html: ${label} is asks:true, but its where line does not say you answer`);
    if (!auto && !nothing) return;
    if (asks) {
      expect(!nothing, `site/public/game/index.html: ${label} is asks:true but says "Nothing to type"`);
      return;
    }
    const all = ["kicker", "arrow", "body", "cmd", "where", "result"].map((f) => text[f] ?? "").join(" ");
    const hits = askWords.filter(([re]) => re.test(all)).map(([, word]) => word);
    expect(hits.length === 0,
      `site/public/game/index.html: ${label} is ${auto ? "auto:true" : 'marked "Nothing to type"'} but its text says ${hits.join(", ")}; reword it, or mark asks:true if the step can ask`);
  });
}

// The game's aria-label is read aloud and must not name a franchise.
const FRANCHISE = ["Mario", "Nintendo", "Marvel", "Iron ?Man", "Pok[eé]mon", "Zelda", "Sonic", "Minecraft"];
const stageLabel = /<div class="stage" id="stage"[^>]*\baria-label="([^"]*)"/.exec(gameHtml);
if (!stageLabel) problems.push('site/public/game/index.html: the stage element (<div class="stage" id="stage" aria-label=...>) was not found');
else {
  for (const word of FRANCHISE) {
    expect(!new RegExp(`\\b(?:${word})\\b`, "i").test(stageLabel[1]),
      `site/public/game/index.html: the stage aria-label names a franchise ("${word.replace("?", "")}")`);
  }
}

// The home guide: a step marked "Nothing to type" must not ask for a key in its summary.
for (const [li] of readFileSync(join(siteRoot, "index.html"), "utf8").matchAll(/<li class="step"[\s\S]*?<\/li>/g)) {
  if (!/class="meta">[^<]*Nothing to type/i.test(li)) continue;
  const summary = (li.match(/<\/div><p>([\s\S]*?)<\/p>/) ?? [])[1] ?? "";
  expect(!/\bEnter\b|<code>y<\/code>|\boffer/i.test(summary),
    `site/index.html: ${li.match(/id="([^"]*)"/)?.[1]} says "Nothing to type" but its summary says Enter, y or offers`);
}

// --- verdict ---
if (problems.length) {
  console.error(`check-steps: ${problems.length} drift problem(s) with the guide steps:`);
  for (const problem of problems) console.error(`  - ${problem}`);
  process.exitCode = 1;
} else {
  console.log(`check-steps: ${STEPS.length} stops match the page and the game HOPS.`);
}
