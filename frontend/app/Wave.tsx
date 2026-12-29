import { useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import { Pause, Play } from "lucide-react";
import { clock, Row } from "./studio";

type Props = {
  url: string;
  name: string;
  rows?: Row[];
  index?: number;
  cue?: Row;
};
let playing: WaveSurfer | undefined;
export default function Wave({ url, name, rows = [], index = 0, cue }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const player = useRef<WaveSurfer | null>(null);
  const [active, setActive] = useState(false),
    [time, setTime] = useState(0),
    [length, setLength] = useState(0),
    [error, setError] = useState(false);
  useEffect(() => {
    setLength(0);
    setTime(0);
    setActive(false);
    setError(false);
    const p = WaveSurfer.create({
      container: host.current!,
      waveColor: "#b8bfe1",
      progressColor: "#4945cc",
      cursorColor: "#353096",
      height: 68,
      barWidth: 2,
      barGap: 2,
      barRadius: 2,
    });
    player.current = p;
    p.on("ready", setLength);
    p.on("play", () => {
      if (playing !== p) playing?.pause();
      playing = p;
      setActive(true);
    });
    p.on("pause", () => setActive(false));
    p.on("timeupdate", setTime);
    p.on("error", () => setError(true));
    let alive = true;
    p.load(url).catch(() => {
      if (alive) setError(true);
    });
    return () => {
      alive = false;
      if (playing === p) playing = undefined;
      p.destroy();
      player.current = null;
    };
  }, [url]);
  useEffect(() => {
    if (cue && length) player.current?.play(cue.start, cue.end).catch(() => {});
  }, [cue, length]);
  return (
    <div className="wave">
      <div className="flex justify-between items-center gap-3">
        <strong className="truncate">{name}</strong>
        <span className="mono shrink-0">
          {clock(time)} / {clock(length)}
        </span>
      </div>
      <div className="flex gap-4 items-center mt-3">
        <button
          className="play"
          aria-label={(active ? "Pause " : "Play ") + name}
          disabled={!length}
          onClick={() =>
            player.current?.playPause().catch(() => setError(true))
          }
        >
          {active ? <Pause /> : <Play />}
        </button>
        <div className="relative flex-1 min-w-0">
          <div ref={host} />
          {length > 0 &&
            rows.map(
              (r) =>
                r.actions &&
                r.actions[index] !== "keep" && (
                  <span
                    key={r.id}
                    className="mark"
                    style={{
                      left: (100 * r.start) / length + "%",
                      width: (100 * (r.end - r.start)) / length + "%",
                    }}
                  />
                ),
            )}
        </div>
      </div>
      {error && (
        <p className="warning">
          Browser preview unavailable. Try a WAV recording.
        </p>
      )}
    </div>
  );
}
