"""Use real FFmpeg on deterministic signal boundaries. No AI responses or network."""

import io
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient
from pydantic import ValidationError

from voicesplit.api import Session, app, sessions
from voicesplit.audio import RATE, Problem, chunks, ffmpeg, frames, normalize, render
from voicesplit.policy import (
    DEFAULTS,
    Edits,
    Plan,
    literal_matches,
    spans,
    timeline,
    validate_labels,
)
from voicesplit.speech import timed_words


def samples(path):
    with wave.open(str(path), "rb") as source:
        return np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")


class AudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source.wav"
        ffmpeg(
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=332:sample_rate={RATE}:duration=3",
            self.source,
        )
        self.out = self.root / "out.wav"

    def test_three_audience_exports(self):
        # Real signal, manually specified edits. Compare every kept sample.
        arr = samples(self.source)
        categories = ["public information", "salary", "customer requirement"]
        rows = [{"start": i * RATE, "end": (i + 1) * RATE} for i in range(3)]
        edits = Edits(
            actions=[[a.rules[c] for a in DEFAULTS] for c in categories],
            reasons=categories,
        )
        for i, expected in enumerate(
            [arr, np.r_[arr[:RATE], arr[2 * RATE :]], arr[:RATE]]
        ):
            path = self.root / f"audience-{i}.wav"
            render(self.source, path, spans(rows, edits, i))
            np.testing.assert_array_equal(samples(path), expected)

    def test_rebuild_override(self):
        original = samples(self.source)
        for action in ("mute", "tone", "keep"):
            render(
                self.source,
                self.out,
                [
                    (0, 12001, "keep"),
                    (12001, 99999, action),
                    (99999, len(original), "keep"),
                ],
            )
            out = samples(self.out)
            np.testing.assert_array_equal(original[:12001], out[:12001])
            np.testing.assert_array_equal(original[99999:], out[99999:])
            mid = out[12001:99999]
            self.assertEqual(bool(mid.any()), action != "mute")
            self.assertEqual(
                np.array_equal(original[12001:99999], mid), action == "keep"
            )

    def test_all_cut(self):
        render(self.source, self.out, [(0, 3 * RATE, "remove")])
        self.assertEqual(frames(self.out), RATE)
        self.assertFalse(samples(self.out).any())

    def test_refuse_incomplete_plan(self):
        for spans_ in [
            [(0, 10, "keep")],
            [(2, 100, "mute")],
            [(0, 10, "keep"), (8, 3 * RATE, "remove")],
        ]:
            with self.assertRaises(Problem):
                render(self.source, self.out, spans_)

    def test_formats(self):
        for ext in ["mp3", "wav", "m4a"]:
            path = self.root / ("input." + ext)
            ffmpeg("-i", self.source, path)
            normalize(path, self.out)
            self.assertLess(abs(frames(self.out) - 3 * RATE), RATE // 10)

    def test_long_file_coverage(self):
        ffmpeg(
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=221:sample_rate={RATE}:duration=65",
            self.source,
        )
        pos = 0
        for start, end, data in chunks(self.source):
            self.assertEqual(start, pos)
            self.assertLessEqual(end - start, 29 * RATE)
            self.assertEqual(data[:4], b"RIFF")
            with wave.open(io.BytesIO(data)) as part:
                self.assertEqual(part.getframerate(), 16000)
                self.assertLessEqual(abs(part.getnframes() * 3 - (end - start)), 3)
            pos = end
        self.assertEqual(pos, 65 * RATE)


class ValidationTests(unittest.TestCase):
    def test_no_untimed_words(self):
        with self.assertRaises(Problem):
            timed_words({"transcript": "?"}, 0, 10)
        for a, b in [(None, None), (-1, 1), (0, 2), (0.5, 0.5)]:
            with self.assertRaises(Problem):
                timed_words(
                    {"transcript": "?", "words": [{"start": a, "end": b, "text": "?"}]},
                    0,
                    RATE,
                )

    def test_gaps_not_silently_kept(self):
        rows = timeline([{"start": 2 * RATE, "end": 3 * RATE, "text": "?"}], 6 * RATE)
        self.assertEqual(
            [(r["start"], r["end"], r["gap"]) for r in rows],
            [
                (0, 2 * RATE, True),
                (2 * RATE, 3 * RATE, False),
                (3 * RATE, 6 * RATE, True),
            ],
        )

    def test_policy_validation(self):
        with self.assertRaises(ValidationError):
            Plan(
                instruction="Remove contacts", audiences=[DEFAULTS[0]] * 2, mode="mute"
            )
        accepted, errors = validate_labels({"segments": []}, [{"id": 0}], 3)
        self.assertEqual(accepted, {})
        self.assertEqual(errors["missing_id"], 1)

    def test_unicode_scan(self):
        self.assertTrue(literal_matches(["₹ ೧೨,೩೪೫"], "12345"))
        self.assertTrue(literal_matches(["ನಮಸ್ಕಾರ"], "ನಮಸ್ಕಾರ!"))
        self.assertTrue(literal_matches(["phone १२३४५"], "1 2 3 4 5"))
        self.assertFalse(literal_matches(["abc"], "xyz"))

    def test_private_session(self):
        with TestClient(app) as client, tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sessions["private"] = Session(root)
            self.assertEqual(client.get("/session").status_code, 404)
            headers = {"Authorization": "Bearer private"}
            self.assertIn(
                "no-store",
                client.get("/session", headers=headers).headers["cache-control"],
            )
            self.assertEqual(
                client.delete("/session", headers=headers).status_code, 200
            )
            self.assertFalse(root.exists())
            self.assertEqual(client.get("/session", headers=headers).status_code, 404)

    def test_missing_key(self):
        with (
            patch.dict(os.environ, {"SARVAM_API_KEY": "", "GEMINI_API_KEY": "", "STUDIO_KEY": ""}),
            TestClient(app) as client,
        ):
            r = client.post("/sessions", files={"file": ("clip.wav", b"RIFF")})
            self.assertEqual(r.status_code, 503)
            self.assertFalse(sessions)
