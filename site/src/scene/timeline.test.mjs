import { test } from "node:test";
import assert from "node:assert/strict";
import { createTimeline, PHASES, STOP_SECONDS } from "./timeline.js";

const run = (line, seconds, seen = []) => {
  for (let s = 0; s < seconds; s += 0.02) {
    line.tick(0.02);
    const p = line.snapshot().phase;
    if (seen.at(-1) !== p) seen.push(p);
  }
  return seen;
};

test("one stop walks every phase in order and lands its layer", () => {
  const line = createTimeline({ count: 10 });
  assert.equal(line.snapshot().phase, "loading");
  line.ready();
  assert.equal(line.snapshot().phase, "idle");
  line.jump(0);
  assert.deepEqual(run(line, STOP_SECONDS + 0.1, [line.snapshot().phase]), [...PHASES.map((p) => p[0]), "idle"]);
  assert.equal(line.snapshot().placed, 1);
});

test("play runs all ten stops and ends done", () => {
  const line = createTimeline({ count: 10 });
  line.ready();
  line.play();
  run(line, 10 * (STOP_SECONDS + 0.5));
  assert.deepEqual([line.snapshot().phase, line.snapshot().placed, line.snapshot().playing], ["done", 10, false]);
});

test("reduced motion goes straight to done with every layer placed", () => {
  const line = createTimeline({ count: 10, reduced: true });
  line.ready();
  assert.deepEqual([line.snapshot().phase, line.snapshot().placed], ["done", 10]);
  line.play();
  assert.equal(line.snapshot().phase, "done");
});

test("clicking a stop jumps to its highlight with the earlier layers placed", () => {
  const line = createTimeline({ count: 10 });
  line.ready();
  line.jump(6);
  const s = line.snapshot();
  assert.deepEqual([s.phase, s.stop, s.placed], ["highlight", 6, 6]);
  line.jump(99);
  assert.equal(line.snapshot().stop, 9);
});
