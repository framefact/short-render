# What a render costs in GitHub Actions minutes

Measured on this repo, not estimated from a single frame. Minutes are billed per
job-minute; a four-core runner is not billed at four times the rate, but it is
also not free.

## The numbers we actually spent

| run | resolution | samples | jobs | wall clock | billed job-minutes |
|---|---|---|---|---|---|
| 49125497754, ST-18 | 2160x3840 | 8 | 28 render + 7 beats + 1 final | ~90 min, cancelled | ~2,500 |
| 49119521711, one beat | 2160x3840 | 16 | 8 render + 1 join | 52 min, cancelled | ~420 |
| 49113107364, flat engine | 2160x3840 | n/a | 8 render + prep + join | 10 min | ~85 |

The 4K numbers are the ones that matter: one 40-second short at 4K, eight
samples, with the volume haze, costs roughly **2,400 to 2,600 job-minutes**.
That is more than a free account's entire monthly allowance in a single short.

## What each shape costs per short

| resolution | samples | haze | per frame | 954 frames, 20 concurrent | billed minutes |
|---|---|---|---|---|---|
| 2160x3840 | 8 | yes | ~2.0 min | 2.5-3 h | ~2,400-2,600 |
| 2160x3840 | 8 | no | ~1.1 min | 1.5 h | ~1,300 |
| 1080x1920 | 8 | no | ~0.35 min | 35-45 min | ~330 |
| 1080x1920 | 4 | no | ~0.2 min | 20-25 min | ~190 |

A short at 1080, four samples, no haze is about **190 billed minutes**, which is
the only shape that fits a free account more than a few times a month.

## Why this bit us

The estimate for the first 4K run was built from one frame measured on a single
core and did not account for how many waves 84 jobs need against a 20-job
concurrency ceiling. The queue, not the frame, sets the wall clock.

## Public repository

Actions minutes are free on a public repository. Making this repo public would
remove the cost entirely.

What it would expose: the full commit history, every script, the pipeline code,
the configs, the beats files, the recorded WAVs, and the account name in the
repo path (`github.com/framefact/short-render`). It would also expose the
workflows, including the Dockerfile and the way the image is built. It would not
expose the videos themselves beyond whatever artifacts a run uploads, and
artifacts on a public repo are downloadable by anyone while they exist.

The owner's name in the repo path is the specific thing he does not want public,
so a public repo is not on the table unless he says otherwise. If it ever is, it
should be a mirror with a neutral name and no personal history, not this repo.

## The local alternative

This box: one core, 2 GB. At 1080x1920 with four samples and no haze, a frame
costs roughly 15 to 25 seconds, so a 40-second short is 4 to 6 hours of solid
CPU, and the process does not survive a sandbox restart. It is resumable frame
by frame (`tools/local_render.py`), so it can be ground out across stretches,
but it is not a tonight answer unless the resolution drops.
