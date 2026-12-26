"""Offline test registration from a complete area bundle and saved JPEGs only."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile

from PIL import Image, __version__ as pillow_version
import poster_layouts

VERSION = "1/" + pillow_version
PILOT = "cardradar-photo-pilot.js"
AREA = "cardradar-photo-osaka-nihonbashi.js"
START = "  const posterLayouts = new Map();"
END = "// Join only complete, adjacent 2x2 rectangles."
ROWS = {"grid2x2": (2, 2), "grid4x2": (4, 4), "mixed": (4, 4, 6, 6), "notice": (2, 2)}


def valid(result):
    """Check full coverage and alignment before allowing detailed or automatic cuts."""
    mode, boxes, (w, h) = result["mode"], result["boxes"], result["size"]
    if not all(type(n) is int and n > 0 for n in (w, h)):
        return False
    if mode in ("single", "unknown"):
        return boxes == []
    rows = ROWS[mode]
    if len(boxes) != sum(rows) + int(mode == "notice"):
        return False
    edge = w // 2 if mode == "notice" else w
    if mode == "notice" and boxes[-1] != [edge, 0, w, h]:
        return False
    i = top = 0
    for count in rows:
        bottom = boxes[i][3]
        if type(bottom) is not int or not top < bottom <= h:
            return False
        for col in range(count):
            left, right = round(edge * col / count), round(edge * (col + 1) / count)
            if boxes[i] != [left, top, right, bottom]:
                return False
            if not .68 < (right - left) / (bottom - top) < .74:
                return False
            i += 1
        top = bottom
    return top == h


def analyse(path, cache):
    if path.is_symlink() or not path.is_file():
        return None, {"mode": "missing"}
    if path.stat().st_size > 16 * 1024 * 1024:
        return None, {"mode": "too_large"}
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    try:
        previous = cache[digest]
        if isinstance(previous, dict) and valid(previous):
            return digest, previous
    except (KeyError, IndexError, ValueError, TypeError, ArithmeticError):
        pass
    with Image.open(BytesIO(raw), formats=["JPEG"]) as image:
        w, h = image.size
        if w * h > 16000000 or min(w, h) < 128 or image.getexif().get(274, 1) != 1:
            return None, {"mode": "unsupported"}
        mode, cells = poster_layouts.detect(image.convert("RGB"))
    result = dict(mode=mode, size=[w, h], boxes=[list(c) for c in cells])
    if not valid(result):
        return None, {"mode": "inconsistent"}
    cache[digest] = result
    return digest, result


def checksum(cache):
    return sha256(json.dumps(cache, sort_keys=True).encode()).hexdigest()


def register(media, folder, previous=None, retry=False):
    cache = {}
    if isinstance(previous, dict) and previous.get("version") == VERSION and not retry:
        cache = previous.get("cache", {})
        if not isinstance(cache, dict) or previous.get("checksum") != checksum(cache):
            cache = {}
        else:
            cache = cache.copy()
    old_keys = set(cache)
    ids, used = {}, {}
    for post in media.values():
        urls = post.get("image_urls") if isinstance(post, dict) else None
        if not isinstance(urls, list) or not urls:
            ids["missing:" + str(len(ids))] = "missing_urls"
            continue
        for url in urls:
            match = re.fullmatch(r"https://pbs\.twimg\.com/media/([A-Za-z0-9_-]+)\.jpg(?:\?[^#]*)?", str(url))
            if not match:
                ids["unsupported:" + sha256(str(url).encode()).hexdigest()] = "unsupported_url"
                continue
            if match[1] in ids:
                continue
            key = match[1]
            try:
                digest, result = analyse(folder / (key + ".jpg"), cache)
            except Exception as error:  # A single decoder failure must not cancel the batch.
                digest, result = None, {"mode": "error:" + type(error).__name__}
            if digest:
                used[digest] = result
            ids[key] = digest or result["mode"]
    return dict(version=VERSION, images=ids, cache=used, checksum=checksum(used)), len(used.keys() - old_keys)


def render(template, state):
    groups = {}
    for key, digest in state["images"].items():
        result = state["cache"].get(digest)
        if result and result["boxes"]:
            groups.setdefault(json.dumps(result), []).append(key)
    lines = [START]
    for layout, keys in groups.items():
        lines.extend(["  for(const key of " + json.dumps(keys) + "){",
                      "    posterLayouts.set(key, " + layout + ");", "  }"])
    before, _ = template.split(START)
    _, after = template.split(END)
    return before + "\n".join(lines) + "\n\n" + END + after


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(content.encode())
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def build(assets, folder, output, retry=False, manifest=None):
    if output.resolve() in (assets.resolve(), folder.resolve()):
        raise ValueError("Use a separate test directory")
    if manifest is None:
        source = (assets / AREA).read_text(encoding="utf-8")
        media = json.JSONDecoder().raw_decode(source.split("const data=", 1)[1])[0]["media"]
    else:
        media = json.loads(manifest.read_text(encoding="utf-8"))["media"]
    cache_path = output / "analysis.json"
    try:
        previous = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    state, fresh = register(media, folder, previous, retry)
    template = (assets / PILOT).read_text(encoding="utf-8")
    script = render(template, state)
    atomic(cache_path, json.dumps(state, separators=(",", ":")))
    atomic(output / PILOT, script)
    counts = Counter(state["cache"].get(v, {}).get("mode", v) for v in state["images"].values())
    print(len(media), "posts", len(state["images"]), "images", fresh, "new hashes", dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--assets", type=Path, default=Path("assets"))
    parser.add_argument("--retry", action="store_true")
    parser.add_argument("--manifest", type=Path, help="complete test media snapshot")
    args = parser.parse_args()
    build(args.assets, args.folder, args.output, args.retry, args.manifest)
