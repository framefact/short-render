"""Load, validate and default a short's config file.

Every step reads the same dict; nothing else carries state between steps
except the files under build/.
"""
import json
import os

DEFAULTS = {
    "slug": "short",
    "size": [1080, 1920],
    "fps": 30,
    "voice": "ar-EG-SalmaNeural",
    "voice_mode": "edge",
    "voice_dir": None,
    "rate": "+0%",
    "pitch": "+0Hz",
    "gap": 0.22,
    "tail": 0.5,
    "lufs": -16.0,
    "theme": {
        "bg_top": "#0a0f24",
        "bg_bottom": "#182a4a",
        "accent": "#ffd166",
        "accent2": "#4ea8de",
        "text": "#f7f9fc",
        "muted": "#9fb0c9",
    },
    "fonts": {
        "headline": "Tajawal-Black",
        "bold": "Tajawal-Bold",
        "regular": "Tajawal-Regular",
    },
    "captions": {
        "enabled": True,
        "font": "Noto Sans Arabic",
        "size": 74,
        "max_words": 3,
        "max_chars": 17,
        "margin_v": 210,
        "highlight": "#ffd166",
        "outline": 7,
    },
    "sound": {
        "enabled": True,
        "whoosh_gain": 0.10,
        "hit_gain": 0.13,
        "ting_gain": 0.05,
    },
    "timing": {
        "source": "auto",
        "model": "small",
        "compute_type": "int8",
        "language": "ar",
    },
    "render": {
        "transition": 0.32,
        "dip": 0.18,
        "grain": 5,
        "zoom": 0.03,
        "crf": 20,
        "preset": "veryfast",
    },
    "cover": {
        "enabled": True,
        "headline": None,
        "kicker": None,
    },
}

REQUIRED_SCENE_KEYS = ("text",)


def _merge(base, override):
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def hex_rgb(value):
    v = value.lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def _resolve(cfg, rel, index):
    path = rel if os.path.isabs(rel) else os.path.join(cfg["_dir"], rel)
    if not os.path.exists(path):
        raise SystemExit(f"scene {index}: asset not found: {path}")
    return path


def load(path):
    """Read a config file and return it with defaults applied.

    Relative paths inside the config (asset images) resolve against the
    config file's own folder, so a config and its images can live together.
    """
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    cfg = _merge(DEFAULTS, raw)
    cfg["_path"] = os.path.abspath(path)
    cfg["_dir"] = os.path.dirname(cfg["_path"])
    # the repo root is where the package lives, not the config's parent: a config
    # can sit in configs/ or in the repo root, and the checkout path on CI is
    # nested (…/short-pipeline/short-pipeline)
    cfg["_root"] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    scenes = cfg.get("scenes") or []
    if not scenes:
        raise SystemExit("config has no scenes")
    for i, sc in enumerate(scenes, 1):
        for key in REQUIRED_SCENE_KEYS:
            if not sc.get(key):
                raise SystemExit(f"scene {i}: missing '{key}'")
        sc.setdefault("id", i)
        sc.setdefault("kind", "point")
        sc.setdefault("kicker", "")
        sc.setdefault("headline", "")
        sc.setdefault("latin", "")
        sc.setdefault("items", [])
        if sc["kind"] not in ("title", "point", "image", "list", "photo", "vector"):
            raise SystemExit(
                f"scene {i}: unknown kind '{sc['kind']}' "
                "(title, point, image, list)")
        if sc["kind"] == "vector":
            if not sc.get("diagram"):
                raise SystemExit(f"scene {i}: kind 'vector' needs a diagram")
            sc.setdefault("cards", [])
        if sc["kind"] == "list" and not sc["items"]:
            raise SystemExit(f"scene {i}: kind 'list' needs items")
        if sc["kind"] in ("image", "photo"):
            sc.setdefault("overlay", "none")
            sc.setdefault("motion", {})
        if sc["kind"] == "image":
            asset = sc.get("asset")
            if not asset:
                raise SystemExit(f"scene {i}: kind 'image' needs an asset path")
            sc["_asset"] = _resolve(cfg, asset, i)
        if sc["kind"] == "photo":
            if not sc.get("bg"):
                raise SystemExit(f"scene {i}: kind 'photo' needs a bg image")
            sc["_bg"] = _resolve(cfg, sc["bg"], i)
            sc["_subject"] = (_resolve(cfg, sc["subject"], i)
                              if sc.get("subject") else None)

    cfg["scenes"] = scenes
    if cfg.get("voice_dir"):
        vd = cfg["voice_dir"]
        cfg["voice_dir"] = vd if os.path.isabs(vd) else os.path.join(cfg["_dir"], vd)
    cfg["build"] = os.path.abspath(
        cfg.get("build") or os.path.join(cfg["_root"], "build", cfg["slug"]))
    cfg["fonts_dir"] = os.path.abspath(
        cfg.get("fonts_dir") or os.path.join(cfg["_root"], "assets", "fonts"))
    cfg["theme_rgb"] = {k: hex_rgb(v) for k, v in cfg["theme"].items()}
    cfg["captions"]["highlight_rgb"] = hex_rgb(cfg["captions"]["highlight"])
    return cfg


def paths(cfg):
    b = cfg["build"]
    return {
        "build": b,
        "tts": os.path.join(b, "tts"),
        "timing": os.path.join(b, "timing.json"),
        "voice_raw": os.path.join(b, "voice_raw.wav"),
        "voice": os.path.join(b, "voice.wav"),
        "mix": os.path.join(b, "mix.wav"),
        "video": os.path.join(b, "video.mp4"),
        "caps": os.path.join(b, "captions.ass"),
        "srt": os.path.join(b, "captions.srt"),
        "out": os.path.join(b, f"{cfg['slug']}.mp4"),
        "qc": os.path.join(b, "qc"),
        "cover": os.path.join(b, "cover.png"),
    }
