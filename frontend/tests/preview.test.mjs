// Run with Node 24 from frontend using node --test tests/preview.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { duration, preview } from "../app/preview.ts";

const rate = 48000;
const source = new Blob([
  execFileSync("ffmpeg", [
    "-v",
    "error",
    "-f",
    "lavfi",
    "-i",
    "sine=frequency=381:sample_rate=48000:duration=4",
    "-f",
    "s16le",
    "pipe:1",
  ]),
]);
const pcm = new Uint8Array(await source.arrayBuffer());
const wav = new Uint8Array(44 + pcm.length);
const header = new DataView(wav.buffer);
for (const [offset, text] of [
  [0, "RIFF"],
  [8, "WAVEfmt "],
  [36, "data"],
])
  wav.set(new TextEncoder().encode(text), offset);
for (const [offset, n] of [
  [4, 36 + pcm.length],
  [16, 16],
  [24, rate],
  [28, rate * 2],
  [40, pcm.length],
])
  header.setUint32(offset, n, true);
for (const [offset, n] of [
  [20, 1],
  [22, 1],
  [32, 2],
  [34, 16],
])
  header.setUint16(offset, n, true);
wav.set(pcm, 44);
const recording = new Blob([wav]);
const rows = [
  { start: 0, end: 1, actions: ["keep", "keep", "keep"] },
  { start: 1, end: 3, actions: ["keep", "remove", "mute"] },
  { start: 3, end: 4, actions: ["keep", "keep", "tone"] },
];
async function samples(plan, index) {
  const result = await preview(recording, plan, index);
  return new Uint8Array(
    execFileSync(
      "ffmpeg",
      ["-v", "error", "-i", "pipe:0", "-f", "s16le", "pipe:1"],
      { input: new Uint8Array(await result.arrayBuffer()) },
    ),
  );
}
test("each audience gets an independent playable mix", async () => {
  assert.deepEqual(await samples(rows, 0), pcm);
  const cut = await samples(rows, 1);
  assert.equal(duration(rows, 1), 2);
  assert.deepEqual(cut.slice(0, rate * 2), pcm.slice(0, rate * 2));
  assert.deepEqual(cut.slice(rate * 2), pcm.slice(6 * rate));
  const masked = await samples(rows, 2);
  assert.equal(masked.length, pcm.length);
  assert.equal(masked.slice(2 * rate, 6 * rate).some(Boolean), false);
  const tone = new Int16Array(masked.slice(6 * rate).buffer);
  assert.equal(
    tone.filter((value, i) => value > 0 && tone[i - 1] <= 0).length,
    880,
  );
});
test("fully cut audio matches the one-second silent export convention", async () => {
  const plan = [{ start: 0, end: 4, actions: ["remove"] }];
  const silent = await samples(plan, 0);
  assert.equal(duration(plan, 0), 1);
  assert.equal(silent.length, 2 * rate);
  assert.equal(silent.some(Boolean), false);
});
test("missing decisions and uncovered audio fail closed", async () => {
  await assert.rejects(preview(recording, rows, 3));
  await assert.rejects(preview(recording, rows.slice(1), 1));
  await assert.rejects(preview(recording, rows.slice(0, 2), 1));
  await assert.rejects(preview(source, rows, 1));
});
