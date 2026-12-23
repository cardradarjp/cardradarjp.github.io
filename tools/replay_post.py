"""Private replay of one saved post. No network, production adapter or checked-in fixtures."""
import argparse
from datetime import datetime
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

import register_posters as posters

PAGE = "osaka-nihonbashi.html"
MANUAL = "manual-posts-integration.js"
MOCK = "mock-142"
LABEL = "【テスト専用・保存投稿の再生】"


def digest(content):
    return sha256(content).hexdigest()


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected template: " + old[:40])
    return text.replace(old, new)


def parse(source):
    prefix, text = source.split("const data=")
    data, end = json.JSONDecoder().raw_decode(text)
    return prefix + "const data=", data, text[end:]


def select(data, status):
    if not re.fullmatch(r"[0-9]{18,19}", status):
        raise ValueError("Expected an existing saved post ID")
    [(key, item)] = [(k, v) for k, v in data["media"].items() if k.endswith("_" + status)]
    author = re.fullmatch(r"https://x\.com/(\w+)/status/" + status, item["tweet_url"])[1]
    [article] = [t for t in data["timeline"] if f'data-status="{status}"' in t]
    marker = f'data-cr-source="{status}"'
    [store] = [s for s in data["stores"] if any(marker in h for h in s["html"])]
    cards = [h for h in store["html"] if marker in h]
    urls = item["image_urls"]
    for html in (article, "".join(cards)):
        if re.findall(r'<img src="(https://pbs\.twimg\.com/media/[^"]+)"', html) != urls:
            raise ValueError("Attachment order mismatch")
    when = datetime.fromisoformat(re.search(r'<time datetime="([^"]+)"', article)[1])
    if not urls or not when.tzinfo or len(cards) != len(urls) + 1:
        raise ValueError("Incomplete source post")
    record = dict(id=MOCK, source_id=status, author=author, author_id=None,
                  slug=store["slug"], category=item["type_label"], created_at=when.isoformat(),
                  url=item["tweet_url"], provenance="private-saved-replay", attachments=[])
    return record, key, item, article, store, cards


def attach(record, item, samples, state, files):
    """Only saved bytes matching the source snapshot may enter the private preview."""
    for index, url in enumerate(item["image_urls"], 1):
        name = re.fullmatch(r"https://pbs\.twimg\.com/media/([\w-]+)\.jpg", url)[1]
        key = f"replay_{index}"
        info = dict(media_key=f"mock:{index}", filename=name, display_id=key, url=url)
        record["attachments"].append(info)
        path = samples / (name + ".jpg")
        try:
            if path.is_symlink() or not path.is_file():
                info["reason"] = "missing"
                continue
            if path.stat().st_size > 16 * 1024 * 1024:
                info["reason"] = "too_large"
                continue
            raw = path.read_bytes()
            hashed = digest(raw)
            if hashed != state["images"][name]:
                info["reason"] = "unverified_bytes"
                continue
            result = state["cache"][hashed]
            info.update(sha256=hashed, size=result["size"], mode=result["mode"])
            files["assets/" + key + ".jpg"] = raw
        except OSError as error:
            info["reason"] = type(error).__name__
    if any("reason" in x for x in record["attachments"]):
        files.clear()
        return False
    for x in record["attachments"]:
        state["images"][x["display_id"]] = x["sha256"]
    return True


def inject(data, record, key, item, article, store, cards):
    status = record["source_id"]
    urls = {a["url"]: "/assets/" + a["display_id"] + ".jpg?v=" + a["sha256"][:20] for a in record["attachments"]}

    def copy(html):
        # Preserve the real source links and date. Only local DOM identities change.
        html = html.replace(status, MOCK).replace("/status/" + MOCK, "/status/" + status)
        html = html.replace('data-cr-fixture="false"', 'data-cr-fixture="true"')
        html = re.sub(r'(<div class="local-text"[^>]*>)', r"\1" + LABEL, html)
        for url, local in urls.items():
            html = html.replace(url, local)
        return html

    # Tie-break identical timestamps by placing the replay before its source.
    data["timeline"].insert(data["timeline"].index(article), copy(article))
    data["media"][key.replace(status, MOCK)] = dict(item, image_urls=list(urls.values()))
    start = store["html"].index(cards[0])
    store["html"][start:start] = list(map(copy, cards))
    order = []
    for i, html in enumerate(store["html"]):
        sid = re.search(r'data-cr-source="([^"]+)"', html)[1]
        if sid not in order:
            order.append(sid)
        flag = int(order.index(sid) < 3)
        store["html"][i] = re.sub(r'data-range-default="[01]"', f'data-range-default="{flag}"', html)


