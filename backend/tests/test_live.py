"""Explicitly opt in with a private local path. This uses real provider credits."""

import os
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from voicesplit.api import app


@unittest.skipUnless(
    os.getenv("VOICESPLIT_TEST_AUDIO"), "No private live-test recording selected"
)
class LiveTest(unittest.TestCase):
    def test_three_edits_and_recheck(self):
        path = Path(os.environ["VOICESPLIT_TEST_AUDIO"])
        with TestClient(app) as client, path.open("rb") as audio:
            config = client.get("/config").json()
            self.assertTrue(config["configured"], "Configure a provider key first")
            response = client.post(
                "/sessions",
                headers={"X-Studio-Key": os.getenv("STUDIO_KEY", "")},
                files={"file": (path.name, audio)},
            )
            self.assertEqual(response.status_code, 202)
            client.headers["Authorization"] = "Bearer " + response.json()["token"]

            def result():
                state = client.get("/session").json()
                self.assertFalse(state["error"], state["error"])
                return state

            try:
                self.assertTrue(result()["rows"])
                response = client.post(
                    "/analyze",
                    json={
                        "instruction": "Remove personal contact information for everyone. Apply the audience policies.",
                        "audiences": config["audiences"],
                        "mode": "remove",
                    },
                )
                self.assertEqual(response.status_code, 202)
                rows = result()["rows"]
                self.assertTrue(
                    all(r["reason"] and len(r["actions"]) == 3 for r in rows)
                )
                self.assertFalse(
                    any(r["review_required"] for r in rows),
                    "Live classification required manual review. Check validation counts.",
                )
                edits = {
                    "actions": [r["actions"] for r in rows],
                    "reasons": [r["reason"] for r in rows],
                }
                for attempt in range(2):
                    if attempt:
                        edits["actions"][0][0] = (
                            "mute" if edits["actions"][0][0] != "mute" else "remove"
                        )
                    self.assertEqual(
                        client.post("/export", json=edits).status_code, 202
                    )
                    state = result()
                    self.assertEqual(len(state["outputs"]), 3)
                    for output in state["outputs"]:
                        data = client.get(f"/audio/{output['index']}").content
                        self.assertTrue(data.startswith(b"RIFF") and len(data) > 44)
                        self.assertFalse(
                            any(
                                w.startswith(
                                    ("Verification incomplete", "Inconclusive AI")
                                )
                                for w in output["warnings"]
                            ),
                            "Live verification failed",
                        )
                        print(
                            f"{output['name']}: {len(output['warnings'])} manual review warnings"
                        )
            finally:
                client.delete("/session")
