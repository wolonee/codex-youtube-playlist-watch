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

## Agent setup roadmap

This is the operational roadmap for a Codex agent setting up this repository
for a new user. Follow the steps in order. Do not mark a video as complete or
declare the setup finished until the verification step succeeds.

1. **Inspect the environment.** Clone the repository, run `./install.sh`, and
   verify that `python3`, `yt-dlp`, and `ffmpeg` are available. Read
   `skills/watch/SKILL.md`, `taxonomy.json`, and this README before changing
   any user files.
2. **Create local configuration.** Copy or create the Git-ignored
   `config.json`. Set the public playlist URL, absolute Obsidian-vault path,
   notes subdirectory, and absolute paths to the bundled watch skill, taxonomy,
   and organizer. Choose the browser profile and subtitle languages available
   on that machine. Never commit cookies, `config.json`, or `state.json`.
3. **Confirm the note structure.** Create the configured notes directory if it
   does not exist. Review `taxonomy.json` with the user’s existing vault in
   mind: categories must be broad and durable (for example, `Frontend`, not a
   framework or vendor). Preserve existing folders; the organizer will use
   `_Inbox` when it cannot confidently classify a note.
4. **Choose the initial queue policy.** The safe default is
   `python3 playlist_watch.py bootstrap`: it records current playlist entries
   as already seen, so only future additions are processed. Skip this command
   only when the user explicitly wants the current backlog summarized. Then run
   `python3 playlist_watch.py scan --claim`; after bootstrap it must return
   `[]`.
5. **Create the recurring Codex automation.** Run
   `python3 playlist_watch.py agent-prompt` and use its generated prompt
   without removing its queue-completion rules. Configure a local automation
   every 12 hours, notifications for failed runs only, and medium reasoning.
   Use `gpt-5.6-luna` as the normal default or `gpt-5.6-terra` when extra
   reasoning quality is needed. Process every claimed item in one task; do not
   create a separate agent task per video.
6. **Run the processing protocol on each scheduled execution.** First execute
   `python3 playlist_watch.py scan --claim`. Exit successfully when it returns
   `[]`. Otherwise, read the bundled watch skill once and handle all claimed
   videos sequentially: obtain YouTube subtitles with `yt-dlp`, inspect
   scene-change frames, write a Markdown summary, and place it through
   `organize_note.py`. Whisper is not a fallback: if accessible subtitles are
   unavailable, call `fail` with the error and leave the video for retry.
7. **Complete the queue only after a real note exists.** Check the final
   absolute note path and its YAML metadata, then run
   `python3 playlist_watch.py done VIDEO_ID "/absolute/path/to/note.md"`.
   Confirm that the topic index was rebuilt. On any download, analysis,
   organization, or write failure, run
   `python3 playlist_watch.py fail VIDEO_ID "error message"` instead. Never
   call `done` for a partial, duplicate, or missing note.
8. **Verify the end-to-end setup.** Run the test suite, then add one safe test
   video to the playlist (or deliberately process an approved backlog item).
   Verify that exactly one note appears under the configured Obsidian path,
   that it is in an appropriate broad category or `_Inbox`, and that
   `python3 playlist_watch.py status` shows no unexpected pending claim. Remove
   only the test video/note that the user explicitly authorizes removing.
9. **Operate and recover safely.** Use `status` to inspect the queue. Failed
   items retry after `retry_delay_hours`; stale claims expire after
   `claim_ttl_hours`. When changing to another playlist, use a separate state
   file so entries from the old playlist cannot suppress new work. Treat
   YouTube 429 responses as temporary: wait, use the configured browser
   cookies when permitted, and retry later—never bypass access controls.

### Agent acceptance checklist

- `python3 -m unittest discover -s tests -v` passes.
- `python3 -m py_compile playlist_watch.py` passes.
- `config.json` and `state.json` are local and untracked.
- The automation prompt points to the user’s absolute local paths.
- A newly added playlist item produces one organized Obsidian note and is then
  marked `done`; a subtitle failure is marked `fail`, never summarized with
  Whisper.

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
