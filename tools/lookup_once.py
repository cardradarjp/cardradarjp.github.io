"""One private measurement. Locked until a separately reviewed activation."""
from datetime import datetime, timezone
from http.client import HTTPSConnection
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import parse_qs, urlencode, urlsplit
from zipfile import ZipFile

from selected_lookup import Ledger, LIMIT, ROOT, lookup_plan, normalize, replay, require, select

# No runtime flag can unlock this revision. Bind to one approved ticket and bucket.
APPROVED = None
PREFIX = '/cardradar/first-lookup/'
OWNER = 'cardradarjp'


def fingerprint(rows):
    return replay.digest(json.dumps(rows, sort_keys=True).encode())


def text_fields(post):
    # Retain URL positions against their own text. Never expand or guess labels.
    fields = {}
    for source, item in [('regular', post), ('note_tweet', post.get('note_tweet'))]:
        if item is None:
            continue
        require(isinstance(item['text'], str))
        urls = []
        for entity in item.get('entities', {}).get('urls', []):
            require(isinstance(entity['url'], str) and entity['url'])
            label = entity.get('display_url')
            require(label is None or isinstance(label, str))
            urls.append({k: entity.get(k) for k in ('start','end','url','display_url')})
        fields[source] = dict(text=item['text'], urls=urls)
    return fields


def exchange(method, host, path, headers, body, limit, mime=None):
    # No redirect handling, environment proxy, cookies, shared session or retries.
    conn = HTTPSConnection(host, timeout=20)
    try:
        conn.request(method, path, body=body, headers=headers)
        with conn.getresponse() as res:
            require(res.status == 200 and not res.getheader('Content-Encoding'))
            if mime:
                require(res.getheader('Content-Type', '').split(';')[0].lower() == mime)
            size = res.getheader('Content-Length')
            require(size is None or 0 <= int(size) <= limit)
            data = res.read(limit+1 if size is None else int(size))
            require(len(data) <= limit and (size is None or len(data) == int(size)))
            return data
    finally:
        conn.close()


