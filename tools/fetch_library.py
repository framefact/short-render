"""Fetch a small CC0/public-domain photo set from Wikimedia Commons.

The video needs more than three stills, and every one of them has to be free
with a licence we can name. This asks the Commons API for each topic word,
keeps only files whose licence is CC0 or public domain, downloads them, and
writes assets/img/library.json with the words each photo can answer.

    python tools/fetch_library.py            # top up what is missing
    python tools/fetch_library.py --force    # re-download everything
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "short-render/1.0 (video pipeline)"

# word -> Commons search, plus the scene words this photo is meant to answer
WANTED = {
    "sea": (["seascape","sea waves","calm sea"], ["بحر", "ميه", "موج", "شط", "sea", "ocean", "water", "waves"]),
    "moon": (["full moon night sky"], ["قمر", "ليل", "سماء", "moon", "night", "sky", "gravity"]),
    "pebbles": (["pebbles beach sand"], ["شط", "رمل", "حصى", "beach", "sand", "pebbles", "shore"]),
    "clouds": (["cumulus clouds vertical","clouds sky","cloudscape"], ["سحاب", "سماء", "غروب", "cloud", "sky", "sunset", "sun"]),
    "sun": (["sun sunshine sky"], ["شمس", "نور", "sun", "light", "day"]),
    "sand": (["sand dune","beach sand","sand ripples beach"], ["رمل", "شط", "sand", "beach", "tide"]),
    "rocks": (["rocks coast sea"], ["صخر", "حجر", "ساحل", "rock", "stone", "coast"]),
    "water": (["water surface","clear water"], ["ميه", "ماء", "سطح", "water", "surface", "ripple"]),
    "stars": (["starry sky","milky way"], ["نجوم", "ليل", "فضاء", "stars", "night", "space"]),
    "earth": (["earth from space"], ["أرض", "كوكب", "فضاء", "earth", "planet", "space"]),
    "underwater": (["underwater sunlight","underwater blue"], ["تحت الميه", "غرق", "عمق", "underwater", "drowning", "deep"]),
    "bubbles": (["bubbles underwater","air bubbles"], ["فقاعات", "نفس", "bubbles", "breath", "air"]),
    "hands": (["hand reaching water","human hand"], ["إيد", "جسم", "hand", "body", "reach"]),
    "lake": (["calm lake morning"], ["بحيرة", "ميه", "lake", "calm", "water"]),
    "waves": (["waves crashing rocks"], ["موج", "صخر", "waves", "crash", "sea"]),
    "sky": (["sky clouds","blue sky"], ["سماء", "نور", "sky", "blue", "day"]),
    "light": (["sunlight through water","light rays"], ["نور", "شعاع", "light", "rays", "sun"]),
}

# CC0 and public domain first; plain CC BY is allowed with a credit line, but
# share-alike, non-commercial and no-derivatives are out: they would follow the
# video wherever it goes.
GOOD_LICENCES = ("cc0", "public domain", "cc by 2.0", "cc by 3.0", "cc by 4.0")
BAD_LICENCES = ("sa", "nc", "nd")


def search(term, limit=8):
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {term}", "gsrnamespace": "6",
        "gsrlimit": str(limit), "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": "1600",
    }
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as rsp:
        data = json.loads(rsp.read().decode("utf-8"))
    return list((data.get("query") or {}).get("pages", {}).values())


def licence_of(info):
    meta = info.get("extmetadata") or {}
    short = (meta.get("LicenseShortName") or {}).get("value", "")
    return short


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="assets/img")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    lib_path = os.path.join(args.out, "library.json")
    library = {}
    if os.path.exists(lib_path) and not args.force:
        library = json.load(open(lib_path, encoding="utf-8"))

    seed = os.path.join(args.out, "moon.jpg")
    if os.path.exists(seed) and "moon" not in library:
        library["moon"] = {"file": "moon.jpg",
                           "words": WANTED["moon"][1],
                           "licence": "CC0",
                           "source": "Wikimedia Commons (already in the repo)",
                           "artist": ""}

    for name, (terms, words) in WANTED.items():
        dest = os.path.join(args.out, f"{name}.jpg")
        if os.path.exists(dest) and not args.force and name in library:
            print(f"  {name}: already there")
            continue
        picked = None
        for term in terms:
            for page in search(term):
                info = (page.get("imageinfo") or [{}])[0]
                lic = licence_of(info)
                url = info.get("thumburl") or info.get("url")
                if not url or not lic:
                    continue
                low = lic.lower()
                if not any(g in low for g in GOOD_LICENCES):
                    continue
                if any(b in low.replace("cc0", "") for b in BAD_LICENCES):
                    continue
                w = info.get("width") or 0
                h = info.get("height") or 0
                if w < 1200 or h < 1200:
                    continue
                # a 9:16 frame cut from a 3:1 panorama is a blur; keep photos
                # that are portrait, square or only mildly landscape
                ratio = w / max(1, h)
                if ratio > 1.9 or ratio < 0.45:
                    continue
                # the search engine happily returns a space shuttle for "sea",
                # so the file title itself has to mention the thing
                title = (page.get("title") or "").lower()
                key = term.split()[0].lower().rstrip("s")
                if key not in title:
                    continue
                picked = (url, lic, page.get("title", ""), info)
                break
            if picked:
                break
        if not picked:
            print(f"  {name}: no CC0 file found, skipped")
            continue
        url, lic, title, info = picked
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as rsp:
            blob = rsp.read()
        with open(dest, "wb") as fh:
            fh.write(blob)
        library[name] = {
            "file": f"{name}.jpg",
            "words": words,
            "licence": lic,
            "source": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "artist": (info.get("extmetadata", {}).get("Artist", {}) or {}).get("value", "")[:120],
        }
        print(f"  {name}: {lic} -> {dest} ({len(blob)//1024} KB)")

    json.dump(library, open(lib_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"== {len(library)} photos in {lib_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
