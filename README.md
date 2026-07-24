# Codex YouTube Playlist Watcher

Turn a public YouTube playlist into an automatic Obsidian video-inbox.

A lightweight Python queue detects new playlist entries. A scheduled Codex
agent runs the included `watch` skill only when work is available, analyzes
subtitles plus scene-change frames, and saves a timestamped Markdown summary.
Notes are organized into broad topic folders, while specific technologies stay
in YAML metadata. Unknown topics are promoted from `_Inbox` after two matches.

## Architecture

```text
Codex automation
    -> playlist_watch.py scan --claim
    -> JSON list of unseen videos
    -> Codex reads skills/watch/SKILL.md
    -> yt-dlp subtitles + video
    -> ffmpeg scene-change frames
    -> Markdown note in Obsidian
    -> playlist_watch.py done
```

The queue protects against duplicates, stale claims, and immediate retry loops.
Whisper is intentionally unsupported: videos without accessible subtitles fail
and are retried later.

## Requirements

- macOS or Linux
- Python 3.10+
- `yt-dlp`
- `ffmpeg`
- Codex desktop with recurring automations
- an Obsidian vault or another Markdown directory
- a public YouTube playlist
- a supported browser profile if YouTube requires cookies

On macOS:

```bash
brew install yt-dlp ffmpeg
```

## Install

```bash
git clone https://github.com/wolonee/codex-youtube-playlist-watch.git
cd codex-youtube-playlist-watch
./install.sh
```

Edit `config.json`:

```json
{
  "playlist_url": "https://www.youtube.com/playlist?list=YOUR_PLAYLIST_ID",
  "obsidian_vault": "/Users/you/Documents/Obsidian Vault",
  "notes_subdir": "Memory/Youtube",
  "watch_skill_path": "/absolute/repo/path/skills/watch/SKILL.md",
  "taxonomy_path": "/absolute/repo/path/taxonomy.json",
  "organizer_path": "/absolute/repo/path/organize_note.py",
  "browser": "chrome",
  "subtitle_languages": "ru,en",
  "claim_ttl_hours": 6,
  "retry_delay_hours": 1
}
```

Use absolute paths. `config.json` and `state.json` are ignored by Git.

## Initialize

Mark videos already in the playlist as the baseline:

```bash
python3 playlist_watch.py bootstrap
```

Confirm that nothing is pending:

```bash
python3 playlist_watch.py scan --claim
```

Expected result:

```json
[]
```

If existing playlist items should also be processed, skip `bootstrap`.

## Create the Codex automation

Generate a prompt containing the correct local paths:

```bash
python3 playlist_watch.py agent-prompt
```

Copy the output into a recurring Codex automation. Recommended settings:

- schedule: every 12 hours;
- model: `gpt-5.6-terra`;
- reasoning effort: `medium`;
- notifications: failed runs only;
- execution environment: local.

The automation starts the agent on every scheduled run. Empty runs finish after
the queue returns `[]`. If zero-token idle polling is required, use an operating
system scheduler for detection and invoke Codex only after a new ID is found.

## Queue commands

```bash
python3 playlist_watch.py scan --claim
python3 playlist_watch.py done VIDEO_ID "/absolute/path/to/note.md"
python3 playlist_watch.py fail VIDEO_ID "error message"
python3 playlist_watch.py status
```

## Topic organization

Edit `taxonomy.json` to choose broad, durable categories. Avoid folders named
after vendors, models, or libraries. The organizer:

- prefers existing categories;
- sends uncertain or novel topics to `_Inbox`;
- creates a new category after two confident matches;
- limits generated category names to three words;
- rebuilds `_Index.md` after every placement.

Manual placement:

```bash
python3 organize_note.py \
  --root "/path/to/Obsidian Vault/Memory/Youtube" \
  --taxonomy taxonomy.json \
  place "/path/to/_Incoming/note.md" \
  --category "Frontend" \
  --confidence 0.92
```

Behavior:

- claims expire after `claim_ttl_hours`;
- failures retry after `retry_delay_hours`;
- `done` refuses to complete unless the note exists;
- state writes use atomic file replacement;
- changing playlists requires a separate state file.

## Tests

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile playlist_watch.py
```

For a live smoke test, use a disposable state file:

```bash
python3 playlist_watch.py --state /tmp/playlist-watch-test.json scan
```

## Security

- Browser cookies are read by `yt-dlp`; they are never copied into this repo.
- Do not commit `config.json`, `state.json`, subtitles, downloaded videos, or
  Obsidian notes.
- Public playlists expose their contents to anyone with the URL.
- Review generated notes before relying on quotations or technical claims.

## License

MIT
