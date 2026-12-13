"""Write the per-run config from a base config.

The runner used to patch the config with a python heredoc piped into
`docker run`, which silently does nothing without `-i`: python reads an empty
program and exits 0, so the config is never written. A file in the repo works
the same on the venv and inside the image.
"""
import json
import os
import sys


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: gh_config.py <config.json>")
    src = argv[1]
    with open(src, encoding="utf-8") as fh:
        cfg = json.load(fh)
    cfg.setdefault("timing", {})["source"] = os.environ.get("TIMING_SOURCE", "auto")
    cfg["timing"]["model"] = os.environ.get("ASR_MODEL", "small")
    out = os.path.join(os.path.dirname(src) or ".", ".gh-config.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=1)
    print("wrote", out, "from", src, "timing", cfg["timing"]["source"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
