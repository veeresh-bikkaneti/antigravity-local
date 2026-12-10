// Renders the scrum board dashboard (site/board.html) from docs/KANBAN.md, in the site's own theme.
// The markdown stays the one source: edit a card's Status cell on GitHub, the board follows at the next build.
// The open tech debt count comes from docs/TECH_DEBT.md. A missing file, an unknown lane, status or phase,
// or a duplicate card id fails the build, so a typo cannot silently drop a card.
// Writes site/board.html (git-ignored). Vite then picks it up as an input (see vite.config.js).
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { Marked } from "marked";
import { esc, slug, parseIteration, gitMerges, tideTable, goalChannels, typeIcon, TYPES } from "./board-charts.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "../..");
const REPO = "https://github.com/veeresh-bikkaneti/homeport";

// The agile vocabulary of the board. Statuses are the columns, lanes are the swim lanes (rows),
// phases are the stages of the delivery cycle each card sits in.
export const STATUSES = ["Backlog", "Ready", "In progress", "In review", "Testing", "Done"];
export const LANES = [
  { name: "Product", blurb: "What people touch" },
  { name: "Quality", blurb: "Proving it works" },
  { name: "Platform", blurb: "CI, launchers, site, release" },
  { name: "Debt", blurb: "Cleanup and hardening" },
  { name: "Docs", blurb: "What we tell people" },
];
export const PHASES = ["Plan", "Design", "Build", "Test", "Release", "Operate"];

// Raw HTML typed into the markdown is shown as text, never rendered.
const marked = new Marked({ renderer: { html: (token) => esc(token.text) } });
const inline = (text) => marked.parseInline(text);

