"use client";
import { useState, useRef, useEffect } from "react";
import { motion } from "framer-motion";
import {
  AudioLines,
  FileAudio,
  ArrowRight,
  Download,
  Play,
  Check,
  LoaderCircle,
  Scissors,
  ChevronDown,
  Trash2,
  ShieldCheck,
  Users,
  Upload,
  Mic,
  Square,
  Globe,
  BriefcaseBusiness,
  Info,
} from "lucide-react";
import {
  api,
  Action,
  Audience,
  Output,
  Result,
  Row,
  label,
  request,
  clock,
} from "./studio";
import Wave from "./Wave";
import { Compare, Draft } from "./Compare";

function Illustration() {
  return (
    <svg className="illustration" viewBox="0 0 480 180" fill="none" aria-hidden>
      <defs>
        <pattern id="grid" width="14" height="14" patternUnits="userSpaceOnUse">
          <circle cx="3" cy="3" r="1" fill="#dad9e9" />
        </pattern>
      </defs>
      <rect width="480" height="180" fill="url(#grid)" />
      {["#5954d6", "#148377", "#dc7046"].map((c, k) => (
        <g key={k}>
          <path
            d={
              "M153 90 C215 90 202 " +
              (30 + k * 60) +
              " 263 " +
              (30 + k * 60) +
              " H420"
            }
            stroke={c}
            strokeWidth="1.5"
          />
          {Array.from({ length: 34 }, (_, i) => {
            const h =
              2 +
              Math.pow(Math.sin(i * 0.37 + k), 2) *
                16 *
                (0.3 + 0.7 * Math.abs(Math.sin(i * 31)));
            return (
              <path
                key={i}
                d={"M" + (267 + 4 * i) + " " + (30 + 60 * k - h) + "v" + 2 * h}
                stroke={c}
                strokeWidth="2.6"
                strokeLinecap="round"
              />
            );
          })}
          <rect
            x="416"
            y={10 + 60 * k}
            width="40"
            height="40"
            rx="13"
            fill="#fff"
            stroke={c}
            strokeOpacity=".45"
          />
          {k === 0 ? (
            <Users x={426} y={20} width="20" height="20" color={c} />
          ) : k === 1 ? (
            <BriefcaseBusiness
              x={426}
              y={80}
              width="20"
              height="20"
              color={c}
            />
          ) : (
            <Globe x={426} y={140} width="20" height="20" color={c} />
          )}
        </g>
      ))}
      {Array.from({ length: 35 }, (_, i) => {
        const h =
          3 +
          Math.pow(Math.sin(i * 0.23), 2) *
            36 *
            (0.42 + 0.58 * Math.abs(Math.sin(i * 3.94)));
        return (
          <path
            key={i}
            d={"M" + (13 + 4 * i) + " " + (90 - h) + "v" + 2 * h}
            stroke="#202046"
            strokeWidth="2.8"
            strokeLinecap="round"
          />
        );
      })}
      <circle
        cx="168"
        cy="90"
        r="7"
        fill="#5954d6"
        stroke="white"
        strokeWidth="3"
      />
    </svg>
  );
}
function useURL(blob?: Blob) {
  const [url, set] = useState("");
  useEffect(() => {
    if (!blob) {
      set("");
      return;
    }
    const u = URL.createObjectURL(blob);
    set(u);
    return () => URL.revokeObjectURL(u);
  }, [blob]);
  return url;
}
function Export({ entry, token }: { entry: Output; token: string }) {
  const [blob, set] = useState<Blob>(),
    [error, fail] = useState(false);
  const url = useURL(blob);
  useEffect(() => {
    let live = true;
    request("/audio/" + entry.index, token)
      .then((r) => r.blob())
      .then((b) => live && set(b))
      .catch(() => live && fail(true));
    return () => {
      live = false;
    };
  }, [token, entry]);
  return (
    <div className="export">
      {url ? (
        <Wave name={entry.name} url={url} />
      ) : (
        <p>
          {error ? "Could not retrieve export." : "Loading " + entry.name + "…"}
        </p>
      )}
      {entry.warnings.length ? (
        <div className="warning">
          <b>Manual review required</b>
          {entry.warnings.map((w, i) => (
            <p key={i}>{w}</p>
          ))}
        </div>
      ) : (
        <p className="notice">No matches detected. Listen before sharing.</p>
      )}
      {url && (
        <a className="secondary" href={url} download={entry.name + ".wav"}>
          <Download /> Download WAV
        </a>
      )}
    </div>
  );
}
function Policies({
  people,
  change,
}: {
  people: Audience[];
  change: (a: Audience[]) => void;
}) {
  function update(i: number, fields: Partial<Audience>) {
    change(people.map((a, n) => (n === i ? { ...a, ...fields } : a)));
  }
  return (
    <div className="overflow-x-auto">
      <table>
        <thead>
          <tr>
            <th>Category</th>
            {people.map((a, i) => (
              <th key={i}>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    aria-label={"Include " + a.name}
                    checked={a.enabled}
                    onChange={() => update(i, { enabled: !a.enabled })}
                  />
                  <input
                    aria-label={"Audience " + (i + 1)}
                    value={a.name}
                    maxLength={50}
                    onChange={(e) => update(i, { name: e.target.value })}
                  />
                </div>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.keys(people[0]?.rules || {}).map((c) => (
            <tr key={c}>
              <td>{c}</td>
              {people.map((a, i) => (
                <td key={i}>
                  <button
                    className={"rule " + a.rules[c]}
                    disabled={!a.enabled}
                    aria-label={a.name + " " + c + " " + a.rules[c]}
                    onClick={() =>
                      update(i, {
                        rules: {
                          ...a.rules,
                          [c]: a.rules[c] === "keep" ? "remove" : "keep",
                        },
                      })
                    }
                  >
                    {a.rules[c] === "keep" ? <Check /> : <Scissors />}
                    {a.rules[c]}
                  </button>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
async function toWav(blob: Blob) {
  const ctx = new AudioContext();
  let decoded: AudioBuffer;
  try {
    decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  } finally {
    await ctx.close();
  }
  const rate = 16000;
  const off = new OfflineAudioContext(
    1,
    Math.max(1, Math.ceil(decoded.duration * rate)),
    rate,
  );
  const source = off.createBufferSource();
  source.buffer = decoded;
  source.connect(off.destination);
  source.start();
  const pcm = (await off.startRendering()).getChannelData(0);
  const view = new DataView(new ArrayBuffer(44 + pcm.length * 2));
  const text = (at: number, value: string) => {
    for (let i = 0; i < value.length; i++) view.setUint8(at + i, value.charCodeAt(i));
  };
  text(0, "RIFF");
  view.setUint32(4, 36 + pcm.length * 2, true);
  text(8, "WAVE");
  text(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) {
    const sample = Math.max(-1, Math.min(1, pcm[i]));
    view.setInt16(44 + i * 2, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
  }
  return new File([view.buffer], `recording-${Date.now()}.wav`, {
    type: "audio/wav",
  });
}
export default function Studio() {
  const [people, setPeople] = useState<Audience[]>([]),
    [instruction, setInstruction] = useState(""),
    [mode, setMode] = useState<Action>("remove");
  const [locked, lock] = useState(false),
    [configured, configure] = useState<boolean>(),
    [key, setKey] = useState("");
  const [file, setFile] = useState<File>(),
    [source, setSource] = useState<Blob>(),
    [token, setToken] = useState("");
  const [recording, setRecording] = useState(false),
    [seconds, setSeconds] = useState(0);
  const recorder = useRef<MediaRecorder | undefined>(undefined),
    timer = useRef<number>(0),
    stream = useRef<MediaStream | undefined>(undefined);
  const [busy, stage] = useState(""),
    [error, fail] = useState(""),
    [message, progress] = useState(""),
    [rows, setRows] = useState<Row[]>([]);
  const [outputs, setOutputs] = useState<Output[]>([]),
    [index, choose] = useState(0),
    [cue, listen] = useState<Row>();
  const input = useRef<HTMLInputElement>(null),
    help = useRef<HTMLDialogElement>(null),
    review = useRef<HTMLElement>(null);
  const active = people.filter((a) => a.enabled),
    ready = !!rows[0]?.actions,
    url = useURL(source || file);
  const valid =
    active.length > 0 &&
    active.every((a) => a.name.trim()) &&
    new Set(active.map((a) => a.name.trim().toLowerCase())).size ===
      active.length;
  const [drag, dragging] = useState(false);
  useEffect(() => {
    request("/config")
      .then((r) => r.json())
      .then((c) => {
        setPeople(c.audiences.map((a: Audience) => ({ ...a, enabled: true })));
        configure(c.configured);
        lock(c.locked);
      })
      .catch(() =>
        fail(
          "Could not reach the VoiceSplit API. Start the backend and reload.",
        ),
      );
  }, []);
  function pick(f?: File) {
    if (!f || token || busy) return;
    if (
      !/\.(mp3|m4a|wav)$/i.test(f.name) ||
      !f.size ||
      f.size > 64 * 1024 * 1024
    ) {
      fail("Choose a WAV, MP3 or M4A up to 64 MiB.");
      return;
    }
    fail("");
    setFile(f);
  }
  async function startRecording() {
    if (token || busy || recording) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      fail("This browser cannot record audio. Upload a file instead.");
      return;
    }
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.current = media;
      const chunks: Blob[] = [];
      const rec = new MediaRecorder(media);
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      rec.onstop = async () => {
        media.getTracks().forEach((t) => t.stop());
        try {
          pick(await toWav(new Blob(chunks, { type: rec.mimeType || "audio/webm" })));
        } catch {
          fail("Could not prepare the recording. Try again.");
        }
      };
      recorder.current = rec;
      fail("");
      setSeconds(0);
      setRecording(true);
      rec.start();
      timer.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      fail("Microphone access was blocked. Allow the microphone and try again.");
    }
  }
  function stopRecording() {
    if (timer.current) {
      clearInterval(timer.current);
      timer.current = 0;
    }
    setRecording(false);
    if (recorder.current && recorder.current.state !== "inactive")
      recorder.current.stop();
  }
  useEffect(() => {
    if (recording && seconds >= 900) stopRecording();
  }, [recording, seconds]);
  useEffect(
    () => () => {
      if (timer.current) clearInterval(timer.current);
      if (recorder.current && recorder.current.state !== "inactive")
        recorder.current.stop();
      stream.current?.getTracks().forEach((t) => t.stop());
    },
    [],
  );
  function invalidate() {
    setRows(rows.map((r) => ({ ...r, actions: undefined })));
    setOutputs([]);
    choose(0);
    listen(undefined);
  }
  function edit(i: number, fields: Partial<Row>) {
    setOutputs([]);
    setRows(rows.map((r, j) => (i === j ? { ...r, ...fields } : r)));
  }
  async function poll(id: string) {
    while (true) {
      const state: Result = await (await request("/session", id)).json();
      if (state.stage === "idle") return state;
      stage(state.stage);
      progress(state.message);
      await new Promise((r) => setTimeout(r, 950));
    }
  }
  async function run(exporting = false) {
    if (!file || busy) return;
    fail("");
    progress("");
    setOutputs([]);
    listen(undefined);
    let id = token;
    try {
      if (!id) {
        stage("upload");
        const body = new FormData();
        body.append("file", file);
        id = (
          await (
            await request("/sessions", "", {
              method: "POST",
              body,
              headers: { "X-Studio-Key": key },
            })
          ).json()
        ).token;
        setToken(id);
      } else if (!rows.length) {
        stage("transcribe");
        await request("/transcribe", id, { method: "POST" });
      }
      if (!rows.length) {
        const state = await poll(id);
        if (state.error) throw Error(state.error);
        setRows(state.rows);
      }
      if (!source) setSource(await (await request("/audio/-1", id)).blob());
      stage(exporting ? "edit" : "detect");
      const data = exporting
        ? {
            actions: rows.map((r) => r.actions),
            reasons: rows.map((r) => r.reason),
          }
        : {
            instruction,
            mode,
            audiences: active.map(({ name, rules }) => ({ name, rules })),
          };
      await request(exporting ? "/export" : "/analyze", id, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      const state = await poll(id);
      if (state.error) throw Error(state.error);
      // On a partial retry of the same plan, keep local edits to resolved rows.
      const resuming = !exporting && ready && rows.some(r => r.review_required);
      setRows(resuming ? state.rows.map((row, i) => {
        const previous = rows[i];
        return previous?.id === row.id && !previous.review_required && !row.review_required
          ? { ...row, actions: previous.actions, reason: previous.reason }
          : row;
      }) : state.rows);
      setOutputs(state.outputs);
      choose(0);
      requestAnimationFrame(() =>
        review.current?.scrollIntoView({ behavior: "smooth" }),
      );
    } catch (e) {
      fail(e instanceof Error ? e.message : "Request failed. Try again.");
    } finally {
      stage("");
      progress("");
    }
  }
  async function reset() {
    if (token) {
      try {
        const r = await fetch(api + "/session", {
          method: "DELETE",
          headers: { Authorization: "Bearer " + token },
        });
        if (!r.ok && r.status !== 404) throw Error();
      } catch {
        fail("Could not confirm deletion. Retry when connected.");
        return;
      }
    }
    setSource(undefined);
    setToken("");
    setRows([]);
    setOutputs([]);
    setFile(undefined);
    choose(0);
    listen(undefined);
    fail("");
    setInstruction("");
    setKey("");
    if (input.current) input.current.value = "";
  }
  return (
    <>
      <header>
        <div className="wrap flex justify-between items-center">
          <div className="logo">
            <span>
              <AudioLines />
            </span>
            VoiceSplit <em>AI</em>
          </div>
          <button className="help" onClick={() => help.current?.showModal()}>
            <Info />
            How it works
          </button>
        </div>
      </header>
      <dialog ref={help}>
        <h2>Before you share</h2>
        <p>
          1. Upload or record audio you have permission to process. Saaras
          transcribes it and Sarvam 105B suggests edits.
        </p>
        <p>
          2. Adjust the rules and listen to the flagged phrases. Every choice
          can be changed.
        </p>
        <p>
          3. Build your files. We transcribe exports again to look for leaks.
          Always listen before sharing.
        </p>
        <button className="primary" onClick={() => help.current?.close()}>
          Got it
        </button>
      </dialog>
      <main className="wrap">
        {!token && (
          <div className="hero">
            <div>
              <div className="eyebrow">Multilingual audio editor</div>
              <h1>
                Record once.
                <br />
                <i>Share responsibly.</i>
              </h1>
              <p>
                Turn one conversation into separate recordings for your team,
                customers and the public.
              </p>
            </div>
            <Illustration />
          </div>
        )}
        <motion.section initial={{ y: 8 }} animate={{ y: 0 }} className="card">
          <fieldset disabled={!!busy}>
            <div className="grid md:grid-cols-2 gap-7">
              <div className="flex flex-col">
                <h2>
                  <span>01</span> Recording
                </h2>
                <input
                  ref={input}
                  hidden
                  type="file"
                  accept=".mp3,.wav,.m4a"
                  onChange={(e) => pick(e.target.files?.[0])}
                />
                {!file ? (
                  <>
                    <button
                      className={"drop " + (drag ? "drag" : "")}
                      onDragOver={(e) => {
                        e.preventDefault();
                        dragging(true);
                      }}
                      onDragLeave={() => dragging(false)}
                      onDrop={(e) => {
                        e.preventDefault();
                        dragging(false);
                        pick(e.dataTransfer.files[0]);
                      }}
                      onClick={() => input.current?.click()}
                    >
                      <span className="icon">
                        <Upload />
                      </span>
                      <b>
                        Drop audio here or <u>browse files</u>
                      </b>
                      <small>MP3, WAV or M4A · 64 MiB · 15 min max</small>
                    </button>
                    <div className="record">
                      {recording ? (
                        <button
                          className="rec live"
                          onClick={stopRecording}
                          aria-live="polite"
                        >
                          <Square />
                          Stop recording
                        </button>
                      ) : (
                        <button
                          className="rec"
                          onClick={startRecording}
                          disabled={!!token || !!busy}
                        >
                          <Mic />
                          Record audio
                        </button>
                      )}
                      <small>
                        {recording
                          ? clock(seconds) + " · recording, 15 min max"
                          : "Or record with your microphone"}
                      </small>
                    </div>
                  </>
                ) : (
                  <div className="file flex-1">
                    <div className="flex justify-between items-center mb-3">
                      <FileAudio />
                      <button className="help" onClick={reset}>
                        <Trash2 />
                        {token ? "Delete session" : "Remove"}
                      </button>
                    </div>
                    {url && <Wave url={url} name={file.name} />}
                  </div>
                )}
              </div>
              <div className="flex flex-col">
                <h2>
                  <span>02</span> Editing instructions
                </h2>
                <textarea
                  aria-label="Editing instructions"
                  maxLength={1500}
                  value={instruction}
                  onChange={(e) => {
                    setInstruction(e.target.value);
                    invalidate();
                  }}
                  placeholder="For example, hide phone numbers from everyone and remove pricing from the customer version."
                />
                <div className="flex items-center gap-3 mt-4 flex-wrap">
                  <strong>Redact with</strong>
                  <div className="modes">
                    {(["remove", "mute", "tone"] as Action[]).map((m) => (
                      <button
                        key={m}
                        aria-pressed={mode === m}
                        onClick={() => {
                          setMode(m);
                          invalidate();
                        }}
                      >
                        {label[m]}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
            <details className="policies">
              <summary>
                <h2>
                  <span>03</span> Audience rules
                </h2>
                <div className="ml-auto flex gap-2 items-center">
                  <small>{active.length} selected</small>
                  <ChevronDown />
                </div>
              </summary>
              <p>
                Rename audiences or toggle a rule. Instructions can add
                removals. Manual choices take priority.
              </p>
              <Policies
                people={people}
                change={(a) => {
                  setPeople(a);
                  invalidate();
                }}
              />
            </details>
            {!valid && people.length > 0 && (
              <p className="warning">
                Choose at least one audience and give each a unique name.
              </p>
            )}
            {locked && !token && (
              <input
                type="password"
                placeholder="Studio access key"
                aria-label="Studio access key"
                value={key}
                onChange={(e) => setKey(e.target.value)}
              />
            )}
            {configured === false && (
              <p className="warning">
                Local preview only. Set SARVAM_API_KEY in backend/.env and
                restart the API to analyze audio.
              </p>
            )}
            <div className="footer">
              <div className="privacy">
                <ShieldCheck />
                <small>
                  Audio and text go to Sarvam AI. Local session files expire
                  after 30 minutes of inactivity.
                </small>
              </div>
              <button
                className="primary"
                disabled={
                  !valid ||
                  !file ||
                  !configured ||
                  !instruction.trim() ||
                  (!token && locked && !key)
                }
                onClick={() => run()}
              >
                {ready && rows.some(r => r.review_required)
                  ? "Retry unresolved phrases"
                  : ready ? "Analyze again" : "Analyze recording"}
                <ArrowRight />
              </button>
            </div>
          </fieldset>
        </motion.section>
        {error && (
          <div role="alert" className="warning">
            {error}
          </div>
        )}
        {busy && (
          <div className="status" role="status">
            <LoaderCircle className="animate-spin" />
            <b className="capitalize">{busy}</b> {message}
          </div>
        )}
        {ready && (
          <section className="card" ref={review}>
            <div className="footer mb-5">
              <h2>Review edits</h2>
              <button
                className="primary"
                disabled={!!busy}
                onClick={() => run(true)}
              >
                {outputs.length ? "Rebuild" : "Build"} & verify {active.length}{" "}
                {active.length === 1 ? "version" : "versions"}
                <ArrowRight />
              </button>
            </div>
            <Compare
              rows={rows}
              audiences={active}
              index={index}
              disabled={!!busy}
              select={(i) => { choose(i); listen(undefined); }}
              edit={edit}
            />
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <Wave
                  name="Original recording"
                  url={url}
                  rows={rows}
                  index={index}
                  cue={cue}
                />
                <small>
                  Coral marks show proposed redactions for {active[index].name}.
                </small>
              </div>
              {outputs[index] ? (
                <Export key={index} entry={outputs[index]} token={token} />
              ) : source && !busy ? (
                <Draft key={index} source={source} rows={rows} index={index} name={active[index].name} />
              ) : null}
            </div>
            <p className="mt-6">
              Reviewing {active[index].name}. Play the original phrases to check their boundaries. Changing an edit clears previous downloads.
            </p>
            <fieldset disabled={!!busy} className="segments">
              {rows.map((r, i) => (
                <article key={r.id}>
                  <button className="time" onClick={() => listen({ ...r })}>
                    <Play />
                    {clock(r.start)} – {clock(r.end)}
                  </button>
                  <div className="min-w-0">
                    <div className="tags">
                      {r.review_required ? (
                        <span className="text-amber-800">Manual review required</span>
                      ) : (
                        <>{r.category} · {r.sensitivity} sensitivity</>
                      )}
                    </div>
                    <strong>{r.text || "Untranscribed interval"}</strong>
                    <input
                      aria-label={"Reason " + (i + 1)}
                      maxLength={600}
                      value={r.reason}
                      onChange={(e) => edit(i, { reason: e.target.value })}
                    />
                  </div>
                  <select
                    aria-label={"Decision " + (i + 1)}
                    className={r.actions![index]}
                    value={r.actions![index]}
                    onChange={(e) =>
                      edit(i, {
                        actions: r.actions!.map((a, j) =>
                          index === j ? (e.target.value as Action) : a,
                        ),
                      })
                    }
                  >
                    {Object.entries(label).map(([v, l]) => (
                      <option key={v} value={v}>
                        {l}
                      </option>
                    ))}
                  </select>
                </article>
              ))}
            </fieldset>
          </section>
        )}
        <footer>ಕನ್ನಡ　·　हिन्दी　·　English　 /　 Powered by Sarvam AI</footer>
      </main>
    </>
  );
}
