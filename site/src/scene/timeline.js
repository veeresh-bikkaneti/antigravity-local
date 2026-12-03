// The build's clockwork: which stop the hero is on, and how far through it he is.
// Pure JavaScript (no three.js, no DOM), so a test can wind it forward by hand.
//
//   loading -> idle -> [per stop] highlight -> reach -> pinch -> pull -> turn -> flick -> land -> next stop | done

export const STOP_SECONDS = 3.4; // timing from the approved mockup
export const GAP_SECONDS = 0.35; // a breath between stops while playing
export const PHASES = [ // [name, start, end] as fractions of one stop, then the hero clip it plays
  ["highlight", 0, 0.08, "idle"],
  ["reach", 0.08, 0.24, "reach"],
  ["pinch", 0.24, 0.3, "pinch"],
  ["pull", 0.3, 0.55, "pull"],
  ["turn", 0.55, 0.68, "turn"],
  ["flick", 0.68, 0.9, "flick"],
  ["land", 0.9, 1, "rest"],
];

export function createTimeline({ count, reduced = false }) {
  let stop = -1, placed = 0, t = 0, wait = 0, playing = false, ready = false;
  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

  function setPlaced(n) {
    placed = clamp(n, 0, count); stop = -1; t = 0; wait = 0;
  }
  function jump(i) {
    const k = clamp(i, 0, count - 1);
    if (reduced) { setPlaced(k + 1); return; }
    setPlaced(k); stop = k;
  }
  function snapshot() {
    if (!ready) return { phase: "loading", stop, placed, t: 0, u: 0, clip: "idle", clipU: 0, playing };
    if (stop < 0) {
      const done = placed >= count;
      return { phase: done ? "done" : "idle", stop, placed, t: 0, u: 0, clip: done ? "rest" : "idle", clipU: done ? 1 : null, playing };
    }
    const f = t / STOP_SECONDS;
    const [phase, from, to, clip] = PHASES.find((p) => f < p[2]) ?? PHASES.at(-1);
    const u = clamp((f - from) / (to - from), 0, 1);
    return { phase, stop, placed, t: f, u, clip, clipU: phase === "highlight" ? 0 : u, playing };
  }
  return {
    snapshot,
    jump,
    setPlaced(n) { playing = false; setPlaced(n); },
    ready() { ready = true; if (reduced) setPlaced(count); },
    play() {
      if (reduced) { setPlaced(count); return; }
      playing = true;
      if (stop < 0) jump(placed >= count ? 0 : placed);
    },
    pause() { playing = false; wait = 0; },
    /** Advance by dt seconds. Returns "landed" on the tick a stop's layer arrives. */
    tick(dt) {
      if (!ready) return null;
      if (stop < 0) {
        if (playing && (wait -= dt) <= 0) jump(placed);
        return null;
      }
      t += dt;
      if (t < STOP_SECONDS) return null;
      placed = stop + 1; stop = -1; t = 0;
      if (playing && placed < count) wait = GAP_SECONDS;
      else playing = false;
      return "landed";
    },
  };
}
