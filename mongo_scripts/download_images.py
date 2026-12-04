"""Download the posters and photos, and draw the user avatars, into media/ (from the repo root).

    python mongo_scripts/download_images.py

Needs no TMDB key: the image list (data/images.json) is made by make_dataset.py and committed,
so anyone in the team can run this. Images already in media/ are skipped.

Mostly generated with Claude (AI) to save time.
"""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from bson import json_util
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MEDIA = ROOT / "media"


def download(image):
    out = MEDIA / image["path"]
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = requests.get(image["url"], timeout=30)
        r.raise_for_status()
        out.write_bytes(r.content)
    except requests.RequestException as e:
        print(f"  failed: {image['url']} ({e})")


def avatar(username, path):
    """Coloured circle with the first two letters of the username."""
    out = MEDIA / path
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(username.encode()).digest()
    color = (60 + h[0] % 160, 60 + h[1] % 160, 60 + h[2] % 160)
    img = Image.new("RGB", (256, 256), (20, 24, 28))
    draw = ImageDraw.Draw(img)
    draw.ellipse((8, 8, 248, 248), fill=color)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 110)
    except OSError:
        font = ImageFont.load_default()
    draw.text((128, 128), username[:2].upper(), fill="white", font=font, anchor="mm")
    img.save(out)


def main():
    images = json.loads((DATA / "images.json").read_text())
    print(f"Downloading {len(images)} images into {MEDIA} ...")
    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(download, images), 1):
            if i % 200 == 0 or i == len(images):
                print(f"  {i}/{len(images)}")

    users = json_util.loads((DATA / "users.json").read_text())
    for u in users:
        if u["profile_picture"]:
            avatar(u["username"], u["profile_picture"])
    print(f"Avatars: {sum(1 for u in users if u['profile_picture'])} drawn")


if __name__ == "__main__":
    main()
