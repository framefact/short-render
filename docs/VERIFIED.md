# What was actually run, and where

Two environments:
- **the small box**: Ubuntu 22.04, 1 vCPU, 1.9 GB RAM, no GPU, ffmpeg 8.1.3 with libass +
  harfbuzz + fribidi, Python 3.10.12. Everything marked "verified here" ran on it.
- **GitHub runner** (ubuntu-latest, 4 vCPU, 7 GB): the workflow has never been run. Nothing
  below claims otherwise.

## Verified end to end on the small box

`configs/example_sunset.json`, 6 scenes, 55 words of Egyptian Arabic, 36.03 s out.

| stage | result | time |
|---|---|---|
| tts (edge-tts, ar-EG-SalmaNeural, +4%) | 6 takes, 35.54 s of speech | 14.6 s |
| timing (edge-tts word boundaries) | 55/55 words matched the script exactly | <0.1 s |
| captions (ASS + SRT) | 23 karaoke lines | <0.1 s |
| clean (ffmpeg loudnorm fallback) | -16.2 LUFS measured | 2.0 s |
| render (PIL frames piped to x264) | 1081 frames, 1080x1920, 30 fps | 52.5 s |
| sound (whoosh / hit / ting, numpy) | mixed, -16.0 LUFS measured | 1.9 s |
| mux (burn ASS with libass, add audio) | 32.98 MB, 1080x1920, 30/1 fps, -16.0 LUFS | 36.4 s |
| qc (ffprobe + 5 frames) | passed, frames eyeballed | 9.2 s |

Total on one core: about 2 minutes of compute for 36 s of video, plus a second encode in
mux. The mux is a second full encode only because captions are burned there; that keeps
"re-burn the captions" cheap (36 s) instead of re-rendering the frames (52 s).

Frames were inspected by eye at 1.80, 10.81, 19.82, 28.83 and 34.23 s: Arabic is joined and
RTL, the kicker rule sits above the kicker, the headline is inside the margins, the Latin
subline is under the Arabic, and the caption never overlaps the headline.

## Fixed after looking at the frames

The first burn rendered the caption with boxes instead of some letters ("الغروب" came out
"الغر⬜⬜"). Cause: the Tajawal and Almarai files from the Google Fonts repo do not render
correctly through this libass build (the same text in Pillow, which shapes with raqm, is
fine). `Noto Sans Arabic` renders correctly. The default caption font is now
`Noto Sans Arabic`, and `setup.sh` installs `fonts-noto-core`.

## Installed but not verified inside this repo

These were verified on the same box in the earlier tool audit, but this repository's
wrappers around them have not been run yet:

- **DeepFilterNet 0.5.6** - works on CPU, RTF 0.044, noise floor -30.8 -> -76.2 dB.
  Needs `--with-denoise`; `pipeline/audio_clean.py` skips it cleanly when it is absent
  (that is the path the test above took).
- **faster-whisper `small` int8** - 18 s of audio in 8 s with word timestamps.
  `--timing-source asr` uses it; untested here because the package was not installed.
- **rembg 2.0.69** - cuts the subject, drops thin lines (sun rays disappeared).
- **Real-ESRGAN** - 360x360 -> 1440x1440 in 51 s on CPU.
- **auto-editor 23.4.1** - runs, warns about `av` and `pillow` pins; the CLI binary of
  newer versions needs glibc 2.38 and fails on 22.04.

## Not verified anywhere

- The GitHub Actions workflow (`render.yml`): written, not executed.
- WhisperX / pyannote / RIFE / Demucs on the runner.
- The `image` and `list` scene kinds at real length (they are in the config and render,
  but the reviewed frames came from `title` and `point` scenes).

## Known limits

- One CPU core renders ~20 frames/s; a 60 s short is ~3 minutes of render plus ~1 minute
  of mux. The runner's 4 cores should cut that a lot, unmeasured.
- Karaoke timing is only as good as the word boundaries; the fallback when neither
  boundaries nor ASR are available is an even split, and the log says so.
- `assets/fonts/*.ttf` is gitignored; `setup.sh` fetches them.
