import importlib.util
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "playlist_watch.py"
SPEC = importlib.util.spec_from_file_location("playlist_watch", MODULE_PATH)
playlist_watch = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(playlist_watch)


class PlaylistWatchTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.entries = [
            {
                "id": "one",
                "title": "One",
                "url": "https://www.youtube.com/watch?v=one",
                "playlist_index": 1,
            },
            {
                "id": "two",
                "title": "Two",
                "url": "https://www.youtube.com/watch?v=two",
                "playlist_index": 2,
            },
        ]

    def test_scan_returns_unseen_items(self):
        state = playlist_watch.empty_state("playlist")
        result = playlist_watch.scan_items(
            state,
            self.entries,
            timedelta(hours=6),
            timedelta(hours=1),
            self.now,
        )
        self.assertEqual(["one", "two"], [item["id"] for item in result])

    def test_processed_and_claimed_items_are_skipped(self):
        state = playlist_watch.empty_state("playlist")
        state["processed"]["one"] = {}
        state["in_progress"]["two"] = {"claimed_at": self.now.isoformat()}
        result = playlist_watch.scan_items(
            state,
            self.entries,
            timedelta(hours=6),
            timedelta(hours=1),
            self.now,
        )
        self.assertEqual([], result)

    def test_stale_claim_is_released(self):
        state = playlist_watch.empty_state("playlist")
        state["in_progress"]["one"] = {
            "claimed_at": (self.now - timedelta(hours=7)).isoformat()
        }
        result = playlist_watch.scan_items(
            state,
            self.entries[:1],
            timedelta(hours=6),
            timedelta(hours=1),
            self.now,
        )
        self.assertEqual(["one"], [item["id"] for item in result])

    def test_recent_failure_waits_before_retry(self):
        state = playlist_watch.empty_state("playlist")
        state["failed"]["one"] = {
            "failed_at": (self.now - timedelta(minutes=30)).isoformat()
        }
        result = playlist_watch.scan_items(
            state,
            self.entries[:1],
            timedelta(hours=6),
            timedelta(hours=1),
            self.now,
        )
        self.assertEqual([], result)

    def test_state_is_written_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            state = playlist_watch.empty_state("playlist")
            playlist_watch.save_state(path, state)
            self.assertEqual(state, json.loads(path.read_text()))
            self.assertFalse(path.with_suffix(".json.tmp").exists())


if __name__ == "__main__":
    unittest.main()