// "## Title" sections of the markdown, each with its bullets and its table rows.
export function parseSections(markdown) {
  const sections = new Map();
  let current = null;
  for (const raw of markdown.replace(/\r\n/g, "\n").split("\n")) {
    const heading = raw.match(/^## (.+)$/);
    if (heading) {
      current = { bullets: [], rows: [], text: [] };
      sections.set(heading[1].trim().toLowerCase(), current);
    } else if (!current) {
      continue;
    } else if (/^- /.test(raw)) {
      current.bullets.push(raw.slice(2).trim());
    } else if (raw.startsWith("|")) {
      current.rows.push(raw.split("|").slice(1, -1).map((c) => c.trim()));
    } else if (raw.trim()) {
      current.text.push(raw.trim());
    }
  }
  return sections;
}

// "Dates: Dec 9 to Dec 10" -> { dates: "Dec 9 to Dec 10" } ; "Label: value | note" -> { label, value, note }
const keyValue = (bullet) => {
  const i = bullet.indexOf(":");
  if (i < 0) throw new Error(`the bullet "${bullet.slice(0, 50)}" needs a "Label: value" colon`);
  return [bullet.slice(0, i).trim(), bullet.slice(i + 1).trim()];
};

export const WHEN = ["This iteration", "Next"];

// "- G1: Name | This iteration | what done looks like" -> { id, name, when, note, hue }
export function parseGoals(section) {
  const goals = section.bullets.map((b, i) => {
    const [id, rest] = keyValue(b);
    const [name, when, note = ""] = rest.split("|").map((x) => x.trim());
    if (!/^G\d+$/.test(id)) throw new Error(`goal "${id}" must be named G1, G2, ...`);
    if (!WHEN.includes(when)) throw new Error(`goal ${id}: "${when}" must be one of ${WHEN.join(", ")}`);
    return { id, name, when, note, hue: (i * 53 + 170) % 360 };
  });
  if (new Set(goals.map((g) => g.id)).size !== goals.length) throw new Error("a goal id appears twice");
  return goals;
}

export function parseCards(section, goals = []) {
  const rows = section.rows.filter((r) => !/^-+$/.test(r[0].replace(/:/g, "")) && r[0] !== "ID");
  const seen = new Set();
  return rows.map((r) => {
    const [id, lane, phase, status, size, type, goal, text, proof] = r;
    if (r.length !== 9) throw new Error(`board card ${id || "?"} has ${r.length} cells, expected 9 (a | inside the card text splits a cell: rephrase it)`);
    if (seen.has(id)) throw new Error(`board card id ${id} appears twice`);
    seen.add(id);
    if (!LANES.some((l) => l.name === lane)) throw new Error(`card ${id}: unknown lane "${lane}"`);
    if (!PHASES.includes(phase)) throw new Error(`card ${id}: unknown phase "${phase}"`);
    if (!STATUSES.includes(status)) throw new Error(`card ${id}: unknown status "${status}"`);
    if (!["S", "M", "L"].includes(size)) throw new Error(`card ${id}: size must be S, M or L, got "${size}"`);
    if (!TYPES.includes(type)) throw new Error(`card ${id}: type must be one of ${TYPES.join(", ")}, got "${type}"`);
    if (goal !== "-" && !goals.some((g) => g.id === goal)) throw new Error(`card ${id}: unknown goal "${goal}"`);
    return { id, lane, phase, status, size, type, goal, text, proof };
  });
}

// Open rows in the ledger table: a row whose "Fixes in" cell starts with "open".
export function openDebtRows(ledger) {
  return ledger.replace(/\r\n/g, "\n").split("\n")
    .filter((line) => line.startsWith("|"))
    .filter((line) => /^\s*open/i.test(line.split("|").slice(1, -1)[3] || "")).length;
}

const cardHtml = (goals) => (c) => {
  const goal = goals.find((g) => g.id === c.goal);
  return `<li class="cardlet" data-size="${c.size}" data-type="${c.type}" id="card-${slug(c.id)}">
            <div class="cardtop">${typeIcon(c.type)}<span class="cid">${esc(c.id)}</span><span class="phase" data-phase="${c.phase}">${c.phase}</span><span class="sz" title="Relative effort for one focused pull request">${c.size}</span></div>
            <p>${inline(c.text)}</p>
            <div class="cardfoot">${goal ? `<span class="gchip" style="--gh:${goal.hue}" title="Goal ${esc(goal.id)}: ${esc(goal.name)}">${esc(goal.name)}</span>` : ""}${c.proof && c.proof !== "none yet" ? `<small class="proof">${inline(c.proof)}</small>` : ""}</div>
          </li>`;
};

const NAV = [
  ["index.html#guide", "Guide"], ["index.html#coding-apps", "Coding apps"], ["index.html#watch", "Watch"],
  ["game/", "Game"], ["docs/", "Docs"], ["board.html", "Board"], ["index.html#limits", "Limits"],
];

export function render({ kanban, ledger, merges = { dates: null, why: "no history was given" }, now = new Date() }) {
  const sections = parseSections(kanban);
  for (const need of ["iteration", "metrics", "definition of done", "decisions", "goals", "cards", "testing"]) {
    if (!sections.has(need)) throw new Error(`docs/KANBAN.md is missing the "## ${need}" section`);
  }
  const goals = parseGoals(sections.get("goals"));
  const decisions = sections.get("decisions").bullets.map(keyValue).map(([date, rest]) => {
    const [what, why = "", revisit = ""] = rest.split("|").map((x) => x.trim());
    return `<li><b>${esc(date)}</b> ${inline(what)}${why ? `<br><span>Why: ${inline(why)}</span>` : ""}${revisit ? `<br><span>Revisit: ${inline(revisit)}</span>` : ""}</li>`;
  }).join("\n        ");
  const cards = parseCards(sections.get("cards"), goals);
  const open = openDebtRows(ledger);
  const iter = Object.fromEntries(sections.get("iteration").bullets.map(keyValue).map(([k, v]) => [k.toLowerCase(), v]));
  const iteration = parseIteration(iter.dates);
  const updated = (kanban.match(/Last updated ([A-Za-z]+ \d{1,2}, \d{4})/) || [])[1] || "";
  const count = (status) => cards.filter((c) => c.status === status).length;
  const done = count("Done");
  const nav = NAV.map(([href, label]) => `<a href="${href}"${label === "Board" ? ' class="on" aria-current="page"' : ""}>${label}</a>`).join("");

  const tiles = [
    { value: `${done}<small>/${cards.length}</small>`, label: "Cards done", note: "of every card, backlog included" },
    { value: String(count("In progress")), label: "In progress", note: "work in progress right now" },
    { value: String(count("In review") + count("Testing")), label: "In review or testing", note: "waiting on a verdict" },
    { value: String(open), label: "Open tech debt", note: `<a href="${REPO}/blob/main/docs/TECH_DEBT.md">rows in the ledger</a>` },
    ...sections.get("metrics").bullets.map((b) => {
      const [label, rest] = keyValue(b);
      const [value, note = ""] = rest.split("|").map((x) => x.trim());
      return { value: esc(value), label: esc(label), note: inline(note) };
    }),
  ].map((t) => `<li class="tile"><b>${t.value}</b><span>${t.label}</span><em>${t.note}</em></li>`).join("\n      ");

  const phases = PHASES.map((p) => {
    const inPhase = cards.filter((c) => c.phase === p);
    const finished = inPhase.filter((c) => c.status === "Done").length;
    return `<li data-phase="${p}"${inPhase.length > finished ? ' class="active"' : ""}><span>${p}</span><b>${finished}<small>/${inPhase.length}</small></b><em>done</em></li>`;
  }).join("\n      ");

  const head = STATUSES.map((s) => `<span data-status="${slug(s)}">${s}<b>${count(s)}</b></span>`).join("");
  const lanes = LANES.map((lane) => {
    const mine = cards.filter((c) => c.lane === lane.name);
    const wip = mine.filter((c) => c.status === "In progress").length;
    const cells = STATUSES.map((status) => {
      const here = mine.filter((c) => c.status === status);
      return `<div class="cell${here.length ? "" : " empty"}" data-status="${slug(status)}"><h4>${status}</h4>${here.length ? `<ul class="cards">\n          ${here.map(cardHtml(goals)).join("\n          ")}\n        </ul>` : `<p class="none">nothing here</p>`}</div>`;
    }).join("\n        ");
    return `    <section class="lane" data-lane="${slug(lane.name)}" aria-labelledby="lane-${slug(lane.name)}">
      <div class="lanelabel"><h3 id="lane-${slug(lane.name)}">${lane.name}</h3><p>${lane.blurb}</p><span class="wip">${mine.length} cards · ${wip} in progress</span></div>
      <div class="cells">
        ${cells}
      </div>
    </section>`;
  }).join("\n");

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Scrum board | Homeport</title>
  <meta name="description" content="Homeport's scrum board: swim lanes, statuses and delivery phases, rendered from the repo's markdown.">
  <meta name="color-scheme" content="dark">
  <meta name="theme-color" content="#02040a">
  <link rel="icon" href="brand/homeport-mark.svg" type="image/svg+xml">
</head>
<body class="board-page">
  <a class="skip" href="#board">Skip to the board</a>
<header><div class="wrap">
  <a class="mark" href="index.html"><img class="logo" src="brand/homeport-mark.svg" alt="" width="26" height="26">Homeport</a>
  <nav aria-label="Page sections">${nav}</nav>
  <a class="gh" href="${REPO}">GitHub</a><details class="menu"><summary>Menu</summary><div>${nav}<a href="${REPO}">GitHub</a></div></details>
</div></header>

  <main class="wrap">
  <section class="bhero" aria-label="Introduction">
    <div class="eyebrow"><span><b>●</b> Iteration ${esc(iter.dates || "")}</span>${updated ? `<span>Updated ${esc(updated)}</span>` : ""}<span>Agile SDLC</span></div>
    <h1>Scrum <em>board</em></h1>
    <p class="lede"><b>Goal:</b> ${inline(iter.goal || "")}<br><span class="next"><b>Next:</b> ${inline(iter["next goal"] || "")}</span></p>
  </section>

  <section aria-label="Dashboard">
    <ul class="tiles">
      ${tiles}
    </ul>
    <div class="insights">
      <div class="panel" aria-labelledby="goals-h">
        <h2 id="goals-h">Goals <small>progress, one segment per card</small></h2>
        <ul class="goals">
      ${goalChannels({ goals, cards, statuses: STATUSES, inline })}
        </ul>
      </div>
      <div class="panel tide-panel" aria-labelledby="tide-h">
        <h2 id="tide-h">Tide table <small>pull requests merged per day, last six weeks</small></h2>
      ${tideTable({ merges, now, iteration })}
      </div>
    </div>
    <ol class="phases" aria-label="Delivery phases, cards done of cards in the phase">
      ${phases}
    </ol>
  </section>

  <section class="boardwrap" id="board" aria-labelledby="board-h">
    <h2 class="sr" id="board-h">Swim lane board</h2>
    <div class="lanehead" aria-hidden="true"><span class="corner">Lane</span>${head}</div>
${lanes}
  </section>

  <section class="notes">
    <div class="panel" aria-labelledby="dod-h">
      <h2 id="dod-h">Definition of done</h2>
      <ul>
        ${sections.get("definition of done").bullets.map((b) => `<li>${inline(b)}</li>`).join("\n        ")}
      </ul>
    </div>
    <div class="panel" aria-labelledby="decisions-h">
      <h2 id="decisions-h">Decision log</h2>
      <ul class="decisions">
        ${decisions}
      </ul>
    </div>
    <div class="panel" aria-labelledby="testing-h">
      <h2 id="testing-h">Testing</h2>
      <ul>
        ${sections.get("testing").bullets.map((b) => `<li>${inline(b)}</li>`).join("\n        ")}
      </ul>
    </div>
  </section>

  <p class="boardfoot">Edited as markdown: <a href="${REPO}/blob/main/docs/KANBAN.md">docs/KANBAN.md</a> (cards) and <a href="${REPO}/blob/main/docs/TECH_DEBT.md">docs/TECH_DEBT.md</a> (the full debt ledger). Rendered here at build time.</p>
  </main>
  <script type="module" src="src/board.js"></script>
</body>
</html>
`;
}

export function build() {
  const files = { kanban: "docs/KANBAN.md", ledger: "docs/TECH_DEBT.md" };
  const text = {};
  for (const [key, rel] of Object.entries(files)) {
    const file = resolve(root, rel);
    if (!existsSync(file)) throw new Error(`${rel} not found; run the build from the repo checkout`);
    text[key] = readFileSync(file, "utf8");
  }
  writeFileSync(resolve(here, "../board.html"), render({ ...text, merges: gitMerges(root) }));
  console.log("board: rendered site/board.html");
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) build();
