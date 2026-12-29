"""Offline protocol tests. No recordings, external calls or credentials required."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from voicesplit.api import Session
from voicesplit.audio import RATE, Problem
from voicesplit.policy import (
    DEFAULTS,
    Edits,
    Plan,
    analyze,
    decision_schema,
    validate_labels,
)
from voicesplit.speech import InvalidReply, chat


def rows(n):
    return [
        {
            "id": i,
            "start": i * RATE,
            "end": (i + 1) * RATE,
            "gap": False,
            "text": "private-transcript",
        }
        for i in range(n)
    ]


def label(i, **kwargs):
    return {
        "id": i,
        "category": "salary",
        "sensitivity": "high",
        "reason": "private-reason",
        "remove": [False, False, False],
        **kwargs,
    }


def requested(mock):
    return [[r["id"] for r in c.args[1]["segments"]] for c in mock.call_args_list]


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.plan = Plan(
            instruction="private-instruction", audiences=DEFAULTS, mode="mute"
        )
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.session = Session(Path(directory.name), rows=rows(3))

    def test_duplicate_unknown_bad_types_and_reordered_rows(self):
        data = {
            "segments": [
                label(6),
                label(0),
                label(0),
                label(1, remove=[0, 0, 0]),
                label(True),
                label(2, reason=" "),
                label(3, category="bogus"),
                label(4, remove=[True]),
                label(5),
                label(88),
            ]
        }
        valid, errors = validate_labels(data, rows(7), 3)
        self.assertEqual(set(valid), {5, 6})
        self.assertEqual(
            errors,
            {
                "duplicate_id": 1,
                "remove": 3,
                "unknown_id": 2,
                "reason": 1,
                "category": 1,
                "audience_count": 1,
            },
        )

    @patch("voicesplit.policy.chat")
    def test_sparse_ids_partial_recovery_and_private_logs(self, model):
        source = rows(5)
        source[1]["gap"] = True
        model.side_effect = [
            {
                "segments": [
                    label(4),
                    label(0),
                    label(2, **{"private-field": "private-value"}),
                ]
            },
            {"segments": [label(3, category="public information"), label(2)]},
        ]
        with self.assertLogs("voicesplit.policy", level="WARNING") as logs:
            result = analyze(source, self.plan, lambda _: None)
        self.assertEqual(requested(model), [[0, 2, 3, 4], [2, 3]])
        self.assertEqual(
            model.call_args.kwargs["schema"]["properties"]["segments"]["maxItems"], 2
        )
        self.assertEqual([r["id"] for r in result], list(range(5)))
        self.assertFalse(any(r["review_required"] for r in result))
        self.assertEqual(result[1]["actions"], ["mute"] * 3)
        self.assertEqual(result[3]["actions"], ["keep"] * 3)
        self.assertEqual(result[4]["actions"], ["keep", "mute", "mute"])
        self.assertNotIn("private-", str(logs.output))
        self.assertIn("unexpected_field", str(logs.output))
        self.assertIn("missing_id", str(logs.output))

    @patch("voicesplit.policy.chat")
    def test_bounded_retry_cache_and_changed_policy(self, model):
        model.side_effect = [
            {"segments": [label(0), label(2)]},
            InvalidReply("private-response"),
            {"segments": [label(1)]},
            {"segments": [label(i) for i in range(3)]},
        ]
        with self.assertLogs("voicesplit.policy", level="WARNING") as logs:
            self.session.detect(self.plan)
        self.assertNotIn("private-", str(logs.output))
        result = self.session.labels
        self.assertEqual(requested(model), [[0, 1, 2], [1]])
        self.assertEqual(
            [row["review_required"] for row in result], [False, True, False]
        )
        self.assertEqual(result[1]["actions"], ["mute"] * 3)
        self.session.detect(self.plan)
        self.assertEqual(requested(model)[-1], [1])
        self.assertFalse(any(row["review_required"] for row in self.session.labels))
        self.session.detect(self.plan.model_copy(update={"mode": "tone"}))
        self.assertEqual(requested(model)[-1], [0, 1, 2])

    @patch("voicesplit.policy.chat")
    def test_service_error_preserves_previous_batch_and_does_not_invent_decisions(
        self, model
    ):
        self.session.rows = rows(9)
        model.side_effect = [
            {"segments": [label(i) for i in reversed(range(8))]},
            Problem("Rate limit"),
            {"segments": [label(8)]},
        ]
        with self.assertRaisesRegex(Problem, "Rate limit"):
            self.session.detect(self.plan)
        self.assertEqual(self.session.labels, [])
        self.session.detect(self.plan)
        self.assertEqual(requested(model), [list(range(8)), [8], [8]])
        self.assertEqual(len(self.session.labels), 9)

    @patch("voicesplit.policy.chat")
    def test_no_cross_plan_reuse(self, model):
        model.side_effect = [
            {"segments": [label(1)]},
            None,
            {"segments": [label(i) for i in range(3)]},
        ]
        with self.assertLogs("voicesplit.policy", level="WARNING"):
            self.session.detect(self.plan)
        self.session.detect(self.plan.model_copy(update={"instruction": "Changed"}))
        self.assertEqual(requested(model)[-1], [0, 1, 2])

    @patch("voicesplit.api.verify", side_effect=lambda *args: [])
    @patch("voicesplit.api.render")
    @patch("voicesplit.policy.chat", return_value={"segments": []})
    def test_manual_override_retains_warning(self, model, render, verify):
        with self.assertLogs("voicesplit.policy", level="WARNING"):
            self.session.detect(self.plan)
        self.assertEqual(model.call_count, 2)
        self.session.build(
            Edits(actions=[["keep", "mute", "tone"]] * 3, reasons=[""] * 3)
        )
        self.assertEqual(verify.call_count, 3)
        self.assertEqual(
            [bool(o["warnings"]) for o in self.session.outputs], [True, False, False]
        )

    def test_provider_schemas(self):
        schema = decision_schema(2, 3)
        segments = schema["properties"]["segments"]
        self.assertEqual((segments["minItems"], segments["maxItems"]), (2, 2))
        audience = segments["items"]["properties"]["remove"]
        self.assertEqual((audience["minItems"], audience["maxItems"]), (3, 3))
        options = {"schema": schema, "name": "audience_decisions"}
        with (
            patch("voicesplit.speech.provider", return_value="gemini"),
            patch(
                "voicesplit.speech.gemini",
                return_value={"candidates": [{"content": {"parts": [{"text": "{"}]}}]},
            ) as gem,
        ):
            with self.assertRaises(InvalidReply):
                chat("test", {}, **options)
            self.assertEqual(
                gem.call_args.args[0]["generationConfig"]["responseJsonSchema"], schema
            )
        with (
            patch("voicesplit.speech.provider", return_value="sarvam"),
            patch(
                "voicesplit.speech.request",
                return_value={"choices": [{"message": {"content": json.dumps({})}}]},
            ) as req,
        ):
            chat("test", {}, **options)
            fmt = req.call_args.kwargs["json"]["response_format"]
            self.assertEqual(
                fmt, {"type": "json_schema", "json_schema": {"strict": True, **options}}
            )
