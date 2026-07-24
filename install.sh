#!/bin/sh
set -eu

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
config_path="$repo_dir/config.json"

for command_name in python3 yt-dlp ffmpeg; do
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "Missing dependency: $command_name" >&2
    exit 1
  fi
done

if [ ! -f "$config_path" ]; then
  cp "$repo_dir/config.example.json" "$config_path"
  echo "Created $config_path"
  echo "Edit it before running bootstrap."
else
  echo "Config already exists: $config_path"
fi

echo "Dependencies are available."

