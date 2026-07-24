Check the configured public YouTube playlist and process every new video.

1. Run:

```bash
python3 "{{REPO_DIR}}/playlist_watch.py" \
  --config "{{CONFIG_PATH}}" \
  --state "{{STATE_PATH}}" \
  scan --claim
```

2. The command returns a JSON array. If it is empty, finish without changes.
3. For every item, read `{{WATCH_SKILL_PATH}}` completely and apply the `watch`
   skill to the video's URL. Follow the skill exactly:
   - use subtitles from `yt-dlp`;
   - inspect frames extracted at scene changes;
   - never use Whisper;
   - classify by broad topic using the skill's taxonomy workflow;
   - save the final Markdown note under `{{NOTES_DIR}}`;
   - process every item in the returned array.
4. Only after verifying that the Markdown note exists, run:

```bash
python3 "{{REPO_DIR}}/playlist_watch.py" \
  --config "{{CONFIG_PATH}}" \
  --state "{{STATE_PATH}}" \
  done VIDEO_ID "/absolute/path/to/note.md"
```

5. If processing fails, release the claim and record the error:

```bash
python3 "{{REPO_DIR}}/playlist_watch.py" \
  --config "{{CONFIG_PATH}}" \
  --state "{{STATE_PATH}}" \
  fail VIDEO_ID "short error message"
```

Continue with the next item after an error. Never mark an item done when its note
does not exist. Do not create duplicate notes.
