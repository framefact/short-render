#!/usr/bin/env bash
# Install the toolchain on Ubuntu 22.04 / 24.04 (and on GitHub's ubuntu-latest).
#
#   ./setup.sh                 base + ASR + fonts          (~2 min)
#   ./setup.sh --with-denoise  + DeepFilterNet (torch)     (~6 min, ~1 GB)
#   ./setup.sh --with-images   + rembg / Real-ESRGAN / GFPGAN
#   ./setup.sh --with-optional + whisperx, pyannote, demucs, yt-dlp, moviepy
#   ./setup.sh --all           everything above
#   ./setup.sh --fonts-only    just fetch the Arabic fonts
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"
FONTS="$ROOT/assets/fonts"
PY=python3
WITH_DENOISE=0; WITH_IMAGES=0; WITH_OPTIONAL=0; WITH_LEGACY=0; FONTS_ONLY=0; SKIP_APT=0

for arg in "$@"; do
  case "$arg" in
    --with-denoise) WITH_DENOISE=1 ;;
    --with-images)  WITH_IMAGES=1 ;;
    --with-optional) WITH_OPTIONAL=1 ;;
    --with-legacy)  WITH_LEGACY=1 ;;
    --fonts-only)   FONTS_ONLY=1 ;;
    --skip-apt)     SKIP_APT=1 ;;
    --all)          WITH_DENOISE=1; WITH_IMAGES=1; WITH_OPTIONAL=1; WITH_LEGACY=1 ;;
    *) echo "unknown flag: $arg" >&2; exit 2 ;;
  esac
done

fetch_fonts() {
  mkdir -p "$FONTS"
  local base="https://raw.githubusercontent.com/google/fonts/main/ofl"
  for f in tajawal/Tajawal-Regular.ttf tajawal/Tajawal-Bold.ttf tajawal/Tajawal-Black.ttf \
           almarai/Almarai-Regular.ttf almarai/Almarai-Bold.ttf; do
    local out="$FONTS/$(basename "$f")"
    if [ ! -s "$out" ]; then
      echo "  font $(basename "$f")"
      curl -fsSL "$base/$f" -o "$out"
    fi
  done
  # libass finds fonts through fontconfig as well as fontsdir
  mkdir -p "$HOME/.fonts" && cp -n "$FONTS"/*.ttf "$HOME/.fonts/" 2>/dev/null || true
  command -v fc-cache >/dev/null && fc-cache -f >/dev/null 2>&1 || true
}

if [ "$FONTS_ONLY" = "1" ]; then fetch_fonts; echo "fonts in $FONTS"; exit 0; fi

if [ "$SKIP_APT" = "0" ] && command -v apt-get >/dev/null; then
  echo "== system packages"
  SUDO=""; [ "$(id -u)" != "0" ] && command -v sudo >/dev/null && SUDO=sudo
  $SUDO apt-get update -qq
  # ffmpeg from apt carries libass, freetype, harfbuzz and fribidi: that is what
  # renders Arabic captions correctly. python3-venv and curl are the rest.
  $SUDO apt-get install -y -qq --no-install-recommends \
    ffmpeg python3-venv python3-dev curl ca-certificates build-essential \
    libgl1 libegl1 libfontconfig1 libglib2.0-0 fonts-dejavu-core fonts-noto-core >/dev/null
fi

echo "== python venv"
[ -d "$VENV" ] || $PY -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip wheel
"$VENV/bin/pip" install -q --no-cache-dir -r "$ROOT/requirements/base.txt"
"$VENV/bin/pip" install -q --no-cache-dir -r "$ROOT/requirements/asr.txt"

if [ "$WITH_DENOISE" = "1" ]; then
  echo "== DeepFilterNet (torch CPU)"
  # DeepFilterNet 0.5.6 imports torchaudio.backend.common, which torchaudio
  # removed in 2.9; 2.1.2 is the last line that works with it
  "$VENV/bin/pip" install -q "torch==2.1.2" "torchaudio==2.1.2" \
    --index-url https://download.pytorch.org/whl/cpu
  "$VENV/bin/pip" install -q -r "$ROOT/requirements/denoise.txt"
fi
if [ "$WITH_IMAGES" = "1" ]; then
  echo "== rembg / Real-ESRGAN / GFPGAN"
  # runners have ~14 GB free; without --no-cache-dir the onnxruntime +
  # torch wheels fill the disk before the install finishes
  "$VENV/bin/pip" install -q --no-cache-dir -r "$ROOT/requirements/images.txt"
fi
if [ "$WITH_LEGACY" = "1" ]; then
  echo "== auto-editor 23.4.1 (its CLI binary needs glibc 2.38, the wheel does not)"
  "$VENV/bin/pip" install -q -r "$ROOT/requirements/legacy.txt" || \
    echo "  auto-editor install failed - the pipeline does not need it"
fi
if [ "$WITH_OPTIONAL" = "1" ]; then
  echo "== optional extras (whisperx, pyannote, demucs, yt-dlp, moviepy)"
  "$VENV/bin/pip" install -q -r "$ROOT/requirements/optional.txt" || \
    echo "  some optional extras failed - the pipeline does not need them"
fi

fetch_fonts

echo "== check"
"$VENV/bin/python" - <<'PY'
import shutil, subprocess, sys
import PIL.features
print("  python", sys.version.split()[0])
print("  ffmpeg", subprocess.run(["ffmpeg","-version"],capture_output=True,text=True).stdout.split()[2])
print("  libass in ffmpeg:", "ass" in subprocess.run(["ffmpeg","-hide_banner","-filters"],capture_output=True,text=True).stdout)
print("  PIL raqm (Arabic shaping):", PIL.features.check("raqm"))
import numpy, PIL
print("  numpy", numpy.__version__, "pillow", PIL.__version__)
for mod in ("edge_tts", "ffmpeg_normalize", "faster_whisper"):
    try:
        __import__(mod); print(f"  {mod}: ok")
    except Exception as exc:
        print(f"  {mod}: MISSING ({exc.__class__.__name__})")
PY
echo "== done. next: .venv/bin/python run.py --config configs/example_sunset.json"
