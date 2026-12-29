import type { Action, Row } from "./studio";

const rate = 48000;
type Interval = Pick<Row, "start" | "end" | "actions">;

// /audio/-1 is the normalized FFmpeg source. Skip metadata chunks like LIST.
async function pcm(source: Blob) {
  const buf = await source.slice(0, 65536).arrayBuffer();
  const view = new DataView(buf);
  const tag = (i: number) => String.fromCharCode(...new Uint8Array(buf, i, 4));
  if (tag(0) !== "RIFF" || tag(8) !== "WAVE") throw Error("Invalid WAV");
  let valid = false;
  for (let i = 12; i + 8 <= view.byteLength;) {
    const bytes = view.getUint32(i + 4, true);
    const start = i + 8;
    if (tag(i) === "fmt ") {
      valid =
        bytes >= 16 &&
        view.getUint16(start, true) === 1 &&
        view.getUint16(start + 2, true) === 1 &&
        view.getUint32(start + 4, true) === rate &&
        view.getUint16(start + 14, true) === 16;
    }
    if (
      tag(i) === "data" &&
      valid &&
      bytes % 2 === 0 &&
      start + bytes <= source.size
    )
      return source.slice(start, start + bytes);
    i = start + bytes + (bytes % 2);
  }
  throw Error("Unsupported PCM format");
}

function header(size: number) {
  const v = new DataView(new ArrayBuffer(44));
  v.setUint32(0, 0x52494646); // RIFF
  v.setUint32(4, size + 36, true);
  v.setUint32(8, 0x57415645); // WAVE
  v.setUint32(12, 0x666d7420); // fmt
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  v.setUint32(36, 0x64617461); // data
  v.setUint32(40, size, true);
  return v;
}

// Reuse one second of masking audio and slice the source without decoding a
// second full-length recording into memory on a phone.
function mask(tone: boolean) {
  const samples = new DataView(new ArrayBuffer(rate * 2));
  if (tone)
    for (let i = 0; i < rate; i++)
      samples.setInt16(
        i * 2,
        Math.round(4095 * Math.sin((2 * Math.PI * 880 * i) / rate)),
        true,
      );
  return new Blob([samples]);
}
export function duration(rows: Interval[], audience: number) {
  return (
    rows.reduce(
      (total, r) =>
        total + (r.actions?.[audience] === "remove" ? 0 : r.end - r.start),
      0,
    ) || 1
  );
}

export async function preview(
  source: Blob,
  rows: Interval[],
  audience: number,
) {
  const data = await pcm(source);
  const parts: Blob[] = [];
  const masks: Partial<Record<Action, Blob>> = {};
  let pos = 0;
  for (const row of rows) {
    const start = Math.round(row.start * rate);
    const end = Math.min(data.size / 2, Math.round(row.end * rate));
    if (start !== pos || !Number.isSafeInteger(end) || end <= start)
      throw Error("Invalid timing");
    const action = row.actions?.[audience];
    if (action === "keep") parts.push(data.slice(start * 2, end * 2));
    else if (action === "mute" || action === "tone") {
      const block = (masks[action] ??= mask(action === "tone"));
      for (let i = start; i < end; i += rate)
        parts.push(block.slice(0, (end - i) * 2));
    } else if (action !== "remove") throw Error("Missing decision");
    pos = end;
  }
  // API timestamps are rounded to 0.1 ms. Never append unreviewed tail audio.
  if (Math.abs(pos - data.size / 2) > 3) throw Error("Incomplete edit plan");
  if (!parts.length) parts.push(mask(false));
  const size = parts.reduce((n, p) => n + p.size, 0);
  return new Blob([header(size), ...parts], { type: "audio/wav" });
}
