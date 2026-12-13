# Handoff

Everything a new agent needs to pick this up without the old one's disk.

## What this is

`short-pipeline` renders vertical fact shorts for the channel: a script
of six or seven spoken beats, each beat a modelled 3D object in a lit room,
moving, with the cream card and yellow marker at the bottom, the English line
under each beat, a cover, and a music bed. The voice is Charon, recorded by the
owner from numbered lines; the pipeline never synthesises it.

## What is verified

- The 3D beat scene builds and renders headless with Blender 4.2.3 on CPU:
  a brick phone with beveled body, inset keys, glass screen and metal antenna,
  on a plinth in a dark room with a warm spot, dust, depth of field and a
  multi-shot orbiting camera. Frames checked at 480p and at 1:1 from a 4K
  border render; the keypad detail holds at 100 percent.
- The beat kit: `tools/blender/kit.py` (room, light shaft with volume, dust,
  orbit camera with hard cuts, shared materials, render setup).
- Five object builders in `tools/blender/beat_scene.py`: `phone`, `charger`,
  `coins`, `screen`, `cta`, plus `elevator` and `hand` for ST-19 and ST-20.
  Every builder passes a build-only check.
- The card composite: `tools/card_overlay.py` renders the cream card with the
  Arabic line at any resolution; compositing it over a beat frame was checked
  visually.
- The flat-engine shorts at 2160x3840 with the Gulf voice, the card, the marker,
  the English lines, the cover, the motion pass and the cross-fades: one of
  these (ST-18, Egyptian lines, 14.5 s) was rendered end to end and delivered.
- `tools/local_render.py` renders a short's beats locally and resumes: it finds
  the first missing frame in each beat and starts there.

## What is NOT verified

- No 3D short has been rendered end to end. The runners never got far enough
  (see the blocker), and this box is too slow for a full short.
- The three static-matrix workflows have never had a single job start: they were
  refused by billing, not by their own logic. Their plan logic is verified
  locally (`tools/plan_beats.py` produces the expected 28 jobs per short).
- The music bed is not implemented in the 3D path. The flat pipeline has
  `pipeline/sound.py`; the 3D final job only muxes the voice if a `build/voice.wav`
  exists.
- ST-19 and ST-20 objects (elevator, hand) build but have never been rendered.

## Render one short locally

    cd /downloads/video-pipeline
    python3 tools/local_render.py --file beats/st18.json --res 1080x1920 --samples 4

It writes numbered PNGs under `build/local/<beat>/` and resumes on the next run.
Measured on one core, 2 GB: about 70 s a frame at 1080x1920 with four samples,
about 15 s a frame at 480x854. A 40 s short is 954 frames.

To assemble after the frames exist:

    for b in b1 b2 b3 b4 b5 b6 b7; do
      python3 tools/card_overlay.py --line "<that beat's line>" --out /tmp/card_$b.png --size 1080x1920
      ffmpeg -y -framerate 24 -i build/local/$b/f_%04d.png -i /tmp/card_$b.png \
        -filter_complex "[0:v][1:v]overlay=0:0" -c:v libx264 -crf 18 build/local/$b.mp4
    done
    printf "file '%s'\n" "$PWD"/build/local/b*.mp4 > /tmp/list.txt
    ffmpeg -y -f concat -safe 0 -i /tmp/list.txt -c copy build/local/short.mp4

## Dispatch one short on a runner

    gh workflow run short_st18.yml      # or short_st19.yml, short_st20.yml

Or by API: `POST /repos/framefact/short-render/actions/workflows/short_st18.yml/dispatches`
with `{"ref":"main"}`. Each workflow carries a static 28-job matrix: seven beats
by four frame ranges, per-beat joins that composite the card, and a final job
that concatenates the beats and uploads one artifact named `st18-1080`.

## Blender notes

- Blender is not in the GHCR image yet; `docker/Dockerfile` adds it from the
  official 4.2.3 tarball, but that image has not been rebuilt since the change.
  Every workflow downloads Blender at job start instead, which costs about a
  minute and occasionally fails on the CDN (retry it).
- Headless rendering is CPU Cycles. EEVEE needs a GL context and is not used.
- `bpy` only exists inside Blender; the scene scripts are run with
  `blender -b -P script -- <args>`, and they parse everything after `--`.

## The blocker

GitHub Actions refuses every job on this account with: "The job was not started
because recent account payments have failed or your spending limit needs to be
increased." The billing page shows $12.70 of metered usage for December 1-31,
essentially all of it from one afternoon of 4K renders. This is not a free-tier
reset: it stays blocked until the spending limit is raised or the payment method
is fixed. Raising it spends money, which the owner's standing rule forbids.

Costs per short are in `docs/ACTIONS_COST.md`: about 2,400-2,600 billed minutes
at 4K with haze, about 330 at 1080 without haze, about 190 at 1080 with four
samples.

## The three options, with costs

1. **Raise the GitHub spending limit.** Runners come back immediately. Costs
   money per month; the owner has said nothing paid, so this needs his explicit
   yes. At 1080 and four samples a short is roughly 190 minutes, so a month of
   free-tier minutes covers a handful of shorts, not a channel.
2. **Make a mirror repo public.** Actions minutes are free on a public repo.
   Exposes the code, the commit history, the configs, the recorded WAVs and the
   account name in the path. The name in the path is the specific thing the
   owner does not want out, so if this ever happens it should be a fresh mirror
   with a neutral name and no personal history.
3. **Grind locally.** This box does 480x854 at four samples in about 15 s a
   frame: roughly four hours of CPU for a 40 s short, resumable across stretches,
   never a same-evening answer at 1080 (about 18 hours).

## Files that matter

- `beats/st18.json`, `st19.json`, `st20.json` — beat lists: object, frame count
  taken from each recorded line's own duration, and the Arabic line for the card.
- The recorded takes are NOT in this repo. They live in the private companion
  repo `framefact/short-render-audio` under `assets/voice/`, because they are
  the owner's own voice and this repo is public. Fetch them by hand for a
  local render, or set the `AUDIO_REPO_TOKEN` secret and the voice steps that
  need them will pull them at job start. No workflow here needs them to
  render the 3D beats.
- `tools/blender/beat_scene.py` — the object builders and the beat assembly.
- `tools/blender/kit.py` — room, light, dust, camera, materials, render setup.
- `tools/plan_beats.py`, `tools/card_overlay.py`, `tools/local_render.py`.
- `docs/CONTENT_RULES.md` — Gulf Arabic, six to seven beats, 25-30 s, cut every
  1.5-2.5 s, sources for every number, never paid, never publish the repo.
- `configs/st18|st19|st20.json` — the flat-engine configs, still working.
