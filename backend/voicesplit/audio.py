"""One exact sample clock for analysis, listening checks and export."""

import io
import json
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

RATE = 48000
MAX_SECONDS = 15 * 60
MAX_BYTES = 64 * 1024 * 1024


class Problem(Exception):
    """Only fixed, user-safe errors may cross the API boundary."""


def run(cmd, input_data=None):
    try:
        return subprocess.run(
            cmd, input=input_data, capture_output=True, check=True, timeout=120
        ).stdout
    except (OSError, subprocess.SubprocessError):
        raise Problem(
            "Audio processing failed. Check the file and FFmpeg installation."
        ) from None


def ffmpeg(*args, input_data=None):
    return run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *args],
        input_data,
    )


def normalize(source: Path, dest: Path):
    # Allow only local audio containers, never remote resources or playlist formats.
    options = ["-protocol_whitelist", "file", "-format_whitelist", "mp3,wav,mov"]
    streams = json.loads(
        run(
            ["ffprobe", "-v", "error", *options, "-show_streams", "-of", "json", source]
        )
    )["streams"]
    if sum(s["codec_type"] == "audio" for s in streams) != 1 or any(
        s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")
        for s in streams
    ):
        raise Problem("Choose a single audio track without video.")
    ffmpeg(
        *options,
        "-i",
        source,
        "-map",
        "0:a:0",
        "-map_metadata",
        "-1",
        "-ac",
        "1",
        "-ar",
        str(RATE),
        "-t",
        str(MAX_SECONDS + 1),
        "-c:a",
        "pcm_s16le",
        dest,
    )
    if not 0 < frames(dest) <= MAX_SECONDS * RATE:
        raise Problem("Choose a recording between 0 and 15 minutes long.")


def frames(path):
    with wave.open(str(path), "rb") as wav:
        return wav.getnframes()


def chunks(path):
    """Use the quietest 100ms near 27s when a REST request would exceed 29s."""
    with wave.open(str(path), "rb") as wav:
        start = 0
        while start < wav.getnframes():
            wav.setpos(start)
            data = np.frombuffer(wav.readframes(29 * RATE), dtype="<i2")
            if start + len(data) < wav.getnframes():
                window = RATE // 10
                energy = np.mean(
                    data[25 * RATE :].astype(float).reshape(-1, window) ** 2, axis=1
                )
                data = data[: 25 * RATE + int(energy.argmin()) * window + window // 2]
            pcm = ffmpeg(
                "-f",
                "s16le",
                "-ar",
                str(RATE),
                "-ac",
                "1",
                "-i",
                "pipe:0",
                "-ar",
                "16000",
                "-f",
                "s16le",
                "pipe:1",
                input_data=data.tobytes(),
            )
            # FFmpeg cannot finalize a WAV size on a pipe. Write a seekable header
            # so the speech API sees a valid duration even for the final chunk.
            buf = io.BytesIO()
            with wave.open(buf, "wb") as part:
                part.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                part.writeframes(pcm)
            yield start, start + len(data), buf.getvalue()
            start += len(data)


def render(source, output, spans):
    """Each (start_sample, end_sample, action) must cover its range exactly once."""
    pos = expected = 0
    filters = []
    for start, end, action in spans:
        if start != pos or end <= start:
            raise Problem("Non-contiguous edit plan.")
        pos = end
        length = end - start
        if action == "remove":
            continue
        if action == "keep":
            spec = f"[0:a]atrim=start_sample={start}:end_sample={end}"
        elif action == "mute":
            spec = f"anullsrc=r={RATE}:cl=mono,atrim=end_sample={length}"
        elif action == "tone":
            spec = f"sine=frequency=880:sample_rate={RATE},atrim=end_sample={length}"
        else:
            raise Problem("Unknown edit action.")
        expected += length
        filters.append(f"{spec},asetpts=PTS-STARTPTS[a{len(filters)}]")
    if pos != frames(source):
        raise Problem("Edit plan does not cover the recording.")
    # A fully cut recording has no decodable audio. Return 1s of silence.
    if not filters:
        expected = RATE
        filters.append(f"anullsrc=r={RATE}:cl=mono,atrim=end_sample={RATE}[a0]")
    concat = (
        "".join(f"[a{i}]" for i in range(len(filters)))
        + f"concat=n={len(filters)}:v=0:a=1[out]"
    )
    with TemporaryDirectory(dir=output.parent) as tmp:
        graph = Path(tmp) / "edit.ffgraph"
        graph.write_text(";\n".join([*filters, concat]))
        ffmpeg(
            "-i",
            source,
            "-filter_complex_script",
            graph,
            "-map",
            "[out]",
            "-map_metadata",
            "-1",
            "-c:a",
            "pcm_s16le",
            output,
        )
    if frames(output) != expected:
        output.unlink(missing_ok=True)
        raise Problem("Export length mismatch. Review the timestamps.")
