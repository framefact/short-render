"""Step 8 - check the file that actually came out, and grab frames to look at."""
import json
import os
import subprocess

from .audio_clean import loudness
from .config import paths


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", path],
        capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    v = next((s for s in data["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), {})
    return {
        "duration": round(float(data["format"]["duration"]), 3),
        "size_mb": round(int(data["format"]["size"]) / 1e6, 2),
        "width": v.get("width"), "height": v.get("height"),
        "fps": v.get("r_frame_rate"), "vcodec": v.get("codec_name"),
        "acodec": a.get("codec_name"), "achannels": a.get("channels"),
        "sample_rate": a.get("sample_rate"),
    }


def frames(path, times, outdir):
    os.makedirs(outdir, exist_ok=True)
    made = []
    for t in times:
        dst = os.path.join(outdir, f"frame_{t:05.2f}.jpg")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t}", "-i", path,
                        "-frames:v", "1", "-q:v", "2", dst], check=True)
        made.append(dst)
    return made


def run(cfg, path):
    p = paths(cfg)
    info = probe(path)
    info["loudness"] = loudness(path)
    dur = info["duration"]
    shots = [round(dur * f, 2) for f in (0.05, 0.3, 0.55, 0.8, 0.95)]
    info["frames"] = frames(path, shots, p["qc"])
    report = os.path.join(p["build"], "qc.json")
    json.dump(info, open(report, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[qc]", json.dumps({k: info[k] for k in
                              ("duration", "size_mb", "width", "height", "fps")}))
    print("[qc] loudness", info["loudness"])
    print("[qc] frames", ", ".join(info["frames"]))
    return info
