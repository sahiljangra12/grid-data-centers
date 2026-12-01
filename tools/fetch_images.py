"""Download the site's photographs from Wikimedia Commons with their licence and author.

Every file is read through the Commons API, so the credit line on the site (and in
docs/assets/img/credits.json) comes from the file page itself. Only files whose licence
is public domain, CC0, CC BY or CC BY-SA are kept. Images are resized (not otherwise edited)
to a 2400 px and a 1200 px JPEG. Run in GitHub Actions:  python tools/fetch_images.py
"""
from __future__ import annotations

import io
import json
import re
from pathlib import Path

import requests
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "docs" / "assets" / "img"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "grid-data-centers research site (github.com/sahiljangra12/grid-data-centers; sfnu1@jh.edu)"}
FILES = {
    "us-night": "City_Lights_of_the_United_States_2012.jpg",
    "servers": "Wikimedia_Foundation_Servers-8055_35.jpg",
    "servers-2": "Wikimedia_Foundation_Servers-8055_13.jpg",
    "powerlines-va": "Power_lines_during_Blue_Hour_BW.jpg",
    "gavin": "Gavin_Power_Plant.jpg",
    "atlantic-night": "Atlantic_continents_at_night_by_VIIRS.jpg",
    "pylon-top": "Top_of_power_line_pole_-_east_side.jpg",
    "powerlines-de": "Raitersaich_SK_DSC_0028.jpg",
    "pylon-up": "Pylon_1402-0112.jpg",
}
OK = re.compile(r"^(public domain|pd|cc0|cc by(-sa)? [0-9.]+( [a-z]+)?)$", re.I)


def strip(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


credits = {}
for key, name in FILES.items():
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=60, params={
        "action": "query", "titles": f"File:{name}", "prop": "imageinfo", "format": "json",
        "iiprop": "url|extmetadata|size", "iiurlwidth": 2400})
    page = next(iter(r.json()["query"]["pages"].values()))
    if "imageinfo" not in page:
        credits[key] = {"file": name, "ok": False, "why": "not found"}
        continue
    ii = page["imageinfo"][0]
    md = ii.get("extmetadata", {})
    lic = strip(md.get("LicenseShortName", {}).get("value", ""))
    info = {"file": name, "page": ii["descriptionurl"], "license": lic,
            "license_url": md.get("LicenseUrl", {}).get("value", ""),
            "author": strip(md.get("Artist", {}).get("value", "")),
            "credit": strip(md.get("Credit", {}).get("value", ""))[:200],
            "description": strip(md.get("ImageDescription", {}).get("value", ""))[:300],
            "orig_size": [ii.get("width"), ii.get("height")]}
    if not OK.match(lic):
        credits[key] = {**info, "ok": False, "why": "licence not on the allowed list"}
        continue
    img = requests.get(ii.get("thumburl") or ii["url"], headers=UA, timeout=120)
    im = Image.open(io.BytesIO(img.content)).convert("RGB")
    for w, suffix in ((2400, ""), (1200, "-m")):
        x = im.copy()
        x.thumbnail((w, w * 2))
        x.save(OUT / f"{key}{suffix}.jpg", "JPEG", quality=80, optimize=True, progressive=True)
    credits[key] = {**info, "ok": True, "size": list(im.size)}
    print(key, lic, info["author"][:60])
(OUT / "credits.json").write_text(json.dumps(credits, indent=1, ensure_ascii=False))
