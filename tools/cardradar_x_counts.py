#!/usr/bin/env python3
"""Estimate X API candidate volume without fetching posts or images."""
import argparse
import ast
import json
import os
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

URL = 'https://api.x.com/2/tweets/counts/recent'
PILOT = ('ds_nipponbashi', 'ds_nipponbashi2', 'ds_nipponbashi3')
STORE_RULES = Path(__file__).resolve().parents[1] / 'test.py'
KEYWORDS = {
    'focused': '(ポケカ OR ポケモンカード OR Pokemon) (買取 OR 買取表 OR WANTED OR 買取募集 OR 最低保証)',
    'wide': '((ポケカ OR ポケモンカード OR Pokemon) (買取 OR WANTED OR 募集 OR 最低保証) OR (買取表 OR 買取リスト OR 強化買取 OR 高価買取))',
}
MAX_QUERY_BYTES = 500
MAX_REQUESTS = 8


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def source_accounts(path=STORE_RULES):
    module = ast.parse(path.read_text(encoding='utf-8-sig'))
    definitions = [
        node.value for node in module.body if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == 'SOURCES' for t in node.targets)
    ]
    if len(definitions) != 1:
        raise ValueError('Expected one SOURCES definition in test.py')
    accounts = []
    for node in ast.walk(definitions[0]):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == 'x_search_url' and node.args
                and isinstance(node.args[0], ast.Constant)):
            name = node.args[0].value
            if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_]{1,15}', name):
                raise ValueError('Unsupported X account in SOURCES')
            accounts.append(name.lower())
    if not accounts:
        raise ValueError('No X accounts found in SOURCES')
    return tuple(dict.fromkeys(accounts))


def queries(accounts, rule):
    def make(names):
        from_clause = ' OR '.join('from:' + name for name in names)
        return '(' + from_clause + ') ' + KEYWORDS[rule] + ' has:images -is:retweet'
    result = []
    group = []
    for name in dict.fromkeys(accounts):
        if not re.fullmatch(r'[a-z0-9_]{1,15}', name):
            raise ValueError('Invalid X account')
        if group and len(make(group + [name]).encode()) > MAX_QUERY_BYTES:
            result.append(make(group))
            group = []
        group.append(name)
    if group:
        result.append(make(group))
    if not result or len(result) > MAX_REQUESTS or any(len(x.encode()) > MAX_QUERY_BYTES for x in result):
        raise ValueError('Query plan exceeds the safety budget')
    return result


def count(payload):
    meta = payload.get('meta') or {}
    if payload.get('errors') or meta.get('next_token'):
        raise ValueError('X returned partial results; no estimate was produced')
    for key in ('total_post_count', 'total_tweet_count'):
        value = meta.get(key)
        if type(value) is int and value >= 0:
            return value
    raise ValueError('Missing valid count in X response')


def request_count(token, query, start, end):
    args = {
        'query': query, 'granularity': 'day',
        'start_time': start, 'end_time': end,
    }
    request = Request(URL + '?' + urlencode(args), headers={'Authorization': 'Bearer ' + token})
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            return count(json.load(response))
    except HTTPError as error:
        raise ValueError(f'X API returned HTTP {error.code}. No automatic retry was made.') from None
    except URLError:
        raise ValueError('X API could not be reached. No automatic retry was made.') from None


def measurement(plan, token, now=None):
    end = (now or datetime.now(timezone.utc)) - timedelta(minutes=1)
    start = end - timedelta(days=6, hours=23, minutes=55)
    iso = lambda date: date.strftime('%Y-%m-%dT%H:%M:%SZ')
    counts = [request_count(token, query, iso(start), iso(end)) for query in plan]
    per_day = Decimal(sum(counts)) / (Decimal((end-start).total_seconds()) / Decimal(86400))
    return {'window_utc': [iso(start), iso(end)], 'counts': counts, 'total': sum(counts),
            'average_per_day': round(per_day, 2),
            'posts_only_usd_30_days': round(per_day * Decimal('0.005') * 30, 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=('pilot', 'all'), default='pilot')
    parser.add_argument('--rule', choices=sorted(KEYWORDS), default='wide')
    parser.add_argument('--live', action='store_true', help='explicitly send billable Counts requests')
    args = parser.parse_args()
    try:
        accounts = PILOT if args.scope == 'pilot' else source_accounts()
        plan = queries(accounts, args.rule)
        cost = Decimal('0.005') * len(plan)
        if not args.live:
            print(json.dumps({'scope': args.scope, 'rule': args.rule, 'accounts': len(accounts),
                              'queries': plan, 'count_requests': len(plan),
                              'estimated_counts_usd': str(cost)}, ensure_ascii=False, indent=2))
            return
        token = os.getenv('CARDRADAR_X_BEARER_TOKEN', '').strip()
        if not token:
            raise ValueError('CARDRADAR_X_BEARER_TOKEN is not set; no request was sent')
        header = ['# CardRadar X候補件数', f'- 対象: {len(accounts)}アカウント（{args.rule}）',
                  f'- 最大リクエスト: {len(plan)}回（公式の公表レートで ${cost}）']
        print('\n'.join(header), flush=True)
        m = measurement(plan, token)
        lines = header + [f"- 集計期間 (UTC): {m['window_utc'][0]} – {m['window_utc'][1]}",
                          f"- 候補: 計 {m['total']} 件、1日平均 {m['average_per_day']} 件",
                          f"- 30日分の投稿取得料の試算（画像等は別、公開や投稿取得は未実施）: ${m['posts_only_usd_30_days']}"]
        print('\n'.join(lines[len(header):]))
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
                summary.write('\n'.join(lines) + '\n')
    except (ValueError, OSError, KeyError, TypeError) as error:
        raise SystemExit(str(error)) from None


if __name__ == '__main__':
    main()
