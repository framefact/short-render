"""Step 7 - burn the captions and mux the final mp4."""
import os
import subprocess

from .config import paths


def _size_of(path):
    """(width, height) of a video, or None when ffprobe cannot read it."""
    try:
        res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=width,height",
                              "-of", "csv=p=0", path],
                             check=True, capture_output=True, text=True)
        w, h = res.stdout.strip().split(",")[:2]
        return int(w), int(h)
    except Exception:
        return None


def run(cfg, video, audio, out):
    p = paths(cfg)
    r = cfg["render"]
    w, h = cfg["size"]
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", video, "-i", audio]
    vf = []
    if cfg["captions"]["enabled"]:
        fonts = cfg["fonts_dir"].replace(":", r"\:")
        ass = p["caps"].replace(":", r"\:")
        vf.append(f"subtitles={ass}:fontsdir={fonts}")
    # when the picture is already the target size and there is nothing to burn,
    # copy the stream: a 4K re-encode costs minutes and a lot of RAM for nothing
    copy_video = not vf and _size_of(video) == (w, h)
    if copy_video:
        cmd += ["-c:v", "copy"]
    else:
        vf.append(f"scale={w}:{h}:flags=lanczos")
        cmd += ["-vf", ",".join(vf),
                "-c:v", "libx264", "-preset", r["preset"], "-crf", str(r["crf"]),
                "-pix_fmt", "yuv420p", "-r", str(cfg["fps"])]
    cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-shortest", out]
    subprocess.run(cmd, check=True)
    size = os.path.getsize(out) / 1e6
    print(f"[mux] {out} ({size:.2f} MB)")
    return out
