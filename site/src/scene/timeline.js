// The build's clockwork: which stop is in flight, how far through it is, and which logos
// have landed. Pure JavaScript (no three.js, no DOM), so a test can wind it forward by hand.
// Scrolling never comes through here: the camera moves, the build does not restart.
//
//   loading -> idle -> [per stop] highlight -> reach -> pinch -> pull -> turn -> flick -> land -> next stop | done

export const STOP_SECONDS = 3.4;
export const GAP_SECONDS = 0.35; // a breath between stops
export const PHASES = [ // [name, start, end] as fractions of one stop, then the hero clip it plays
  ["highlight", 0, 0.08, "idle"],
  ["reach", 0.08, 0.24, "reach"],
  ["pinch", 0.24, 0.34, "pinch"],
  ["pull", 0.34, 0.57, "pull"],
  ["turn", 0.57, 0.7, "turn"],
  ["flick", 0.7, 0.9, "flick"],
  ["land", 0.9, 1, "rest"],
];

export function createTimeline({ count, reduced = false }) {
  const landed = Array(count).fill(false);
  let stop = -1, t = 0, wait = 0, ready = false, frozen = false, reading = -1, kept = null;
  const begin = (i) => { stop = i; t = 0; wait = 0; landed[i] = false; };

  function snapshot() {
    const base = { stop, landed, reading, t: 0, u: 0, clip: "idle", clipU: null };
    if (!ready) return { ...base, phase: "loading" };
    if (stop < 0) return { ...base, phase: landed.every(Boolean) ? "done" : "idle" };
    const f = t / STOP_SECONDS;
    const [phase, from, to, clip] = PHASES.find((p) => f < p[2]) ?? PHASES.at(-1);
    const u = Math.min(1, Math.max(0, (f - from) / (to - from)));
    return { ...base, phase, t: f, u, clip, clipU: clip === "idle" ? null : u };
  }
  return {
    snapshot,
    ready() {
      ready = true; wait = GAP_SECONDS;
      if (reduced) landed.fill(true);
      if (reading >= 0) { const i = reading; reading = -1; this.show(i); }
    },
    /** The guide is on stop i: the stops before it stay stacked, i flies on top, then hold. */
    show(i) {
      if (i === reading || i < 0 || i >= count) return;
      if (!ready) { kept ??= Array(count).fill(false); reading = i; return; }
      if (reading < 0) kept = [...landed];
      reading = i; frozen = false;
      landed.forEach((_, k) => { landed[k] = k < i; });
      if (reduced) { landed[i] = true; return; }
      begin(i);
    },
    /** Back at the hero: whatever was stacked stays, and the build carries on. */
    resume() {
      if (reading < 0) return;
      reading = -1; stop = -1; t = 0; wait = GAP_SECONDS;
      kept.forEach((down, k) => { landed[k] ||= down; });
    },
    /** A click on a stop: fly its logo again. Everything else stays where it is. */
    replay(i) {
      if (!ready || reduced || i < 0 || i >= count) return;
      frozen = false;
      if (stop >= 0 && stop !== i) landed[stop] = true;
      begin(i);
    },
    /** Hold stop i at fraction f, with the earlier logos down. Used for stills. */
    seek(i, f) {
      landed.forEach((_, k) => { landed[k] = k < i; });
      stop = i; t = f * STOP_SECONDS; frozen = true;
    },
    /** Paused, so nothing may fly: the stop in flight lands at once. Stills stay put. */
    settle() {
      if (frozen || stop < 0) return;
      landed[stop] = true; stop = -1; t = 0; wait = GAP_SECONDS;
    },
    /** Advance by dt seconds. Returns "start" or "landed" on the tick that happens. */
    tick(dt) {
      if (!ready || frozen) return null;
      if (stop < 0) {
        if (reading >= 0) return null;
        const next = landed.indexOf(false);
        if (next < 0 || (wait -= dt) > 0) return null;
        begin(next);
        return "start";
      }
      t += dt;
      if (t < STOP_SECONDS) return null;
      landed[stop] = true; stop = -1; t = 0; wait = GAP_SECONDS;
      return "landed";
    },
  };
}
