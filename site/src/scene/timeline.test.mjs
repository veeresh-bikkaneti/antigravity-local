import { test } from "node:test";
import assert from "node:assert/strict";
import { createTimeline, PHASES, STOP_SECONDS } from "./timeline.js";

const STEP = 0.02;
const fresh = (opts = {}) => {
  const line = createTimeline({ count: 10, ...opts });
  line.ready();
  return line;
};
const run = (line, seconds) => {
  const phases = [line.snapshot().phase];
  for (let s = 0; s < seconds; s += STEP) {
    line.tick(STEP);
    const p = line.snapshot().phase;
    if (phases.at(-1) !== p) phases.push(p);
  }
  return phases;
};
const down = (line) => line.snapshot().landed.flatMap((is, i) => (is ? [i + 1] : []));
const upTo = (n) => Array.from({ length: n }, (_, i) => i + 1);

test("nothing moves until the scene is ready", () => {
  const line = createTimeline({ count: 10 });
  assert.equal(line.snapshot().phase, "loading");
  assert.equal(line.tick(1), null);
});

test("one stop walks every phase in order and lands its layer", () => {
  const line = fresh();
  line.replay(0);
  assert.deepEqual(run(line, STOP_SECONDS + 0.1), [...PHASES.map((p) => p[0]), "idle"]);
  assert.deepEqual(down(line), [1]);
});

test("left alone, the build lands all ten stops and ends done", () => {
  const line = fresh();
  run(line, 10 * (STOP_SECONDS + 0.5));
  assert.equal(line.snapshot().phase, "done");
  assert.deepEqual(down(line), upTo(10));
});

for (const n of [1, 6, 10]) {
  test(`the guide on step ${n} shows one layer per step, 1 to ${n}`, () => {
    const line = fresh();
    line.show(n - 1);
    assert.deepEqual(down(line), upTo(n - 1), "the earlier layers are already down");
    assert.equal(line.snapshot().stop, n - 1);
    run(line, STOP_SECONDS + 1);
    assert.deepEqual(down(line), upTo(n), "and it holds there");
  });
}

test("scrolling back up keeps everything that was stacked", () => {
  const line = fresh();
  run(line, 10 * (STOP_SECONDS + 0.5));
  line.show(2);
  run(line, STOP_SECONDS + 0.1);
  assert.deepEqual(down(line), upTo(3));
  line.resume();
  assert.deepEqual(down(line), upTo(10));
});

test("a card read before the scene is ready is shown once it is", () => {
  const line = createTimeline({ count: 10 });
  line.show(5);
  line.ready();
  assert.equal(line.snapshot().stop, 5);
  assert.deepEqual(down(line), upTo(5));
});

test("a click replays that stop and leaves the others where they are", () => {
  const line = fresh();
  run(line, 10 * (STOP_SECONDS + 0.5));
  line.replay(6);
  const s = line.snapshot();
  assert.deepEqual([s.phase, s.stop], ["highlight", 6]);
  assert.deepEqual(down(line), upTo(10).filter((n) => n !== 7));
  line.replay(99);
  assert.equal(line.snapshot().stop, 6);
});

test("seek holds a still with the earlier layers down", () => {
  const line = fresh();
  line.seek(4, 0.45);
  run(line, 2);
  assert.deepEqual([line.snapshot().phase, line.snapshot().stop], ["pull", 4]);
  assert.deepEqual(down(line), upTo(4));
});

test("reduced motion places every layer and never flies", () => {
  const line = fresh({ reduced: true });
  assert.deepEqual([line.snapshot().phase, down(line)], ["done", upTo(10)]);
  line.replay(3);
  assert.equal(line.snapshot().phase, "done");
  line.show(5);
  assert.deepEqual([line.snapshot().stop, down(line)], [-1, upTo(6)]);
});

test("while paused, settle lands the stop being read instead of holding it hidden", () => {
  const line = fresh();
  line.show(5);
  line.settle();
  assert.deepEqual([line.snapshot().stop, down(line)], [-1, upTo(6)]);
});

test("settle leaves a still that seek is holding", () => {
  const line = fresh();
  line.seek(4, 0.45);
  line.settle();
  assert.equal(line.snapshot().stop, 4);
});

test("guide step N shows N layers once stop N lands", () => {
  for (const n of [1, 6, 10]) {
    const line = fresh();
    line.show(n - 1);
    assert.deepEqual(down(line), upTo(n - 1));
    run(line, STOP_SECONDS + 0.1);
    assert.deepEqual(down(line), upTo(n));
  }
});
