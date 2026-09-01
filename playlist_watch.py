#!/usr/bin/env python3
"""Idempotent queue for a Codex-powered YouTube playlist watcher."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG = ROOT / "config.json"
DEFAULT_STATE = ROOT / "state.json"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat()


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(
            f"Config not found: {path}. Copy config.example.json to config.json."
        )
    config = json.loads(path.read_text(encoding="utf-8"))
    required = ("playlist_url", "obsidian_vault", "watch_skill_path")
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise ValueError(f"Missing config keys: {', '.join(missing)}")
    config.setdefault("notes_subdir", "Memory/Youtube")
    config.setdefault("browser", "chrome")
    config.setdefault("subtitle_languages", "ru,en")
    config.setdefault("taxonomy_path", str(ROOT / "taxonomy.json"))
    config.setdefault("organizer_path", str(ROOT / "organize_note.py"))
    config.setdefault("claim_ttl_hours", 6)
    config.setdefault("retry_delay_hours", 1)
    return config


def empty_state(playlist_url: str) -> dict[str, Any]:
    return {
        "playlist_url": playlist_url,
        "processed": {},
        "in_progress": {},
        "failed": {},
        "last_scan_at": None,
    }


def load_state(path: Path, playlist_url: str) -> dict[str, Any]:
    if not path.exists():
        return empty_state(playlist_url)
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("playlist_url") != playlist_url:
        raise ValueError(
            "The state belongs to a different playlist. Use another --state file."
        )
    for key in ("processed", "in_progress", "failed"):
        state.setdefault(key, {})
    return state


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temp.replace(path)


def yt_dlp_command() -> list[str]:
    executable = shutil.which("yt-dlp")
    if executable:
        return [executable]
    user_executable = Path.home() / ".local" / "bin" / "yt-dlp"
    if user_executable.is_file():
        return [str(user_executable)]
    if importlib.util.find_spec("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]
    raise FileNotFoundError(
        "yt-dlp is unavailable. Install it with "
        "'python3 -m pip install --user yt-dlp' or Homebrew."
    )


def fetch_playlist(playlist_url: str) -> list[dict[str, Any]]:
    result = subprocess.run(
        [*yt_dlp_command(), "--flat-playlist", "--dump-single-json", playlist_url],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    payload = json.loads(result.stdout)
    entries: list[dict[str, Any]] = []
    for index, entry in enumerate(payload.get("entries") or []):
        video_id = entry.get("id")
        if video_id:
            entries.append(
                {
                    "id": video_id,
                    "title": entry.get("title") or video_id,
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "playlist_index": index + 1,
                }
            )
    return entries


def release_stale_claims(
    state: dict[str, Any], claim_ttl: timedelta, now: datetime
) -> None:
    stale = []
    for video_id, item in state["in_progress"].items():
        claimed_at = parse_time(item.get("claimed_at"))
        if claimed_at is None or now - claimed_at >= claim_ttl:
            stale.append(video_id)
    for video_id in stale:
        state["in_progress"].pop(video_id, None)


def retry_allowed(
    item: dict[str, Any], retry_delay: timedelta, now: datetime
) -> bool:
    failed_at = parse_time(item.get("failed_at"))
    return failed_at is None or now - failed_at >= retry_delay


def scan_items(
    state: dict[str, Any],
    entries: list[dict[str, Any]],
    claim_ttl: timedelta,
    retry_delay: timedelta,
    now: datetime,
) -> list[dict[str, Any]]:
    release_stale_claims(state, claim_ttl, now)
    new_items = []
    for entry in entries:
        video_id = entry["id"]
        if video_id in state["processed"] or video_id in state["in_progress"]:
            continue
        failed = state["failed"].get(video_id)
        if failed and not retry_allowed(failed, retry_delay, now):
            continue
        new_items.append(entry)
    return new_items


def cmd_scan(args: argparse.Namespace, config: dict[str, Any]) -> int:
    state = load_state(args.state, config["playlist_url"])
    now = utc_now()
    entries = fetch_playlist(config["playlist_url"])
    new_items = scan_items(
        state,
        entries,
        timedelta(hours=float(config["claim_ttl_hours"])),
        timedelta(hours=float(config["retry_delay_hours"])),
        now,
    )
    if args.claim:
        for entry in new_items:
            state["in_progress"][entry["id"]] = {
                **entry,
                "claimed_at": now.isoformat(),
            }
    state["last_scan_at"] = now.isoformat()
    save_state(args.state, state)
    print(json.dumps(new_items, ensure_ascii=False))
    return 0


def cmd_bootstrap(args: argparse.Namespace, config: dict[str, Any]) -> int:
    state = load_state(args.state, config["playlist_url"])
    entries = fetch_playlist(config["playlist_url"])
    completed_at = iso_now()
    for entry in entries:
        state["processed"].setdefault(
            entry["id"],
            {
                **entry,
                "completed_at": completed_at,
                "note_path": None,
                "baseline": True,
            },
        )
        state["in_progress"].pop(entry["id"], None)
        state["failed"].pop(entry["id"], None)
    state["last_scan_at"] = completed_at
    save_state(args.state, state)
    print(json.dumps({"bootstrapped": len(entries)}, ensure_ascii=False))
    return 0


def cmd_done(args: argparse.Namespace, config: dict[str, Any]) -> int:
    state = load_state(args.state, config["playlist_url"])
    note_path = Path(args.note_path).expanduser().resolve()
    if not note_path.is_file():
        raise FileNotFoundError(f"Note does not exist: {note_path}")
    item = state["in_progress"].pop(args.video_id, None)
    if item is None:
        raise ValueError(f"Video is not claimed: {args.video_id}")
    state["failed"].pop(args.video_id, None)
    state["processed"][args.video_id] = {
        **item,
        "completed_at": iso_now(),
        "note_path": str(note_path),
        "baseline": False,
    }
    save_state(args.state, state)
    print(json.dumps({"done": args.video_id}, ensure_ascii=False))
    return 0


def cmd_fail(args: argparse.Namespace, config: dict[str, Any]) -> int:
    state = load_state(args.state, config["playlist_url"])
    item = state["in_progress"].pop(args.video_id, None)
    if item is None:
        raise ValueError(f"Video is not claimed: {args.video_id}")
    previous = state["failed"].get(args.video_id, {})
    state["failed"][args.video_id] = {
        **item,
        "failed_at": iso_now(),
        "attempts": int(previous.get("attempts", 0)) + 1,
        "error": args.error,
    }
    save_state(args.state, state)
    print(json.dumps({"failed": args.video_id}, ensure_ascii=False))
    return 0


def cmd_status(args: argparse.Namespace, config: dict[str, Any]) -> int:
    state = load_state(args.state, config["playlist_url"])
    print(
        json.dumps(
            {
                "playlist_url": state["playlist_url"],
                "processed": len(state["processed"]),
                "in_progress": len(state["in_progress"]),
                "failed": len(state["failed"]),
                "last_scan_at": state["last_scan_at"],
                "state_path": str(args.state.resolve()),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_agent_prompt(args: argparse.Namespace, config: dict[str, Any]) -> int:
    notes_dir = (
        Path(config["obsidian_vault"]).expanduser().resolve()
        / config["notes_subdir"]
    )
    replacements = {
        "{{REPO_DIR}}": str(ROOT),
        "{{CONFIG_PATH}}": str(args.config.resolve()),
        "{{STATE_PATH}}": str(args.state.resolve()),
        "{{WATCH_SKILL_PATH}}": str(
            Path(config["watch_skill_path"]).expanduser().resolve()
        ),
        "{{NOTES_DIR}}": str(notes_dir),
    }
    prompt = (ROOT / "AUTOMATION_PROMPT.md").read_text(encoding="utf-8")
    for source, target in replacements.items():
        prompt = prompt.replace(source, target)
    print(prompt)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan")
    scan.add_argument("--claim", action="store_true")
    scan.set_defaults(handler=cmd_scan)

    bootstrap = subparsers.add_parser("bootstrap")
    bootstrap.set_defaults(handler=cmd_bootstrap)

    done = subparsers.add_parser("done")
    done.add_argument("video_id")
    done.add_argument("note_path")
    done.set_defaults(handler=cmd_done)

    fail = subparsers.add_parser("fail")
    fail.add_argument("video_id")
    fail.add_argument("error")
    fail.set_defaults(handler=cmd_fail)

    status = subparsers.add_parser("status")
    status.set_defaults(handler=cmd_status)

    agent_prompt = subparsers.add_parser("agent-prompt")
    agent_prompt.set_defaults(handler=cmd_agent_prompt)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        return args.handler(args, config)
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.strip() or str(exc)
        print(json.dumps({"error": message}, ensure_ascii=False), file=sys.stderr)
        return 2
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
