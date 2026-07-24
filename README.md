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
    -> one Codex task handles the full batch
        -> Codex reads skills/watch/SKILL.md once
        -> yt-dlp subtitles + video per item
        -> ffmpeg scene-change frames per item
        -> Markdown note in Obsidian per item
        -> playlist_watch.py done per item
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
- model: `gpt-5.6-luna` or `gpt-5.6-terra`;
- reasoning effort: `medium`;
- notifications: failed runs only;
- execution environment: local.

The automation starts the agent on every scheduled run. Empty runs finish after
the queue returns `[]`. If zero-token idle polling is required, use an operating
system scheduler for detection and invoke Codex only after a new ID is found.

## Weekly usage planning

Use the least capable model that maintains the quality you need. For this
repeatable workflow, `gpt-5.6-luna` with medium reasoning is a good default;
`gpt-5.6-terra` with medium reasoning is a good choice when the summaries need
more reasoning. Do not use Fast mode for scheduled processing.

The following estimates come from local, real runs of this workflow. They refer
to the **displayed rolling seven-day Codex usage limit included with a $20
ChatGPT Plus subscription**, not to a monthly token pool. The app rounds that
display, so treat them as planning ranges rather than precise billing
measurements.

> **Important:** every percentage in this section is a very rough estimate.
> The Codex UI rounds the remaining weekly allowance, OpenAI does not publish a
> fixed token budget or per-model multiplier for the $20 plan, and actual usage
> varies with transcript density, visual complexity, retries, the current
> context, and other concurrent Codex work. Do not treat this table as a cost
> guarantee or an exact measurement.

| Model / reasoning | Measured long-video run | Planning estimate: 10 videos of ~20 min in one batch | Planning estimate: 10 separate agent tasks |
| --- | ---: | ---: | ---: |
| GPT-5.6 Luna / Medium | 2:27:45 video: about 1 percentage point or less | ~0.4–1.0% | ~1.6–4.0% |
| GPT-5.6 Terra / Medium | 2:14:10 video: about 1 percentage point | ~0.5–1.2% | ~2.0–4.8% |

These estimates include subtitle analysis, scene frames, note creation, thematic
placement, and index rebuilding. A task has a fixed startup cost (system
context, skill instructions, environment checks, and note finalization), so a
single task that processes several newly found videos is usually more efficient
than one task per video. The separate-task column deliberately uses a
**four-times batch-cost planning assumption**; it is a conservative working
hypothesis, not a directly measured model-specific multiplier. The supplied
automation intentionally claims all new playlist entries and processes them as
one batch.

To obtain a more accurate number for your account, record `/usage` before and
after several comparable runs. Avoid other Codex work during the measurement.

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
