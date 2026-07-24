---
name: watch
description: |
  Analyze a linked video using YouTube subtitles and visual frames extracted at
  scene changes. Use for /watch, "watch this video", video analysis, or transcript
  requests. Never use Whisper.
---

# watch — complete video analysis

## Dependencies

- `yt-dlp`
- `ffmpeg`

If either command is unavailable, stop and report the missing dependency.

## Configuration

Read `config.json` in the playlist-watcher repository. Use:

- `obsidian_vault` plus `notes_subdir` as the destination;
- `browser` for `--cookies-from-browser`;
- `subtitle_languages` for `--sub-langs`.

## Workflow

1. Create `/tmp/watch/<video-id>/frames`.
2. Download auto/manual subtitles first:

```bash
yt-dlp --cookies-from-browser "<browser>" \
  --sleep-requests 2 --sleep-interval 4 --max-sleep-interval 8 \
  --write-subs --write-auto-subs --sub-langs "<languages>" \
  --skip-download --convert-subs srt \
  -o "/tmp/watch/<video-id>/subs.%(ext)s" "<URL>"
```

3. If no `.srt` file exists, stop with an error. Never download audio and never
   run Whisper.
4. Download video at no more than 720p:

```bash
yt-dlp --cookies-from-browser "<browser>" \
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
7. Save a Markdown note containing:
   - source URL, creator, and duration;
   - TL;DR;
   - key concepts with timestamps;
   - information visible on screen but absent from speech;
   - notable moments and short quotations with timestamps;
   - `[[wikilinks]]` to related notes when available.
8. Verify the note exists before reporting success.

## HTTP 429 recovery

Use browser cookies and request delays as shown above. Do not repeat the same
request in a tight loop. If subtitles remain unavailable, stop with an error and
suggest retrying later. Never use Whisper as a fallback.