def compile_preview(root, saved, samples, source_id, previous):
    assets = root / "assets"
    prefix, data, suffix = parse((assets / posters.AREA).read_text())
    pilot = (assets / posters.PILOT).read_text()
    state, fresh = posters.register(data["media"], saved, previous)
    if (len(data["media"]) != 11 or len(state["images"]) != 41
            or not all(v in state["cache"] for v in state["images"].values())
            or posters.render(pilot, state) != pilot):
        raise ValueError("Incomplete or changed base snapshot")
    selected = select(data, source_id)
    record, _, item, _, store, _ = selected
    files = {}
    ready = attach(record, item, samples, state, files)
    if ready:
        inject(data, *selected)
    pilot = posters.render(pilot, state)
    # Resolve the local replay IDs without changing how real X media is handled.
    pilot = once(pilot, "const layout=posterLayouts.get(key);",
                 "const local=url.origin===location.origin && "
                 r"url.pathname.match(/^\/assets\/(replay_\d+)\.jpg$/)?.[1];"
                 "\n    const layout=posterLayouts.get(key||local);")
    manual = (assets / MANUAL).read_text()
    page = (root / PAGE).read_text()
    area = prefix + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + suffix
    # Leave a labelled link in the store until the two photo views are mounted.
    fallback = """
    const group = [...document.querySelectorAll('.store-group')].find(g =>
      g.dataset.search?.startsWith(SHOP + ' '));
    const rail = group?.querySelector('.store-post-carousel');
    if (rail && !rail.querySelector('[data-manual-post][data-status="mock-142"]') &&
        !rail.querySelector('[data-cr-source="mock-142"] .cr-mode')) {
      const card = makeCard(REPLAY);
      Object.assign(card.dataset, {rangeDefault:'0', rangeExpanded:'1',
        brand:group.dataset.brand, search:card._manualItem.store+' '+card._manualItem.category});
      card.querySelector('.manual-post-badge').textContent = 'テスト専用・元投稿';
      card.querySelector('.manual-post-embed').append(makeFallback(card._manualItem));
      rail.prepend(card);
      if (typeof postTimes === 'object') postTimes.set('mock-142',Date.parse(DATE));
    }
"""
    entry = dict(statusId=MOCK, url=record["url"], category=record["category"], store=item["shop_name"])
    fallback = fallback.replace("REPLAY", json.dumps(entry)).replace("SHOP", json.dumps(item["shop_name"]))
    fallback = fallback.replace("DATE", json.dumps(record["created_at"]))
    manual = once(manual, "    ensureStyles();", "    ensureStyles();" + fallback)
    if ready:
        area = once(area, "    document.head.append(railScript);", """
    railScript.addEventListener('load', () => {
      if (timeline.querySelector('[data-cardradar-pilot="mock-142"] .cr-mode') &&
          document.querySelector('.store-post-card[data-cr-source="mock-142"] .cr-mode')) {
        document.querySelector('[data-manual-post="true"][data-status="mock-142"]')?.remove();
        applyFilters();
      }
    });
    document.head.append(railScript);""")
    version = digest((page + manual + area + pilot).encode())[:20]
    page = once(page, MANUAL + "?v=20261222-137", MANUAL + "?v=" + version)
    manual = once(manual, posters.AREA + "?v=8", posters.AREA + "?v=" + version)
    area = once(area, posters.PILOT + "?v=8", posters.PILOT + "?v=" + version)
    for path, text in [(PAGE, page), ("assets/" + MANUAL, manual),
                       ("assets/" + posters.AREA, area), ("assets/" + posters.PILOT, pilot)]:
        files[path] = text.encode()
    return files, state, record, fresh


def verify(work, generation):
    if not re.fullmatch("[0-9a-f]{64}", generation):
        raise ValueError("Invalid generation")
    folder = work / "releases" / generation
    manifest = (folder / "manifest.json").read_bytes()
    if digest(manifest) != generation:
        raise ValueError("Invalid manifest")
    for path, expected in json.loads(manifest).items():
        if digest((folder / path).read_bytes()) != expected:
            raise ValueError("Incomplete generation")
    return folder


def stage(root, saved, work, source=None, samples=None, rollback=None):
    work = work.resolve()
    if work.exists() and work.stat().st_mode & 0o077:
        raise ValueError("Private work directory must be owner-only")
    if (work.is_relative_to(root.resolve()) or work.is_relative_to(saved.resolve())
            or any((p / ".git").exists() for p in [work, *work.parents])):
        raise ValueError("Use a private directory outside the checkout and saved inputs")
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (work / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if rollback:
            generation = rollback
        else:
            cache = work / "analysis.json"
            try:
                previous = json.loads(cache.read_text())
            except (OSError, ValueError):
                previous = None
            files, state, record, fresh = compile_preview(root, saved, samples or saved, source, previous)
            files["record.json"] = json.dumps(record, ensure_ascii=False).encode()
            manifest = json.dumps({k: digest(v) for k, v in files.items()}, sort_keys=True)
            generation = digest(manifest.encode())
            releases = work / "releases"
            releases.mkdir(exist_ok=True)
            if not (releases / generation).exists():
                with tempfile.TemporaryDirectory(dir=releases) as tmp:
                    folder = Path(tmp) / "release"
                    (folder / "assets").mkdir(parents=True)
                    for path, content in files.items():
                        (folder / path).write_bytes(content)
                    (folder / "manifest.json").write_text(manifest)
                    folder.rename(releases / generation)
            posters.atomic(cache, json.dumps(state, separators=(",", ":")))
            print("new hashes", fresh, "images", len(state["images"]))
        folder = verify(work, generation)
        posters.atomic(work / "CURRENT", generation)
        return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saved", type=Path)
    parser.add_argument("work", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--mock-source")
    action.add_argument("--rollback")
    parser.add_argument("--samples", type=Path, help="private subset to simulate unavailable attachments")
    args = parser.parse_args()
    print(stage(Path.cwd(), args.saved, args.work, args.mock_source, args.samples, args.rollback))
