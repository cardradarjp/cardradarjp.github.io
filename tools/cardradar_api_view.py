"""Convert a saved X API v2 response to CardRadar's existing display format.

No HTTP client, secrets, or publication side effects are used by this module.
"""
from dataclasses import dataclass
import re
from urllib.parse import urlsplit


ID = re.compile(r'[1-9][0-9]{0,19}\Z')
ACCOUNT = re.compile(r'[a-z0-9_]{1,15}\Z', re.IGNORECASE)
ASSET = re.compile(r'assets/demo-[a-z0-9-]+\.svg\Z')
LOCAL_ASSET = re.compile(r'assets/approved/[a-z0-9][a-z0-9_.-]*\.(?:png|jpg|jpeg|webp)\Z')
PHOTO = re.compile(r'/media/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png|webp)\Z', re.IGNORECASE)
STAMP = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z\Z')


@dataclass
class Converted:
    image_posts: list
    link_only: list
    ignored: int


def convert(payload, stores, normalize, keep, approve_photo=None, approved_demo_assets=None, local_assets=None):
    """Unapproved or unavailable photos yield a plain source link, not a blank image.

    `stores` maps lowercased X usernames to CardRadar source records.
    `approve_photo` is an explicit caller-supplied permission check for a real photo.
    `approved_demo_assets` is an offline lookup from media key to local SVG.
    """
    if not isinstance(payload, dict) or payload.get('errors') or payload.get('meta', {}).get('next_token'):
        raise ValueError('Use only a complete successful API response')
    includes = payload.get('includes', {})
    accounts = {a.get('id'): str(a.get('username') or '').lower()
                for a in includes.get('users', [])}
    media = {m.get('media_key'): m for m in includes.get('media', [])}
    demo = approved_demo_assets or {}
    local = local_assets or {}
    seen = set()
    result = Converted([], [], 0)
    for post in payload.get('data', []):
        ident = post.get('id', '')
        account = accounts.get(post.get('author_id'), '')
        created = post.get('created_at', '')
        body = (post.get('note_tweet') or {}).get('text') or post.get('text', '')
        if (
            not isinstance(ident, str) or not ID.fullmatch(ident) or ident in seen
            or not ACCOUNT.fullmatch(account) or account not in stores
            or not isinstance(created, str) or not STAMP.fullmatch(created)
            or not isinstance(body, str) or not body.strip()
            or any(x.get('type') == 'retweeted' for x in post.get('referenced_tweets', []))
        ):
            result.ignored += 1
            continue
        seen.add(ident)
        item = normalize({
            'status_id': int(ident),
            'tweet_url': f'https://x.com/{account}/status/{ident}',
            'posted_at': created,
            'x_account': account,
            'source_origin': 'x_api',
            'full_text': body[:25000],
            'summary': ' '.join(body.split())[:180],
            'image_urls': [],
        }, stores[account])
        if not keep(item):
            result.ignored += 1
            continue
        for key in (post.get('attachments') or {}).get('media_keys', [])[:4]:
            m = media.get(key, {})
            if m.get('type') != 'photo':
                continue
            local_asset = local.get(key)
            if isinstance(local_asset, str) and (LOCAL_ASSET.fullmatch(local_asset) or ASSET.fullmatch(local_asset)):
                item['image_urls'].append(local_asset)
                continue
            asset = demo.get(key)
            if asset and ASSET.fullmatch(asset):
                item['image_urls'].append(asset)
                continue
            raw = m.get('url') or ''
            if not isinstance(raw, str) or not raw.startswith('https://pbs.twimg.com/'):
                continue
            try:
                parsed = urlsplit(raw)
            except ValueError:
                continue
            if (
                parsed.netloc == 'pbs.twimg.com' and PHOTO.fullmatch(parsed.path)
                and approve_photo is not None and approve_photo(item, key)
            ):
                item['image_urls'].append('https://pbs.twimg.com' + parsed.path)
        item['image_urls'] = list(dict.fromkeys(item['image_urls']))
        item['image_count'] = len(item['image_urls'])
        (result.image_posts if item['image_urls'] else result.link_only).append(item)
    for rows in (result.image_posts, result.link_only):
        rows.sort(key=lambda row: row['status_id'], reverse=True)
    return result


def next_since_id(previous, pages, persisted):
    """Only advance a search group's cursor when all its data were saved successfully."""
    if not persisted or not pages or any(p.get('errors') for p in pages):
        return previous
    if (pages[-1].get('meta') or {}).get('next_token'):
        return previous
    ids = [p.get('id') for page in pages for p in page.get('data', [])]
    if any(not isinstance(v, str) or not ID.fullmatch(v) for v in ids):
        return previous
    return max(ids + ([previous] if previous else []), key=int, default=None)
