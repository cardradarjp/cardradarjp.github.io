"""Prepare a CardRadar refresh in a staging directory. Never publishes a site."""
import argparse
from datetime import datetime, timedelta, timezone
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import test as renderer
from cardradar_replay import replay, save_snapshot


SEARCH = 'https://api.x.com/2/tweets/search/recent'
PILOT = {
    'ds_nipponbashi': 'ds-honten-single',
    'ds_nipponbashi2': 'ds-dora2-single',
    'ds_nipponbashi3': 'ds-dora3-single',
}
FOLLOW_WORDS = '(ポケカ OR ポケモンカード OR Pokemon) (買取 OR 買取表 OR WANTED OR 買取募集 OR 最低保証)'
STAMP = '%Y-%m-%dT%H:%M:%SZ'
JST = timezone(timedelta(hours=9))
ASSET = re.compile(r'assets/(?:demo-[a-z0-9-]+\.svg|approved/[a-z0-9][a-z0-9_.-]*\.(?:png|jpg|jpeg|webp))\Z')
PAGE_SIZE = 10


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request_json(opener, token, params):
    request = Request(SEARCH + '?' + urlencode(params), headers={'Authorization': 'Bearer ' + token})
    try:
        with opener.open(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as error:
        raise ValueError(f'X API returned HTTP {error.code}; no retry or publication') from None
    except URLError:
        raise ValueError('X API could not be reached; no retry or publication') from None


def fetch_pilot(snapshot, token, max_pages=1, now=None, request_fn=request_json):
    """One account per query; only the latest window, then only IDs after its saved cursor."""
    if max_pages not in (1, 2, 3):
        raise ValueError('max_pages must be between 1 and 3')
    if not token:
        raise ValueError('No X token; no request sent')
    now = now or datetime.now(timezone.utc)
    base = snapshot.get('start_at')
    if not base:
        raise ValueError('Missing activation timestamp; no historical backfill is allowed')
    start = datetime.strptime(base, STAMP).replace(tzinfo=timezone.utc)
    cutoff = now - timedelta(seconds=15)
    saved = snapshot.get('cursors', {})
    for account in PILOT:
        if not saved.get(account) and (start >= cutoff or now - start >= timedelta(days=7)):
            raise ValueError('Activation window is not ready or is too old; no request sent')
    opener = build_opener(NoRedirect())
    batches = {}
    for account in PILOT:
        params = {
            'query': f'from:{account} {FOLLOW_WORDS} has:images -is:retweet',
            'max_results': PAGE_SIZE, 'sort_order': 'recency',
            'tweet.fields': 'author_id,created_at,attachments,referenced_tweets,note_tweet',
            'expansions': 'attachments.media_keys', 'media.fields': 'type',
            'end_time': cutoff.strftime(STAMP),
        }
        if saved.get(account):
            cursor = saved[account]
            if not isinstance(cursor, str) or not re.fullmatch(r'[1-9][0-9]{0,19}', cursor):
                raise ValueError('Invalid stored cursor')
            params['since_id'] = cursor
        else:
            params['start_time'] = base
        pages = []
        for _ in range(max_pages):
            page = request_fn(opener, token, params)
            if not isinstance(page, dict) or page.get('errors'):
                raise ValueError('Incomplete X response; no output was changed')
            rows = page.get('data', [])
            authors = {record.get('author_id') for record in rows}
            if None in authors or len(authors) > 1:
                raise ValueError('Unexpected multiple or missing authors in a single-account query')
            # The from: query supplies the known username; no extra user expansion.
            page.setdefault('includes', {})['users'] = [
                {'id': author, 'username': account} for author in authors
            ]
            pages.append(page)
            next_token = (page.get('meta') or {}).get('next_token')
            if not next_token:
                break
            params['next_token'] = next_token
        if (pages[-1].get('meta') or {}).get('next_token'):
            raise ValueError('Pilot fetch hit its page budget; no cursor advanced')
        batches[account] = pages
    return batches


def _render_path(path, markup):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markup, encoding='utf-8')


