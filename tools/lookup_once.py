"""One private measurement. Locked until a separately reviewed activation."""
from datetime import datetime, timezone, timedelta
from base64 import b64encode, b64decode
from hashlib import sha256
from http.client import HTTPSConnection
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile
import socket
import ssl
from http.client import HTTPException
from urllib.parse import parse_qs, urlencode, urlsplit
from zipfile import ZipFile

from sign_lookup import PREFIX, paths, scope, GENERATION, LIMIT_TENTHS, approved_mode, allowances
from selected_lookup import directory, Ledger, LIMIT, ROOT, lookup_plan, normalize, require, select

APPROVED = None  # legacy ticket path stays locked
OWNER = 'cardradarjp'


def fingerprint(rows):
    return sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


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


def failure_code(error):
    # Never interpolate exception text, response content, headers or request values.
    for kind, code in ((socket.gaierror, 'DNS'), (ssl.SSLError, 'TLS'),
                       (TimeoutError, 'TIMEOUT'), (ConnectionError, 'CONNECTION'),
                       (HTTPException, 'PROTOCOL'), (json.JSONDecodeError, 'JSON'),
                       (UnicodeError, 'ENCODING'), (KeyError, 'MISSING_OR_UNKNOWN'),
                       ((TypeError, AttributeError, IndexError), 'SCHEMA'),
                       (ValueError, 'VALIDATION'), (OSError, 'IO')):
        if isinstance(error, kind):
            return code
    return 'UNKNOWN'


def decode_lookup(raw, expected):
    print('X_JSON', flush=True)
    response = json.loads(raw)
    includes = response.get('includes', {})
    posts, errors = response.get('data', []), response.get('errors', [])
    profiles, media = includes.get('users', []), includes.get('media', [])
    require(all(isinstance(v, list) for v in (posts, errors, profiles, media)))
    print(f'X_COUNTS expected={expected} posts={len(posts)} missing={max(0,expected-len(posts))} '
          f'users={len(profiles)} media={len(media)} errors={len(errors)}', flush=True)
    if errors:
        print('X_PARTIAL' if posts else 'X_ERRORS', flush=True)
        raise ValueError()
    require(len(posts) == expected)
    print('POST_FIELDS', flush=True)
    for post in posts:
        for current, legacy in [('edit_history_post_ids', 'edit_history_tweet_ids'),
                                ('note_post', 'note_tweet')]:
            if current in post:
                require(post.setdefault(legacy, post[current]) == post[current])
        require(post['edit_history_tweet_ids'] == [post['id']] and 'withheld' not in post)
    return response


def exchange(method, host, path, headers, body, limit, mime=None, *, slot_probe=False):
    # No redirect handling, environment proxy, cookies, shared session or retries.
    conn = HTTPSConnection(host, timeout=20)
    try:
        conn.request(method, path, body=body, headers=headers)
        print('WAIT_RESPONSE', flush=True)
        with conn.getresponse() as res:
            require(type(res.status) is int and 100 <= res.status <= 599)
            print(f'HTTP_{res.status}', flush=True)
            if host == 'api.x.com':
                print('X_REQUEST_ID_PRESENT' if res.getheader('x-request-id') else 'X_REQUEST_ID_ABSENT', flush=True)
            if slot_probe and method == 'GET' and res.status == 404:
                # Absence never authorizes spending. Only a fresh conditional PUT can.
                return None
            require(res.status == 200)
            print('HEADERS', flush=True)
            require(not res.getheader('Content-Encoding'))
            if mime:
                require(res.getheader('Content-Type', '').split(';')[0].strip().lower() == mime)
            size = res.getheader('Content-Length')
            require(size is None or 0 <= int(size) <= limit)
            print('READ', flush=True)
            data = res.read(limit+1 if size is None else int(size))
            require(len(data) <= limit and (size is None or len(data) == int(size)))
            return data
    finally:
        conn.close()


