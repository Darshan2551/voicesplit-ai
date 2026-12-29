import { useEffect, useState } from "react";
import {
  ArrowRightLeft,
  ChevronLeft,
  ChevronRight,
  Headphones,
} from "lucide-react";
import { Action, Audience, Row, label, clock } from "./studio";
import { preview, duration } from "./preview";
import Wave from "./Wave";
import styles from "./Compare.module.css";

const colors = {
  keep: "#63d9ba",
  remove: "#ff8e77",
  mute: "#a0a9cb",
  tone: "#ffcf73",
};
const different = (row: Row) => new Set(row.actions).size > 1;
type Props = {
  rows: Row[];
  audiences: Audience[];
  index: number;
  disabled: boolean;
  select: (i: number) => void;
  edit: (i: number, changes: Partial<Row>) => void;
};

export function Compare({
  rows,
  audiences,
  index,
  select,
  edit,
  disabled,
}: Props) {
  const pending = rows.filter((r) => r.review_required);
  const [at, focus] = useState(() =>
    pending.length
      ? rows.indexOf(pending[0])
      : Math.max(0, rows.findIndex(different)),
  );
  const current = Math.min(at, rows.length - 1);
  const row = rows[current];
  const following = [...rows.slice(current + 1), ...rows.slice(0, current)];
  const next = following.find(different);
  const nextReview = following.find((r) => r.review_required);
  const total = rows[rows.length - 1].end;
  function change(i: number, action: Action) {
    select(i);
    edit(current, {
      actions: row.actions!.map((a, j) => (j === i ? action : a)),
    });
  }
  return (
    <fieldset className={styles.panel} disabled={disabled}>
      <div className={styles.top}>
        <strong>
          <Headphones />
          Audience comparison
        </strong>
        <div className={styles.legend}>
          {(Object.keys(colors) as Action[]).map((key) => (
            <span key={key}>
              <i style={{ background: colors[key] }} />
              {label[key]}
            </span>
          ))}
        </div>
      </div>
      <p>
        Select a track to hear its mix or tap a section to compare the same
        phrase across audiences.
      </p>
      {pending.length > 0 && (
        <div role="status" className={styles.review}>
          <div>
            <strong>
              {pending.length}{" "}
              {pending.length === 1 ? "phrase needs" : "phrases need"} manual
              review
            </strong>
            <div>
              AI decisions were incomplete after retry. These phrases default to
              redaction for everyone. Listen before choosing Keep.
            </div>
          </div>
          {nextReview && (
            <button onClick={() => focus(rows.indexOf(nextReview))}>
              Next review <ChevronRight />
            </button>
          )}
        </div>
      )}
      {audiences.map((person, i) => {
        const seconds = duration(rows, i);
        return (
          <div key={i} className={styles.track} data-active={index === i}>
            <button
              type="button"
              className={styles.name}
              aria-pressed={index === i}
              onClick={() => select(i)}
            >
              <b>{person.name}</b>
              <small>
                {rows.filter((r) => r.actions?.[i] !== "keep").length} flagged ·{" "}
                {clock(Math.round(seconds))}
              </small>
            </button>
            <div
              className={styles.strip}
              role="group"
              aria-label={person.name + " timeline"}
            >
              {rows.map((r, j) => (
                <button
                  type="button"
                  key={r.id}
                  tabIndex={j === current ? 0 : -1}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
                      e.preventDefault();
                      const step = e.key === "ArrowRight" ? 1 : -1;
                      const to = Math.min(
                        rows.length - 1,
                        Math.max(0, j + step),
                      );
                      focus(to);
                      select(i);
                      (
                        e.currentTarget.parentElement?.children[
                          to
                        ] as HTMLElement
                      )?.focus();
                    }
                  }}
                  aria-label={
                    person.name +
                    " phrase " +
                    (j + 1) +
                    " " +
                    label[r.actions![i]]
                  }
                  title={clock(r.start) + " · " + label[r.actions![i]]}
                  style={{
                    width: (100 * (r.end - r.start)) / total + "%",
                    background: colors[r.actions![i]],
                  }}
                  onClick={() => {
                    select(i);
                    focus(j);
                  }}
                />
              ))}
              <span
                style={{
                  left: (100 * row.start) / total + "%",
                  width: (100 * (row.end - row.start)) / total + "%",
                }}
              />
            </div>
            <select
              aria-label={person.name + " decision for phrase " + (current + 1)}
              value={row.actions![i]}
              onChange={(e) => change(i, e.target.value as Action)}
            >
              {Object.entries(label).map(([k, v]) => (
                <option value={k} key={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
        );
      })}
      <div className={styles.controls}>
        <button
          aria-label="Previous phrase"
          disabled={!current}
          onClick={() => focus(current - 1)}
        >
          <ChevronLeft />
        </button>
        <span>
          Phrase {current + 1} / {rows.length}
        </span>
        <button
          aria-label="Next phrase"
          disabled={current === rows.length - 1}
          onClick={() => focus(current + 1)}
        >
          <ChevronRight />
        </button>
        {next && (
          <button
            className={styles.jump}
            onClick={() => focus(rows.indexOf(next))}
          >
            <ArrowRightLeft />
            Next difference
          </button>
        )}
      </div>
      <div className={styles.quote} aria-live="polite">
        <small>
          {clock(row.start)} – {clock(row.end)} ·{" "}
          {row.review_required
            ? "Manual review required"
            : row.category + " · " + row.sensitivity + " sensitivity"}
        </small>
        <div>{row.text || "Untranscribed interval"}</div>
      </div>
    </fieldset>
  );
}

// Only local drafts use this player. Verified files always come from the server.
export function Draft({
  source,
  rows,
  index,
  name,
}: {
  source: Blob;
  rows: Row[];
  index: number;
  name: string;
}) {
  const [url, setUrl] = useState("");
  const [error, fail] = useState(false);
  const plan = JSON.stringify(
    rows.map((r) => ({
      start: r.start,
      end: r.end,
      actions: [r.actions![index]],
    })),
  );
  useEffect(() => {
    let live = true,
      objectUrl = "";
    setUrl("");
    fail(false);
    preview(source, JSON.parse(plan), 0)
      .then((blob) => {
        if (live) {
          objectUrl = URL.createObjectURL(blob);
          setUrl(objectUrl);
        }
      })
      .catch(() => {
        if (live) fail(true);
      });
    return () => {
      live = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [source, plan]);
  if (error)
    return (
      <p className="warning">
        Local preview unavailable. Build and verify to hear the server export.
      </p>
    );
  return (
    <div>
      {url ? (
        <Wave name={name + " · Draft"} url={url} />
      ) : (
        <p>Preparing local preview…</p>
      )}
      <small>Local preview only. Build &amp; verify before sharing.</small>
    </div>
  );
}
