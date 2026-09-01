---
name: watch
description: |
  Analyze a linked video using YouTube subtitles and visual frames extracted at
  scene changes. Use for /watch, "watch this video", video analysis, or transcript
  requests. Never use Whisper.
---

# watch — complete video analysis

## Dependencies

- `yt-dlp` as either a command or the Python module `yt_dlp`
- `ffmpeg`
- a JavaScript runtime supported by current `yt-dlp` (Node or Deno) when
  YouTube hides direct formats without player-script evaluation

Resolve the downloader once before doing any work. Prefer the command when it
is on `PATH`; otherwise use the module through the same Python installation:

```bash
if command -v yt-dlp >/dev/null 2>&1; then
  YT_DLP=(yt-dlp)
elif [ -x "$HOME/.local/bin/yt-dlp" ]; then
  YT_DLP=("$HOME/.local/bin/yt-dlp")
elif python3 -c 'import yt_dlp' >/dev/null 2>&1; then
  YT_DLP=(python3 -m yt_dlp)
else
  echo "yt-dlp is unavailable" >&2
  exit 1
fi
```

Resolve a JavaScript runtime as well. Homebrew paths must be checked explicitly
because scheduled agents can have a minimal `PATH`:

```bash
YT_DLP_JS_ARGS=()
if command -v deno >/dev/null 2>&1; then
  YT_DLP_JS_ARGS=(--js-runtimes "deno:$(command -v deno)")
elif command -v node >/dev/null 2>&1; then
  YT_DLP_JS_ARGS=(--js-runtimes "node:$(command -v node)")
elif [ -x /opt/homebrew/bin/node ]; then
  YT_DLP_JS_ARGS=(--js-runtimes "node:/opt/homebrew/bin/node")
fi
```

Pass `"${YT_DLP_JS_ARGS[@]}"` to every downloader invocation. If YouTube says
that no JavaScript runtime is available and the requested direct format is
missing, stop and report the missing runtime rather than retrying HLS fragments.

If the downloader or `ffmpeg` is unavailable, stop and report the missing
dependency.

## Configuration

Read `config.json` in the playlist-watcher repository. Use:

- `obsidian_vault` plus `notes_subdir` as the destination;
- `browser` for `--cookies-from-browser`;
- `subtitle_languages` for `--sub-langs`.
- `taxonomy_path` and `organizer_path` for thematic placement.

## Workflow

1. Create `/tmp/watch/<video-id>/frames`.
2. Download auto/manual subtitles first. Request only the first preferred
   configured language; do not request all fallback languages in one command.
   Public videos should be tried without browser cookies first so a scheduled
   agent cannot block on an interactive macOS Keychain prompt:

```bash
"${YT_DLP[@]}" "${YT_DLP_JS_ARGS[@]}" \
  --sleep-requests 2 --sleep-interval 4 --max-sleep-interval 8 \
  --write-subs --write-auto-subs --sub-langs "<preferred-language>" \
  --skip-download --convert-subs srt \
  -o "/tmp/watch/<video-id>/subs.%(ext)s" "<URL>"
```

If no `.srt` file exists and the command did not return HTTP 429, try the next
configured language once. If one usable subtitle file already exists, a failure
on an additional language is not a video-processing failure.

3. If no `.srt` file exists after the permitted language attempts, stop with an
   error. Never download audio and never run Whisper.
4. Download video at no more than 720p:

```bash
"${YT_DLP[@]}" "${YT_DLP_JS_ARGS[@]}" \
  --sleep-requests 2 --sleep-interval 4 --max-sleep-interval 8 \
  -f 'bv*[height<=720]+ba/b[height<=720]' \
  -o "/tmp/watch/<video-id>/video.%(ext)s" "<URL>"
```

5. Extract frames at scene changes, not at fixed intervals:

```bash
ffmpeg -i "/tmp/watch/<video-id>/video.<ext>" \
  -vf "select='gt(scene,0.3)',showinfo" -vsync vfr \
  "/tmp/watch/<video-id>/frames/frame_%04d.png" \
  2> "/tmp/watch/<video-id>/scenes.log"
```

Use a threshold from `0.2` to `0.4` when needed. Use `pts_time` from the log to
associate frames with transcript timestamps. Reduce dense results to at most
about 150 informative frames.

6. Read the transcript and inspect the frames. Connect speech to visible slides,
   code, demos, graphics, and UI.
7. Inspect `taxonomy.json` and existing topic folders. Choose the broad,
   durable subject of the video, not a product, model, library, or narrow
   technique. Prefer an existing category. Use at most three words for a new
   category. Put concrete technologies in YAML metadata:

```yaml
---
topic: Frontend
subtopics: [Web design, AI-assisted development]
tools: [Claude Code, Impeccable]
source: YouTube
video_id: VIDEO_ID
---
```

8. Save the draft in `<notes root>/_Incoming` with:
   - source URL, creator, and duration;
   - TL;DR;
   - key concepts with timestamps;
   - information visible on screen but absent from speech;
   - notable moments and short quotations with timestamps;
   - `[[wikilinks]]` to related notes when available.
9. Run the configured organizer:

```bash
python3 "<organizer_path>" --root "<notes root>" \
  --taxonomy "<taxonomy_path>" place "/path/to/draft.md" \
  --category "<broad category>" --confidence 0.00
```

Use the returned `note_path` as the final path. Unknown categories go to
`_Inbox`; after two confident notes with the same broad topic, the organizer
creates that category and moves both notes. It also rebuilds `_Index.md`.
10. Verify the final note exists before reporting success.

## HTTP 429 recovery

Minimize requests: fetch one preferred subtitle language and stop once a usable
`.srt` exists. Keep the request delays shown above. Do not repeat a 429 request
in the same run; preserve any subtitle track that already succeeded and let the
next scheduled run retry a video that has no subtitles.

Use `--cookies-from-browser "<browser>"` only when a public request fails because
authentication or age/region access is required. If macOS Keychain asks for
interactive approval in a scheduled run, stop with an error instead of waiting
indefinitely. If subtitles remain unavailable, report the error and suggest
retrying later. Never use Whisper as a fallback.
