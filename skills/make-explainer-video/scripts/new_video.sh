#!/usr/bin/env bash
# Usage: new_video.sh <slug>
# Creates ~/agent-artifacts/<date>-<slug>-video/ with kit.py and a starter scene.py.
set -euo pipefail

SLUG="${1:?usage: new_video.sh <slug>}"
HERE="$(cd "$(dirname "$0")" && pwd)"
DIR="$HOME/agent-artifacts/$(date +%F)-$SLUG-video"

mkdir -p "$DIR/frames"
cp "$HERE/kit.py" "$DIR/kit.py"
[[ -f "$DIR/scene.py" ]] || cp "$HERE/template_scene.py" "$DIR/scene.py"
echo "$DIR"
