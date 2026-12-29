import json
import math
import os
from hashlib import sha256
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .audio import RATE, Problem, chunks

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def request(path, **kwargs):
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise Problem("Set SARVAM_API_KEY in backend/.env and restart the server.")
    try:
        r = httpx.post(
            "https://api.sarvam.ai/" + path,
            headers={"api-subscription-key": key},
            timeout=120,
            **kwargs,
        )
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        raise Problem(
            f"Sarvam returned HTTP {e.response.status_code}. Check model access, credits and API key."
        ) from None
    except (ValueError, httpx.HTTPError):
        raise Problem(
            "Could not read a response from Sarvam. Retry the operation."
        ) from None


def timed_words(response, offset, limit):
    if not isinstance(response, dict) or not isinstance(
        response.get("transcript"), str
    ):
        raise Problem("Saaras did not return a transcript.")
    raw = response.get("words") or []
    if not raw and response["transcript"].strip():
        raise Problem("Saaras returned speech without word timestamps.")
    result = []
    previous = offset
    for word in raw:
        try:
            a, b, text = word["start"], word["end"], word["text"]
            if not (
                math.isfinite(a)
                and math.isfinite(b)
                and isinstance(text, str)
                and text.strip()
            ):
                raise ValueError
            start = offset + round(a * RATE)
            end = offset + round(b * RATE)
            if (
                start < previous
                or end <= start
                or end > limit + RATE // 100
                or start >= limit
            ):
                raise ValueError
            result.append(dict(start=start, end=min(end, limit), text=text.strip()))
            previous = result[-1]["end"]
        except (TypeError, ValueError, KeyError, OverflowError):
            raise Problem(
                "Missing, overlapping or invalid word timestamps. Check the recording."
            ) from None
    return result


def transcribe(path, cache, progress=lambda message: None):
    words = []
    gaps = []
    for i, (offset, limit, data) in enumerate(chunks(path)):
        progress(f"Transcribing part {i + 1} at {offset / RATE:.1f}s")
        digest = sha256(data).digest()
        if digest not in cache:
            response = request(
                "speech-to-text",
                files={"file": ("part.wav", data, "audio/wav")},
                data={
                    "model": "saaras:v4",
                    "mode": "codemix",
                    "language_code": "unknown",
                    "timestamp_granularity": "word",
                },
            )
            timed_words(response, 0, limit - offset)
            cache[digest] = response
        part = timed_words(cache[digest], offset, limit)
        if not part:
            gaps.append(round(offset / RATE, 3))
        words.extend(part)
    return words, gaps


def phrases(words):
    groups = []
    for word in words:
        if (
            not groups
            or word["start"] - groups[-1]["end"] > 0.55 * RATE
            or groups[-1]["text"].endswith((".", "!", "?", "।", ";"))
            or word["end"] - groups[-1]["start"] > 7 * RATE
        ):
            groups.append(dict(id=len(groups), **word))
        else:
            groups[-1]["end"] = word["end"]
            groups[-1]["text"] += " " + word["text"]
    return groups


def display(group):
    return {
        **group,
        "start": round(group["start"] / RATE, 4),
        "end": round(group["end"] / RATE, 4),
    }


def chat(prompt, payload):
    body = request(
        "v2/chat/completions",
        json={
            "model": "sarvam-105b",
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        },
    )
    try:
        return json.loads(body["choices"][0]["message"]["content"])
    except (TypeError, KeyError, IndexError, ValueError):
        raise Problem(
            "Sarvam returned an unreadable decision. Retry the analysis."
        ) from None
