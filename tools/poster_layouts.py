"""Audit local Dragon Star JPEGs. No network, image writes or repository writes.

Run from the repository root with Python 3 and Pillow:
  python tools/poster_layouts.py /path/to/saved/images
Review the printed cells against the originals before copying the final JS
declaration into the area-only section of cardradar-photo-pilot.js.
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageStat


def pixels(image):
    return image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata()


def poster(image, box):
    """Require both a red date badge at top left and a dark footer in each cell."""
    x, y, right, bottom = box
    w, h = right - x, bottom - y
    if not 0.68 < w / h < 0.74:
        return False
    badge = image.crop((x, y, x + round(w * .093), y + round(h * .064)))
    red = sum(r > 128 and g < 88 and b < 115 for r, g, b in pixels(badge))
    footer = image.crop((x, bottom - round(h * .025), right, bottom)).convert("L")
    dark = sum(footer.histogram()[:85])
    return red > badge.width * badge.height * .48 and dark > footer.width * footer.height * .55


def detect(image):
    w, h = image.size
    if poster(image, (0, 0, w, h)):
        return "single", []
    # Candidate rows are weighted by the width of their equal-aspect posters.
    # In a mixed sheet the last two rows are only 2/3 as tall as the first two.
    for mode, counts in [("grid2x2", [2, 2]), ("grid4x2", [4, 4]),
                         ("mixed", [4, 4, 6, 6]), ("notice", [4, 4])]:
        weights = [1 / n for n in counts]
        edges = [round(h * sum(weights[:i]) / sum(weights)) for i in range(len(counts)+1)]
        if len(counts) == 2:
            # Detect a one-pixel offset at the bright top rule following the footer.
            def brightness(y):
                return ImageStat.Stat(image.crop((0, y, w//2, y+1)).convert("L")).mean[0]
            edges[1] = max(range(h//2-1, h//2+2), key=brightness)
        boxes = []
        for n, top, bottom in zip(counts, edges, edges[1:]):
            for x in range(n//2 if mode == "notice" else n):
                boxes.append((round(w*x/n), top, round(w*(x+1)/n), bottom))
        if not all(poster(image, box) for box in boxes):
            continue
        if mode == "notice":
            # Never bisect a continuous pink announcement alongside four posters.
            right = image.crop((w//2, 0, w, h))
            right.thumbnail((64, 64))
            if sum(r > 175 and r-g > 50 and b > 70 for r,g,b in pixels(right)) < .16*right.width*right.height:
                continue
            boxes.append((w//2, 0, w, h))
        return mode, boxes
    return "unknown", []


def main(folder):
    source = Path("assets/cardradar-photo-osaka-nihonbashi.js").read_text(encoding="utf-8")
    bundle = json.JSONDecoder().raw_decode(source.split("const data=", 1)[1])[0]
    layouts = {}
    for post in bundle["timeline"]:
        status = re.search(r'data-status="(\d+)"', post)[1]
        names = re.findall(r'src="https://pbs\.twimg\.com/media/([\w-]+\.jpg)', post)
        for index, name in enumerate(names, 1):
            with Image.open(folder / name) as image:
                mode, boxes = detect(image.convert("RGB"))
                print(status, index, name, mode, len(boxes) or 1, boxes)
                if boxes:
                    layouts.setdefault((mode, image.size, tuple(boxes)), []).append(Path(name).stem)
    print("  const posterLayouts = new Map();")
    for (mode, size, boxes), keys in layouts.items():
        print("  for(const key of " + json.dumps(keys) + "){")
        print("    posterLayouts.set(key, " + json.dumps(dict(mode=mode, size=size, boxes=boxes)) + ");")
        print("  }")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
