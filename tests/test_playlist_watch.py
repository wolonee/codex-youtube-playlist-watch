import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch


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


class YtDlpCommandTests(unittest.TestCase):
    @patch.object(playlist_watch.Path, "is_file", return_value=False)
    @patch.object(playlist_watch.shutil, "which", return_value="/custom/bin/yt-dlp")
    def test_prefers_executable_on_path(self, _which, _is_file):
        self.assertEqual(playlist_watch.yt_dlp_command(), ["/custom/bin/yt-dlp"])

    @patch.object(playlist_watch.Path, "is_file", return_value=True)
    @patch.object(playlist_watch.shutil, "which", return_value=None)
    def test_uses_user_local_executable_without_path(self, _which, _is_file):
        self.assertEqual(
            playlist_watch.yt_dlp_command(),
            [str(playlist_watch.Path.home() / ".local" / "bin" / "yt-dlp")],
        )

    @patch.object(playlist_watch.importlib.util, "find_spec")
    @patch.object(playlist_watch.Path, "is_file", return_value=False)
    @patch.object(playlist_watch.shutil, "which", return_value=None)
    def test_falls_back_to_python_module(self, _which, _is_file, find_spec):
        find_spec.return_value = importlib.util.find_spec("json")
        self.assertEqual(
            playlist_watch.yt_dlp_command(),
            [sys.executable, "-m", "yt_dlp"],
        )

    @patch.object(playlist_watch.importlib.util, "find_spec", return_value=None)
    @patch.object(playlist_watch.Path, "is_file", return_value=False)
    @patch.object(playlist_watch.shutil, "which", return_value=None)
    def test_reports_missing_dependency(self, _which, _is_file, _find_spec):
        with self.assertRaisesRegex(FileNotFoundError, "yt-dlp is unavailable"):
            playlist_watch.yt_dlp_command()

    @patch.object(playlist_watch.subprocess, "run")
    @patch.object(
        playlist_watch,
        "yt_dlp_command",
        return_value=["/usr/bin/python3", "-m", "yt_dlp"],
    )
    def test_fetch_playlist_uses_resolved_command(self, _command, run):
        run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout='{"entries": [{"id": "abc", "title": "Example"}]}',
            stderr="",
        )

        entries = playlist_watch.fetch_playlist("https://example.test/playlist")

        self.assertEqual(entries[0]["id"], "abc")
        self.assertEqual(
            run.call_args.args[0][:3],
            ["/usr/bin/python3", "-m", "yt_dlp"],
        )


if __name__ == "__main__":
    unittest.main()
