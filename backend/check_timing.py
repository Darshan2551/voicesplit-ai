"""Produce private, sample-accurate listening checks for a real recording."""

from argparse import ArgumentParser
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from voicesplit.audio import Problem, RATE, ffmpeg, frames, normalize
from voicesplit.speech import display, phrases, transcribe


def check(source, out):
    with TemporaryDirectory() as temp:
        audio = Path(temp) / "original.wav"
        normalize(source, audio)
        words, gaps = transcribe(audio, {}, print)
        if not words:
            raise Problem("No timed speech detected.")
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        page = [
            '<meta charset="utf-8"><title>VoiceSplit timing audit</title>',
            "<style>body{font:18px system-ui;max-width:900px;margin:3rem auto}article{padding:1rem;border-bottom:1px solid #bbb}audio{vertical-align:middle}</style>",
            "<h1>VoiceSplit timing audit</h1><p>Compare each exact cut with 400 ms of context on each side. Listen for lost or extra words, especially at language switches.</p>",
        ]
        for start in gaps:
            page.append(
                f"<p>Review the source at {start}s. No speech was returned for this part.</p>"
            )
        for phrase in phrases(words):
            row = display(phrase)
            page.append(
                f"<article><b>{row['start']}–{row['end']} s</b> · {escape(row['text'])}<p>"
            )
            for label, pad in [("Exact", 0), ("Context", int(0.4 * RATE))]:
                a = max(0, phrase["start"] - pad)
                b = min(frames(audio), phrase["end"] + pad)
                dest = out / f"{phrase['id']}-{label}.wav"
                ffmpeg(
                    "-i", audio, "-af", f"atrim=start_sample={a}:end_sample={b}", dest
                )
                if frames(dest) != b - a:
                    raise Problem("FFmpeg cut length mismatch.")
                page.append(
                    f'{label} <audio controls preload="none" src="{dest.name}"></audio> '
                )
            page.append(
                '</p><label><input type="checkbox"> I heard the full phrase and no adjacent words</label></article>'
            )
        (out / "index.html").write_text("".join(page), encoding="utf-8")
        print(
            f"Open {out}/index.html locally for listening. Delete this private folder afterwards."
        )


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("recording", type=Path)
    args = parser.parse_args()
    try:
        check(args.recording, Path(__file__).parent / "audit")
    except FileExistsError:
        parser.error("Move or delete the previous audit folder first.")
    except Problem as e:
        parser.error(str(e))