def signed(url, name, deadline, host, bucket):
    u = urlsplit(url)
    require(re.fullmatch(r'[0-9a-f]{32}\.r2\.cloudflarestorage\.com', host))
    require(re.fullmatch(r'[a-z0-9][a-z0-9-]{1,61}[a-z0-9]', bucket))
    require(url.isascii() and not any(ord(c) <= 32 or ord(c) == 127 for c in url))
    require(u.scheme == 'https' and u.netloc == host and '#' not in url
            and u.path == '/'+bucket+PREFIX+name)
    params = parse_qs(u.query, strict_parsing=True, keep_blank_values=True)
    require(all(len(v) == 1 for v in params.values()))
    require(set(params) <= {'X-Amz-Algorithm','X-Amz-Credential','X-Amz-Date',
                            'X-Amz-Expires','X-Amz-SignedHeaders','X-Amz-Signature',
                            'X-Amz-Content-Sha256','x-id'})
    require(params.get('X-Amz-Content-Sha256', ['UNSIGNED-PAYLOAD']) == ['UNSIGNED-PAYLOAD']
            and params.get('x-id', ['PutObject']) == ['PutObject'])
    scope = params['X-Amz-Credential'][0].split('/')
    require(re.fullmatch('[a-zA-Z0-9]+', scope[0])
            and scope[1:] == [params['X-Amz-Date'][0][:8], 'auto', 's3', 'aws4_request'])
    require(params['X-Amz-Algorithm'] == ['AWS4-HMAC-SHA256'] and
            params['X-Amz-SignedHeaders'] == ['host;if-none-match'] and
            re.fullmatch('[a-f0-9]{64}', params['X-Amz-Signature'][0]))
    start = datetime.strptime(params['X-Amz-Date'][0], '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
    ttl = int(params['X-Amz-Expires'][0])
    require(0 < ttl <= 3600 and start.timestamp() <= datetime.now(timezone.utc).timestamp()
            and start.timestamp()+ttl >= deadline)
    return u.path+'?'+u.query


def execute(ticket, env, work):
    require(not any(k in env for k in ('R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY')))
    require(env['GITHUB_TRIGGERING_ACTOR'] == OWNER and env.get('RUNNER_DEBUG') != '1')
    require(APPROVED and fingerprint(ticket) == APPROVED)
    require(env['GITHUB_REPOSITORY'] == OWNER+'/'+OWNER+'.github.io'
            and env['GITHUB_ACTOR'] == OWNER and env['GITHUB_REF'] == 'refs/heads/main'
            and env['GITHUB_EVENT_NAME'] == 'workflow_dispatch' and env['GITHUB_RUN_ATTEMPT'] == '1'
            and env['GITHUB_SHA'] == env['APPROVED_SHA'] and re.fullmatch('[0-9a-f]{40}', env['GITHUB_SHA'])
            and env['MEASURE'] == 'approve-one-lookup')
    require(all(ticket[k] is True for k in ('terms', 'cost_known', 'balance_checked',
                                           'no_auto_charge', 'exclusive', 'retention_checked')))
    deadline = datetime.fromisoformat(ticket['expires'])
    require(deadline.tzinfo and 0 < (deadline-datetime.now(timezone.utc)).total_seconds() <= 840)
    def check_time():
        require(datetime.now(timezone.utc) < deadline)

    registered = json.loads((ROOT/'manual_posts.json').read_text())
    require(ticket['registered_snapshot'] == fingerprint(registered))
    # Only an explicitly approved trailing append may already be registered.
    n = ticket['appended']
    require(type(n) is int and n in (0, len(ticket['registrations'])))
    if n:
        for row, saved in zip(ticket['registrations'], registered[-n:], strict=True):
            require(all(row[k] == saved[k] for k in ('url','account','statusId','store','category')))
    batch = select(ticket['registrations'], before=registered[:-n] if n else registered)
    require(len(batch) == len(ticket['registrations']) and set(batch) == set(ticket['authors']))
    require(all(re.fullmatch('[1-9][0-9]{0,19}', v) for v in ticket['authors'].values()))
    photos = ticket['photos']
    require(type(photos) is bool and (not photos or
            (env.get('PHOTOS') == 'approve-12-96MiB' and ticket['photo_rights'] is True)))
    charge = len(batch)*27
    require(type(ticket['remaining_tenths_yen']) is int and charge <= ticket['remaining_tenths_yen'] <= 6500)
    # Destination is pinned by the approved fingerprint, never published in Git.
    host, bucket = ticket['r2_host'], ticket['r2_bucket']
    targets = {k: signed(env[k], name, deadline.timestamp(), host, bucket) for k, name in
               [('RESERVE_PUT', 'reservation.json'), ('RESULT_PUT', 'result.zip')]}
    token = env['CARDRADAR_X_BEARER_TOKEN']
    require(re.fullmatch(r'[A-Za-z0-9._~%+/=-]{20,4096}', token))
    ledger = Ledger(work)
    ledger.reserve(batch, True)
    reservation = dict(ticket=APPROVED, ids=list(batch), tenths_yen=charge, attempts=1,
                       run=env['GITHUB_RUN_ID'], sha=env['GITHUB_SHA'], photos=photos)
    def put(key, payload):
        check_time()
        exchange('PUT', host, targets[key], {'If-None-Match':'*'}, payload, 0)

    try:
        put('RESERVE_PUT', json.dumps(reservation).encode())
        plan = lookup_plan(batch)
        check_time()
        raw = exchange('GET', 'api.x.com', plan['path']+'?'+urlencode(plan['params']),
                       {'Authorization':'Bearer '+token}, None, 2*1024**2, 'application/json')
        response = json.loads(raw)
        require(not response.get('errors') and len(response['data']) == len(batch))
        grants = {}
        require(not response.get('meta', {}).get('next_token'))
        require({u['id'] for u in response['includes']['users']} == set(ticket['authors'].values()))
        require(all(u.get('protected') is False and not u.get('withheld')
                    for u in response['includes']['users']))
        for post in response['data']:
            sid = post['id']
            require(post['author_id'] == ticket['authors'][sid] and not post.get('withheld')
                    and post['edit_history_tweet_ids'] == [sid])
            keys = post.get('attachments', {}).get('media_keys', [])
            require(len(set(keys)) == len(keys) <= 4)
            if photos:
                grants[sid] = dict(author_id=post['author_id'], media={
                    m['media_key']: dict(url=m.get('url')) for m in response['includes'].get('media', [])
                    if m['media_key'] in keys})
        evidence = {}
        def receive(photo, name):
            path = work/name
            if not path.exists():
                check_time()
                require(len(evidence) < 12)
                data = exchange('GET', 'pbs.twimg.com', '/media/'+name, {}, None, LIMIT, 'image/jpeg')
                path.write_bytes(data)
            digest = replay.digest(path.read_bytes())
            key = photo['media_key']
            evidence[key] = dict(sha256=digest, url=photo['url'], bytes=path.stat().st_size)
            for grant in grants.values():
                if key in grant['media']:
                    grant['media'][key]['sha256'] = digest
            return path

        state = dict(images={}, cache={})
        rows, files = normalize(batch, response, grants, work, state, ledger,
                                receive=receive, measurement=True)
        require(len(rows) == len(batch))
        if photos:
            require(all(len(r['photos']) == len(grants[r['id']]['media']) for r in rows))
        for row in rows:
            row['author_id'] = ticket['authors'][row['id']]
            row['text_fields'] = text_fields(next(p for p in response['data'] if p['id'] == row['id']))
        result = dict(reservation=reservation, records=rows, evidence=evidence, layouts=state)
        buf = BytesIO()
        with ZipFile(buf, 'w') as archive:
            archive.writestr('receipt.json', json.dumps(result))
            for name, content in files.items():
                archive.writestr(name, content)
        put('RESULT_PUT', buf.getvalue())
        ledger.finish(True)
    except Exception:
        ledger.finish(False)
        raise


def main():
    if not APPROVED:
        raise SystemExit('LOCKED. No transmission.')
    try:
        handoff = Path(os.environ['RUNNER_TEMP'])/'lookup-puts.json'
        try:
            puts = json.loads(handoff.read_text())
        finally:
            handoff.unlink(missing_ok=True)
        require(set(puts) == {'RESERVE_PUT', 'RESULT_PUT'})
        with tempfile.TemporaryDirectory() as tmp:
            execute(json.loads(os.environ['MEASUREMENT_TICKET']), dict(os.environ, **puts), Path(tmp))
    except Exception:
        raise SystemExit('STOP. Verify reservation and billing. Do not retry.') from None
    print('Private receipt stored. Reconcile billing. Do not retry.')


if __name__ == '__main__':
    main()