def signed(url, name, deadline, host, bucket, get=False):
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
            params['X-Amz-SignedHeaders'] == ['host' if get else 'host;if-none-match'] and
            re.fullmatch('[a-f0-9]{64}', params['X-Amz-Signature'][0]))
    start = datetime.strptime(params['X-Amz-Date'][0], '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
    ttl = int(params['X-Amz-Expires'][0])
    require(0 < ttl <= 900 and start.timestamp() <= datetime.now(timezone.utc).timestamp()
            and start.timestamp()+ttl >= deadline)
    return u.path+'?'+u.query


def validate_user(handle, slug, u):
    require(u['slug'] == slug and handle == u['handle'] == u['username'].lower())
    require(re.fullmatch('[1-9][0-9]{0,19}', u['id']) and isinstance(u['name'], str) and u['name'].strip())
    require(re.fullmatch(r'https://pbs\.twimg\.com/[^\s]+', u['profile_image_url']))
    require(u['protected'] is False and u['withheld'] is None)
    require(type(u['ttl_seconds']) is int and 0 < u['ttl_seconds'] <= 30*86400)
    checked = datetime.fromisoformat(u['checked_at'])
    require(checked.tzinfo and checked <= datetime.now(timezone.utc))


def checked(ok, code):
    if not ok:
        print(code, flush=True)
        raise ValueError()


def check_links(posts, authors, batch, media):
    seen, keys = set(), set()
    for post in posts:
        sid = post['id']
        checked(isinstance(sid, str) and sid in batch, 'POST_ID_UNKNOWN')
        checked(sid not in seen, 'POST_ID_DUPLICATE')
        seen.add(sid)
        uid = post.get('author_id')
        checked(uid is not None, 'AUTHOR_MISSING')
        checked(isinstance(uid, str) and bool(re.fullmatch('[1-9][0-9]{0,19}', uid)), 'AUTHOR_TYPE')
        checked(uid == authors[sid], 'AUTHOR_MISMATCH')
        if 'username' in post:
            name = post['username']
            checked(isinstance(name, str) and name.lower() == batch[sid]['account'], 'USERNAME_MISMATCH')
        att = post.get('attachments', {})
        checked(isinstance(att, dict), 'ATTACHMENT_TYPE')
        values = att.get('media_keys')
        if values is None:
            # Nullable in PostAttachments. Orphan media still fail the exact-set check.
            values = att['media_keys'] = []
        checked(isinstance(values, list) and all(isinstance(k,str) and k for k in values), 'KEY_TYPE')
        checked(len(values) == len(set(values)), 'KEY_DUPLICATE')
        checked(keys.isdisjoint(values), 'KEY_SHARED')
        checked(len(keys) + len(values) <= 12, 'KEY_LIMIT')
        keys.update(values)
    indices = [item.get('media_key') for item in media]
    checked(all(isinstance(k,str) and k for k in indices), 'MEDIA_KEY_TYPE')
    checked(len(set(indices)) == len(indices), 'MEDIA_DUPLICATE')
    checked(not keys.difference(indices), 'MEDIA_MISSING')
    checked(not set(indices).difference(keys), 'MEDIA_EXTRA')


def prepare(env, handoff):
    replay = approved_mode(env)
    require(handoff['sha'] == env['GITHUB_SHA'])
    deadline = datetime.fromisoformat(handoff['expires'])
    require(0 < (deadline-datetime.now(timezone.utc)).total_seconds() <= 600)
    selected = handoff['selection']
    if replay:
        require(selected is None and 'CARDRADAR_X_BEARER_TOKEN' not in env)
    ids = [] if replay else [r['statusId'] for r in selected['registrations']]
    names = scope(replay, ids, handoff['month'])
    urls = handoff['targets']
    require(urls.keys() == names.keys())
    targets = {k:signed(urls[k],v,deadline.timestamp(),handoff['host'],handoff['bucket'],
                        k.endswith('_GET')) for k,v in names.items()}
    saved = None
    if replay:
        print('RESERVE_GET', flush=True)
        saved = json.loads(exchange('GET',handoff['host'],targets['RESERVE_GET'],{},None,65536))
        selected = saved['selection']
    registered = json.loads((ROOT/'manual_posts.json').read_text())
    rows = selected['registrations']
    appended = 3 if len(registered)>=3 and all(
        all(a[k] == b[k] for k in a) for a,b in zip(rows,registered[-3:])) else 0
    plan = dict(selection=selected, generation=GENERATION, photos=False,
                shops={'kuro_tcg':'kuro','cardshop_gotcha':'gotcha','amtaf_shop':'amtaf'},
                cost=81, registered_snapshot=fingerprint(registered))
    require(plan['cost'] <= LIMIT_TENTHS)
    if saved is not None:
        require(saved['ticket'] == fingerprint(plan) and saved['generation'] == GENERATION
                and saved['attempts'] == 1 and saved['tenths_yen'] == plan['cost']
                and saved['photos'] is False and saved['ids'] == [r['statusId'] for r in rows])
    ticket = dict(**selected, appended=appended, stage='combined', run=GENERATION,
                  photos=False, ttl_seconds=30*86400, shops=plan['shops'],
                  registered_snapshot=plan['registered_snapshot'],
                  posts_remaining_tenths_yen=27, users_remaining_tenths_yen=54)
    return ticket, targets, replay, saved, fingerprint(plan), deadline


def reserve_month(month, host, targets, reservation, put):
    require(month == datetime.now(timezone.utc).strftime('%Y%m'))
    require(len(reservation['ids']) == 3 and reservation['tenths_yen'] == LIMIT_TENTHS)
    for i in range(allowances()):
        done = targets.get(f'DONE{i}_GET')
        if done:
            marker = exchange('GET', host, done, {}, None, 4096, slot_probe=True)
            if marker is not None:
                record = json.loads(marker)
                require(record['month'] == month and record['slot'] == i and record['verified'] is True)
                continue
        item = dict(month=month, slot=i, generation=GENERATION, posts=3, users=3,
                    tenths_yen=LIMIT_TENTHS, reservation=fingerprint(reservation))
        # A pending/unknown slot gives 412. Never skip ahead, refund or retry.
        put(f'SLOT{i}_PUT', json.dumps(item).encode())
        return item
    raise ValueError()


def held_body(raw, reservation, acquired):
    body = dict(reservation=fingerprint(reservation), acquired=acquired,
                response=b64encode(raw).decode('ascii'))
    return json.dumps(dict(body=body, digest=fingerprint(body))).encode()


def recover(payload, reservation):
    obj = json.loads(payload)
    body = obj['body']
    checked(fingerprint(body) == obj['digest'] and
            body['reservation'] == fingerprint(reservation), 'HOLD_BINDING')
    stamp = datetime.fromisoformat(body['acquired'])
    checked(datetime.fromisoformat(reservation['started']) <= stamp <= datetime.now(timezone.utc)
            < stamp+timedelta(days=30), 'HOLD_EXPIRED')
    raw = b64decode(body['response'], validate=True)
    require(len(raw) <= 2*1024**2)
    return raw, body['acquired']


def execute(ticket, env, work, handoff=None):
    require(not any(k in env for k in ('R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY')))
    replay = False
    saved = None
    proof = APPROVED
    if handoff is not None:
        ticket, targets, replay, saved, proof, deadline = prepare(env, handoff)
        host = handoff['host']
        names = targets
    else:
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
        if datetime.now(timezone.utc) >= deadline:
            print('EXPIRED', flush=True)
            raise ValueError()

    registered = json.loads((ROOT/'manual_posts.json').read_text())
    require(ticket['registered_snapshot'] == fingerprint(registered))
    # Only an explicitly approved trailing append may already be registered.
    # #196 is metadata only, even with a separately prepared photo ticket.
    require(ticket['photos'] is False and env.get('PHOTOS','skip') == 'skip')
    stage = ticket['stage']
    if handoff is None:
        require(env['STAGE'] == stage)
        names = paths(stage, ticket['run'], ticket['source'])
        host, bucket = ticket['r2_host'], ticket['r2_bucket']
        targets = {k: signed(env[k], name, deadline.timestamp(), host, bucket, k == 'CACHE_GET')
                   for k, name in names.items()}
    if not replay:
        token = env['CARDRADAR_X_BEARER_TOKEN']
        require(re.fullmatch(r'[A-Za-z0-9._~%+/=-]{20,4096}', token))
    ttl = ticket['ttl_seconds']
    require(type(ttl) is int and 0 < ttl <= 30*86400)
    shops = directory()
    cohort = ticket['shops']
    require(isinstance(cohort, dict) and len(cohort) == len(set(cohort.values())) == 3)
    for handle, slug in cohort.items():
        require(shops[handle][0] == slug and shops[handle][2] != 'dragonstar')

    def put(key, payload):
        print(key, flush=True)
        check_time()
        exchange('PUT', host, targets[key], {'If-None-Match':'*'}, payload, 0)
        print(key + '_CONFIRMED', flush=True)

    def budget(cost, account=stage):
        amount = ticket[account+'_remaining_tenths_yen']
        require(type(amount) is int and cost <= amount <= 6500)

    acquired = None
    users = {}
    if 'CACHE_GET' in names:
        check_time()
        cache = json.loads(exchange('GET', host, targets['CACHE_GET'], {}, None, 65536))
        require(fingerprint(cache) == ticket['cache_hash'] and cache['run'] == ticket['source'])
        users = cache['users']
        require(users.keys() == cohort.keys())
        for h, u in users.items():
            validate_user(h, cohort[h], u)
        require(len({u['id'] for u in users.values()}) == len(users))

    def verify_profiles(items, handles):
        pending = set(handles)
        for item in items:
            h = item['username'].lower()
            pending.remove(h)
            require('withheld' not in item and (h not in users or users[h]['id'] == item['id']))
            u = {k:item[k] for k in ('id','username','name','profile_image_url','protected')}
            u.update(slug=cohort[h], handle=h, withheld=None, ttl_seconds=ttl,
                     checked_at=acquired or datetime.now(timezone.utc).isoformat())
            validate_user(h, cohort[h], u)
            users[h] = u
        require(not pending and len({u['id'] for u in users.values()}) == 3)

    if stage == 'users':
        handles = ticket['refresh']
        require(isinstance(handles, list) and 1 <= len(handles) == len(set(handles)) <= 3)
        require(set(handles) <= cohort.keys() and (users or set(handles) == cohort.keys()))
        budget(18*len(handles))
        put('RESERVE_PUT', json.dumps(dict(ticket=APPROVED, attempts=1, sha=env['GITHUB_SHA'],
            run=env['GITHUB_RUN_ID'], tenths_yen=18*len(handles))).encode())
        check_time()
        params = {'usernames':','.join(handles),
                  'user.fields':'username,name,profile_image_url,protected,withheld'}
        raw = exchange('GET', 'api.x.com', '/2/users/by?'+urlencode(params),
                       {'Authorization':'Bearer '+token}, None, 65536, 'application/json')
        response = json.loads(raw)
        require(response.get('errors', []) == [] and 'next_token' not in response.get('meta', {}))
        require(len(response['data']) == len(handles))
        verify_profiles(response['data'], handles)
        put('RESULT_PUT', json.dumps(dict(run=ticket['run'], users=users)).encode())
        return

    n = ticket['appended']
    require(type(n) is int and n in (0, len(ticket['registrations'])))
    if n:
        for row, saved in zip(ticket['registrations'], registered[-n:], strict=True):
            require(all(row[k] == saved[k] for k in ('url','account','statusId','store','category')))
    batch = select(ticket['registrations'], before=registered[:-n] if n else registered)
    combined = stage == 'combined'
    require(len(batch) == len(ticket['registrations']))
    authors = dict(ticket['authors'])
    if combined:
        require(cohort == {'kuro_tcg':'kuro','cardshop_gotcha':'gotcha','amtaf_shop':'amtaf'})
        require({row['account'] for row in batch.values()} == cohort.keys())
        require(authors.keys() <= batch.keys())
        budget(54, 'users')
    else:
        require(set(batch) == authors.keys())
    require(all(re.fullmatch('[1-9][0-9]{0,19}', v) for v in authors.values()))
    photos = ticket['photos']
    require(type(photos) is bool and (not photos or
            (env.get('PHOTOS') == 'approve-12-96MiB' and ticket['photo_rights'] is True)))
    charge = len(batch)*9
    budget(charge, 'posts')
    if combined:
        charge += 54
    else:
        selected = {row['account']:users[row['account']] for row in batch.values()}
        for sid, row in batch.items():
            u = selected[row['account']]
            require(u['id'] == authors[sid] and u['slug'] == row['slug'])
            require(datetime.fromisoformat(u['checked_at']).timestamp()+min(ttl,u['ttl_seconds'])
                    >= deadline.timestamp())
    ledger = Ledger(work)
    ledger.reserve(batch, True)
    reservation = dict(ticket=proof, ids=list(batch), tenths_yen=charge, attempts=1,
                       run=env['GITHUB_RUN_ID'], sha=env['GITHUB_SHA'], photos=photos)
    try:
        if replay:
            reservation = saved
            check_time()
            print('HOLD_GET', flush=True)
            raw, acquired = recover(exchange('GET',host,targets['HOLD_GET'],{},None,3*1024**2), saved)
        else:
            if handoff is not None:
                require(charge == LIMIT_TENTHS)
                reservation.update(generation=GENERATION, selection=handoff['selection'],
                                   started=datetime.now(timezone.utc).isoformat())
            encoded = json.dumps(reservation).encode()
            require(len(encoded) <= 65536)
            put('RESERVE_PUT', encoded)
            if handoff is not None:
                for i in range(len(batch)):
                    put(f'CLAIM{i}_PUT', fingerprint(reservation).encode())
                slot = reserve_month(handoff['month'], host, targets, reservation, put)
            plan = lookup_plan(batch, combined=combined)
            check_time()
            if handoff is not None:
                require(slot['month'] == datetime.now(timezone.utc).strftime('%Y%m'))
            print('X_REQUEST_START', flush=True)
            raw = exchange('GET', 'api.x.com', plan['path']+'?'+urlencode(plan['params']),
                           {'Authorization':'Bearer '+token}, None, 2*1024**2, 'application/json')
            acquired = datetime.now(timezone.utc).isoformat()
            if handoff is not None:
                # Persist even malformed JSON/partial data before any business validation.
                # Finish this write if the paid GET crossed the dispatch deadline.
                payload = held_body(raw, reservation, acquired)
                require(len(payload) <= 3*1024**2)
                print('HOLD_PUT', flush=True)
                exchange('PUT',host,targets['HOLD_PUT'],{'If-None-Match':'*'},payload,0)
                print('HOLD_PUT_CONFIRMED', flush=True)
        response = decode_lookup(raw, len(batch))
        grants = {}
        require('next_token' not in response.get('meta', {}))
        includes = response.get('includes', {})
        if combined:
            require(includes.keys() <= {'users','media'})
            print('USER_PROFILES', flush=True)
            verify_profiles(includes['users'], cohort)
            selected = users
            print('KNOWN_IDS', flush=True)
            for sid, row in batch.items():
                uid = users[row['account']]['id']
                checked(authors.setdefault(sid, uid) == uid, 'KNOWN_ID_MISMATCH')
        else:
            require('users' not in includes)
        print('POST_AUTHOR', flush=True)
        check_links(response['data'], authors, batch, includes.get('media', []))
        for post in response['data']:
            sid = post['id']
            keys = post.get('attachments', {}).get('media_keys', [])
            if photos:
                grants[sid] = dict(author_id=post['author_id'], media={
                    m['media_key']: dict(url=m.get('url')) for m in response.get('includes', {}).get('media', [])
                    if m['media_key'] in keys})
        evidence = {}
        def receive(photo, name):
            path = work/name
            if not path.exists():
                check_time()
                require(len(evidence) < 12)
                data = exchange('GET', 'pbs.twimg.com', '/media/'+name, {}, None, LIMIT, 'image/jpeg')
                path.write_bytes(data)
            digest = sha256(path.read_bytes()).hexdigest()
            key = photo['media_key']
            evidence[key] = dict(sha256=digest, url=photo['url'], bytes=path.stat().st_size)
            for grant in grants.values():
                if key in grant['media']:
                    grant['media'][key]['sha256'] = digest
            return path

        state = dict(images={}, cache={})
        print('RESOURCE_MATCH', flush=True)
        rows, files = normalize(batch, response, grants, work, state, ledger,
                                receive=receive, measurement=True, verified_users=selected.values())
        require(len(rows) == len(batch))
        if photos:
            require(all(len(r['photos']) == len(grants[r['id']]['media']) for r in rows))
        print('TEXT', flush=True)
        for row in rows:
            row['author_id'] = authors[row['id']]
            row['verified_user'] = selected[row['account']]
            row['text_fields'] = text_fields(next(p for p in response['data'] if p['id'] == row['id']))
        result = dict(reservation={k:v for k,v in reservation.items() if k!='selection'},
                      records=rows, evidence=evidence, layouts=state)
        if handoff is not None:
            result.update(acquired=acquired, response_sha256=sha256(raw).hexdigest())
        if combined:
            print('RESULT_SIZE', flush=True)
            payload = json.dumps(dict(run=ticket['run'], users=users, receipt=result),
                                 ensure_ascii=False).encode()
            require(len(payload) <= 65536)  # Must fit the existing cache reader.
            put('RESULT_PUT', payload)
            if handoff is not None and not replay:
                slot.update(verified=True, result=sha256(payload).hexdigest())
                put(f"DONE{slot['slot']}_PUT", json.dumps(slot).encode())
            print('LOCAL_COMMIT', flush=True)
            ledger.finish(True)
            return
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
    try:
        handoff = Path(os.environ['RUNNER_TEMP'])/'lookup-puts.json'
        try:
            puts = json.loads(handoff.read_text())
        finally:
            handoff.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            execute(None, dict(os.environ), Path(tmp), puts)
    except Exception as error:
        raise SystemExit(f'STOP {failure_code(error)}. Verify reservation and billing. Do not retry.') from None
    print('Private receipt stored. Reconcile billing. Do not retry.')


if __name__ == '__main__':
    main()
