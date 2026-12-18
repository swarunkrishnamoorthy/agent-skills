#!/usr/bin/env bash
# Creates (once) a shared Manim environment for explainer videos, with Kokoro for narration.
set -euo pipefail

ENV_DIR="${EXPLAINER_ENV:-$HOME/agent-artifacts/.explainer-video-env}"
UV="$(command -v uv || echo "$HOME/Library/Python/3.9/bin/uv")"
PY="$ENV_DIR/bin/python"

if ! { [[ -x "$ENV_DIR/bin/manim" ]] && "$PY" -c "import manim" 2>/dev/null; }; then
  command -v ffmpeg >/dev/null || brew install ffmpeg
  # pycairo and manimpango build against these
  for pkg in pkg-config cairo pango; do
    brew list "$pkg" >/dev/null 2>&1 || brew install "$pkg"
  done
  mkdir -p "$(dirname "$ENV_DIR")"
  # Manim's wheels lag new Python releases; 3.12 installs cleanly
  "$UV" venv --python 3.12 "$ENV_DIR"
  "$UV" pip install --python "$PY" manim
fi

if ! "$PY" -c "import kokoro_mlx, en_core_web_sm" 2>/dev/null; then
  "$UV" pip install --python "$PY" kokoro-mlx
  # Kokoro's first-run spaCy download shells out to a bare `uv pip install`, which fails outside an activated venv
  "$UV" pip install --python "$PY" \
    "en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"
  # Fetches the Kokoro-82M weights from Hugging Face into the local cache
  "$PY" -c "from kokoro_mlx import KokoroTTS; KokoroTTS.from_pretrained()" >/dev/null 2>&1
fi

"$PY" -c "import manim; print('manim', manim.__version__)"
echo "ready: $ENV_DIR/bin/manim"
