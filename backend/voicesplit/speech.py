import base64
import json
import math
import os
from hashlib import sha256
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .audio import RATE, Problem, chunks

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def gemini_key():
    return os.getenv("GEMINI_API_KEY", "").strip()


def provider():
    """Gemini is used for local testing; Sarvam when its key is set."""
    if gemini_key():
        return "gemini"
    if os.getenv("SARVAM_API_KEY", "").strip():
        return "sarvam"
    return ""


GEMINI_MODELS = [
    model.strip()
    for model in os.getenv(
        "GEMINI_MODEL", "gemini-3.1-flash-lite,gemini-3.6-flash,gemini-3.5-flash"
    ).split(",")
    if model.strip()
]


def gemini(body):
    """Try each configured model; busy, failed or garbled answers fall through."""
    busy = False
    for model in GEMINI_MODELS:
        for _ in range(2):
            try:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": gemini_key()},
                    json=body,
                    timeout=120,
                )
                if r.status_code in (429, 503):
                    busy = True
                    break
                r.raise_for_status()
                out = r.json()
                if out["candidates"][0]["content"]["parts"][0]["text"]:
                    return out
            except httpx.HTTPStatusError as e:
                raise Problem(
                    f"Gemini returned HTTP {e.response.status_code}. Check model access, quota and API key."
                ) from None
            except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError):
                continue
    raise Problem(
        "Gemini is busy right now. Try again in a minute."
        if busy
        else "No Gemini model is configured."
    )


class InvalidReply(Problem):
    """The model replied, but its output could not be parsed as JSON."""


def gemini_json(out):
    try:
        return json.loads(out["candidates"][0]["content"]["parts"][0]["text"])
    except (TypeError, KeyError, IndexError, ValueError):
        raise InvalidReply("Gemini returned an unreadable answer. Retry the operation.") from None


TRANSCRIBE = """Transcribe this audio clip exactly as spoken, in Kannada, Hindi, English or a
mix of them. Do not translate, summarise or correct the speech. Return JSON with key
words: every spoken word in order, each with text, start and end in seconds measured from
the beginning of this clip. Times must increase, never overlap and stay inside the clip.
Split on word boundaries; keep numbers as spoken."""

WORD_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "words": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "text": {"type": "STRING"},
                    "start": {"type": "NUMBER"},
                    "end": {"type": "NUMBER"},
                },
                "required": ["text", "start", "end"],
            },
        }
    },
    "required": ["words"],
}


def gemini_transcribe(data, seconds):
    out = gemini(
        {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "inline_data": {
                                "mime_type": "audio/wav",
                                "data": base64.b64encode(data).decode(),
                            }
                        },
                        {"text": TRANSCRIBE},
                    ],
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": WORD_SCHEMA,
                "temperature": 0,
                "thinkingConfig": {"thinkingBudget": 0},
            },
        }
    )
    raw = gemini_json(out).get("words") or []
    words = []
    previous = 0.0
    for item in raw:
        try:
            text = str(item["text"]).strip()
            start = max(float(item["start"]), previous)
            end = min(max(float(item["end"]), start), seconds)
        except (TypeError, ValueError, KeyError):
            continue
        if not text or end <= start:
            continue
        words.append({"text": text, "start": start, "end": end})
        previous = end
    return {"transcript": " ".join(w["text"] for w in words), "words": words}


def request(path, **kwargs):
    key = os.getenv("SARVAM_API_KEY", "").strip()
    if not key:
        raise Problem("Set SARVAM_API_KEY or GEMINI_API_KEY in backend/.env and restart the server.")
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
            if provider() == "gemini":
                response = gemini_transcribe(data, (limit - offset) / RATE)
            else:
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


def chat(prompt, payload, *, schema, name):
    if provider() == "gemini":
        out = gemini(
            {
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": json.dumps(payload, ensure_ascii=False)}],
                    }
                ],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": schema,
                    "temperature": 0,
                    "thinkingConfig": {"thinkingBudget": 0},
                },
            }
        )
        return gemini_json(out)
    body = request(
        "v2/chat/completions",
        json={
            "model": "sarvam-105b",
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": name, "strict": True, "schema": schema},
            },
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        },
    )
    try:
        return json.loads(body["choices"][0]["message"]["content"])
    except (TypeError, KeyError, IndexError, ValueError):
        raise InvalidReply(
            "Sarvam returned an unreadable decision. Retry the analysis."
        ) from None