def _source_links(rows):
    if not rows:
        return ''
    items = []
    for post in rows[:20]:
        url = post['tweet_url']
        if not url.startswith('https://x.com/'):
            continue
        items.append(f'<li>{escape(post.get("shop_name",""))}：'
                     f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">Xで元投稿を開く</a></li>')
    return ('<section class="area-description" aria-label="画像なしの新着"><h2>画像なしの新着</h2>'
            '<p>画像は元の投稿で確認できます。</p><ul>' + ''.join(items) + '</ul></section>') if items else ''


def stage_snapshot(snapshot, out, asset_files):
    """Build the existing area's pages in a fresh directory; never overwrite the live checkout."""
    out = out.resolve()
    if out.exists() or out.is_relative_to(ROOT):
        raise ValueError('Use a new output directory outside the repository')
    needed_assets = {u for row in snapshot['rows'] for u in row.get('image_urls', []) if isinstance(u, str) and ASSET.fullmatch(u)}
    if needed_assets.difference(asset_files):
        raise ValueError('An asset required by the saved display is missing; old site remains untouched')
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix='cardradar-build-') as staging:
        bundle = Path(staging) / 'bundle'
        site = bundle / 'site'
        site.mkdir(parents=True)
        save_snapshot(bundle / 'snapshot.json', snapshot)
        posts = renderer.posts_by_source_from_data(snapshot['rows'])
        updated = datetime.now(JST).strftime('%Y/%m/%d %H:%M')
        page = renderer.build_area_page(posts, updated)
        links = _source_links(snapshot.get('link_only', []))
        if links:
            page = page.replace('<div class="search-area" id="searchArea">', links + '\n<div class="search-area" id="searchArea">', 1)
        _render_path(site/'osaka-nihonbashi.html', page)
        for name, build in (('index.html', renderer.build_index_page), ('osaka.html', renderer.build_osaka_page)):
            _render_path(site / name, build(updated))
        for shop in renderer.get_physical_shops('osaka-nihonbashi'):
            page = renderer.build_store_page(shop, posts, updated)
            for served_path in asset_files:
                page = page.replace(served_path, '../' + served_path)
            _render_path(site/'stores'/(shop['shop_slug']+'.html'), page)
        for name in ('cardradar-theme.css', 'cardradar-header-logo-transparent.png'):
            target = site/'assets'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/'assets'/name, target)
        icon = ROOT/'icon-512.png'
        shutil.copyfile(icon if icon.exists() else ROOT/'assets'/'cardradar-header-logo-transparent.png',
                        site/'icon-512.png')
        for served_path, file_path in asset_files.items():
            target = site / served_path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file_path, target)
        bundle.rename(out)


def config(asset_root, asset_manifest):
    if not asset_manifest:
        return {}, {}
    if asset_root is None:
        raise ValueError('Asset root is required with a manifest')
    directory = asset_root.resolve()
    lookup = json.loads(asset_manifest.read_text(encoding='utf-8'))
    if not isinstance(lookup, dict):
        raise ValueError('Expected a media-key-to-local-path map')
    files = {}
    for key, path in lookup.items():
        if not isinstance(path, str) or not ASSET.fullmatch(path):
            raise ValueError('Unsafe asset path')
        target = (directory / path).resolve()
        if not target.is_relative_to(directory) or not target.is_file():
            raise ValueError('Missing or unsafe asset file')
        files[path] = target
    return lookup, files


def run(snapshot, batches, out, lookup=None, files=None):
    stores = {name: renderer.get_source(source) for name, source in PILOT.items()}
    if not all(stores.values()):
        raise ValueError('Pilot stores no longer match the legacy renderer')
    latest, stats = replay(snapshot, batches, stores, renderer.normalize_post,
                           lambda p: not renderer.is_non_pokemon_post(p) and not renderer.is_non_buy_notice_post(p),
                           local_assets=lookup or {})
    if not stats['added_images'] and not stats['added_links']:
        # Still retain the search cursor, which can advance past discarded results.
        stats['display_delta'] = 'unchanged'
    stage_snapshot(latest, out, files or {})
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    pick = p.add_mutually_exclusive_group(required=True)
    pick.add_argument('--fixture', type=Path, help='Local response pages, grouped by account')
    pick.add_argument('--live-preview', action='store_true', help='Explicitly request potentially billable API reads')
    p.add_argument('--state', type=Path, help='Prior snapshot.json; omit in fixture mode to use archived data')
    p.add_argument('--asset-manifest', type=Path)
    p.add_argument('--asset-root', type=Path)
    p.add_argument('--max-pages-per-account', type=int, default=1, choices=(1,2,3))
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    try:
        if a.out.exists() or a.out.resolve().is_relative_to(ROOT):
            raise ValueError('Use a new output directory outside the repository')
        if a.state:
            snapshot = json.loads(a.state.read_text(encoding='utf-8'))
        else:
            snapshot = {'rows':json.loads((ROOT/'data.json').read_text(encoding='utf-8')), 'cursors':{}}
        lookup, files = config(a.asset_root, a.asset_manifest)
        if a.live_preview:
            if os.getenv('CARDRADAR_ENABLE_PAID_X') != '1' or not a.state:
                raise ValueError('Live purchase of API reads is disabled without explicit activation and a saved state')
            batch = fetch_pilot(snapshot, os.getenv('CARDRADAR_X_BEARER_TOKEN','').strip(), a.max_pages_per_account)
        else:
            batch = json.loads(a.fixture.read_text(encoding='utf-8'))
        stats = run(snapshot, batch, a.out, lookup, files)
        print(json.dumps({'site_published': False, 'output': str(a.out), **stats}, ensure_ascii=False))
    except (ValueError, TypeError, OSError, KeyError) as error:
        raise SystemExit(str(error)) from None


if __name__ == '__main__':
    main()
