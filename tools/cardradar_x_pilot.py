#!/usr/bin/env python3
"""CardRadar X API pilot. By default, run with a fixture; live reads are explicit."""
import argparse
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

API_URL = 'https://api.x.com/2/tweets/search/recent'
STORES = {
    'ds_nipponbashi': 'ドラスタ日本橋本店',
    'ds_nipponbashi2': 'ドラスタ日本橋2号店',
    'ds_nipponbashi3': 'ドラスタ日本橋3号店',
}
POST_ID = re.compile(r'[1-9][0-9]{0,19}')
PHOTO_REQUIRED = '(買取 OR 買取表 OR 強化買取 OR 高価買取 OR 買取情報)'
QUERY = '(' + ' OR '.join('from:' + user for user in STORES) + ') ' + PHOTO_REQUIRED + ' has:images -is:retweet -is:reply'
MAX_RESULTS = 10


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def as_id(value):
    if isinstance(value, str) and POST_ID.fullmatch(value):
        return value
    raise ValueError('Invalid Post ID')


def timestamp(value):
    if isinstance(value, str):
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if result.tzinfo is not None:
            return result
    raise ValueError('Invalid Post timestamp')


def preview(payload):
    if payload.get('errors'):
        raise ValueError('X returned errors; refusing to advance the preview')
    if payload.get('meta', {}).get('next_token'):
        raise ValueError('More than 10 matches; narrow the pilot window before retrying')
    users = {user['id']: user['username'].lower() for user in payload.get('includes', {}).get('users', [])}
    posts = {}
    for post in payload.get('data', []):
        account = users.get(post.get('author_id'))
        if account not in STORES:
            continue
        body = post.get('text', '')
        if ('BOX' in body.upper() or 'ボックス' in body
                or '遊戯王' in body or 'ワンピース' in body or 'ガンダム' in body):
            continue
        if '買取' not in body:
            continue
        ident = as_id(post.get('id'))
        created = timestamp(post.get('created_at')).isoformat(timespec='seconds')
        posts[ident] = {'statusId': ident, 'account': account, 'store': STORES[account],
                        'postedAt': created, 'url': f'https://x.com/{account}/status/{ident}'}
    return {'matched': len(posts), 'posts': sorted(posts.values(), key=lambda post: int(post['statusId']), reverse=True)}


def read_live(token, hours):
    start = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%SZ')
    params = urlencode({'query': QUERY, 'tweet.fields': 'author_id,created_at', 'expansions': 'author_id',
                        'user.fields': 'username', 'max_results': MAX_RESULTS, 'start_time': start})
    request = Request(f'{API_URL}?{params}', headers={'Authorization': f'Bearer {token}'})
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as error:
        raise ValueError(f'X API returned HTTP {error.code}; no retry was performed') from None
    except URLError:
        raise ValueError('X API could not be reached; no retry was performed') from None


def main():
    args = argparse.ArgumentParser(description=__doc__)
    selection = args.add_mutually_exclusive_group(required=True)
    selection.add_argument('--fixture', type=Path)
    selection.add_argument('--live', action='store_true', help='explicitly make one potentially billable official API request')
    selection.add_argument('--show-query', action='store_true')
    args.add_argument('--hours', type=int, choices=(1, 3, 6, 12, 24), default=6)
    args = args.parse_args()
    try:
        if args.show_query:
            print(QUERY)
            return
        if args.live:
            token = os.getenv('CARDRADAR_X_BEARER_TOKEN', '').strip()
            if not token:
                raise ValueError('CARDRADAR_X_BEARER_TOKEN is not configured; no request was sent')
            data = read_live(token, args.hours)
        else:
            data = json.loads(args.fixture.read_text(encoding='utf-8'))
        print(json.dumps(preview(data), ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as error:
        raise SystemExit(str(error)) from None


if __name__ == '__main__':
    main()
