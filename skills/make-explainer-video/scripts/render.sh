#!/usr/bin/env bash
# Usage: render.sh <video-dir> <draft|final> [SceneClass] [output-name]
# draft: 480p15, about 25 s for a 3-minute video. final: 1080p30, about 1 minute.
# Prints the mp4 path, its duration, and still frames sampled every 15 s.
set -euo pipefail

DIR="${1:?usage: render.sh <video-dir> <draft|final> [SceneClass] [output-name]}"
MODE="${2:?draft or final}"
SCENE="${3:-Explainer}"
NAME="${4:-explainer}"
MANIM="${EXPLAINER_ENV:-$HOME/agent-artifacts/.explainer-video-env}/bin/manim"

cd "$DIR"
case "$MODE" in
  draft) QUALITY=(-ql) ;;
  final) QUALITY=(-r 1920,1080 --fps 30) ;;
  *) echo "mode must be draft or final" >&2; exit 2 ;;
esac

if ! "$MANIM" "${QUALITY[@]}" --disable_caching -o "$NAME-$MODE" scene.py "$SCENE" > "render-$MODE.log" 2>&1; then
  echo "render failed; last animation and error:" >&2
  grep -oE "Animation [0-9]+: [^:|]{0,120}" "render-$MODE.log" | tail -2 >&2 || true
  grep -E "Error" "render-$MODE.log" | tail -3 >&2
  exit 1
fi

SRC="$(find media -name "$NAME-$MODE.mp4" -newer scene.py | head -1)"
cp "$SRC" "$NAME-$MODE.mp4"
DUR="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$NAME-$MODE.mp4")"
echo "video: $DIR/$NAME-$MODE.mp4 (${DUR%.*} s)"

# Unique names per render: image viewers cache by path, so reused names show stale frames
STAMP="$(date +%H%M%S)"
for ((t = 5; t < ${DUR%.*}; t += 15)); do
  OUT="frames/$MODE-$STAMP-t$t.png"
  ffmpeg -v error -y -ss "$t" -i "$NAME-$MODE.mp4" -frames:v 1 "$OUT"
  echo "frame: $DIR/$OUT"
done
