"""Step 1 only. Standard library and the reviewed R2 signer, no X token."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r2_probe import require, REPO, signature
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import re
from urllib.parse import quote, urlencode, urlsplit

# One explicitly reviewed allowance, not a recurring or per-dispatch budget.
# Set the UTC cutoff only with registration approval. Never rotate on failure.
LIVE_UNTIL = '2026-12-29T03:00:00+00:00'
GRANT = 'combined-hold-v1'
GENERATION = sha256(GRANT.encode()).hexdigest()[:32]
LIMIT_TENTHS = 81


PREFIX = '/cardradar/verified-lookup/'


def paths(stage, run, source):
    if stage == 'combined':
        require(source is None)
        stage = 'users'  # One reservation and one cache-compatible result.
    require(stage in ('users','posts') and re.fullmatch('[a-f0-9]{32}', run))
    out = {'RESERVE_PUT': stage+'/'+run+'/reservation.json',
           'RESULT_PUT': stage+'/'+run+('/users.json' if stage == 'users' else '/result.zip')}
    if source is not None:
        require(re.fullmatch('[a-f0-9]{32}', source) and source != run)
        out['CACHE_GET'] = 'users/'+source+'/users.json'
    else:
        require(stage == 'users')
    return out


def presign(env, key, name):
    endpoint = env['R2_ENDPOINT'].removesuffix('/')
    bucket, access, secret = (env[k] for k in ('R2_BUCKET','R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY'))
    require(re.fullmatch(r'https://[a-f0-9]{32}\.r2\.cloudflarestorage\.com', endpoint))
    require(re.fullmatch('[a-z0-9][a-z0-9-]{1,61}[a-z0-9]', bucket))
    require(re.fullmatch('[a-zA-Z0-9]{16,128}', access) and re.fullmatch('[!-~]{32,128}', secret))
    path = '/'+bucket+PREFIX+name
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    get = key.endswith('_GET')
    headers = 'host:'+urlsplit(endpoint).netloc+'\n'+('' if get else 'if-none-match:*\n')
    names = 'host' if get else 'host;if-none-match'
    params = {'X-Amz-Algorithm':'AWS4-HMAC-SHA256',
              'X-Amz-Credential':access+'/'+stamp[:8]+'/auto/s3/aws4_request',
              'X-Amz-Date':stamp, 'X-Amz-Expires':'900', 'X-Amz-SignedHeaders':names}
    query = urlencode(sorted(params.items()), quote_via=quote)
    canonical = '\n'.join(('GET' if get else 'PUT', path, query, headers, names, 'UNSIGNED-PAYLOAD'))
    return endpoint+path+'?'+query+'&X-Amz-Signature='+signature(secret, stamp, 'auto', canonical)


# Immutable UTC month slots. Only the first batch may be authorized here.
# Each slot covers exactly three Posts and three expanded Users.
MONTH_TENTHS, MONTH_POSTS, MONTH_USERS = 81, 3, 3
RESUME = 'resume-photos-once-no-x'
PHOTO_MODES = (RESUME, 'approve-3-and-private-photos', 'approve-photos-no-x')


def allowances():
    return min(MONTH_TENTHS // LIMIT_TENTHS, MONTH_POSTS // 3, MONTH_USERS // 3)


def photo_scope(resume=False):
    base = 'users/'+GENERATION+'/'
    dest = 'private-preview/'+GENERATION+'/'
    names = dict(RESERVE_GET=base+'reservation.json', RESULT_GET=base+'users.json',
                HOLD_GET='pending/'+GENERATION+'/response.json',
                PHOTO_LOCK_PUT=dest+'reservation.json', PACKAGE_PUT=dest+'overlay.zip')

    if resume:
        names['OLD_LOCK_GET'] = names.pop('PHOTO_LOCK_PUT')
        names['PACKAGE_GET'] = names['PACKAGE_PUT']
        names['RESUME_PUT'] = dest+'resume-1.json'
        names.update({f'IMAGE{i}_PUT': 'pending/'+GENERATION+f'/resume-1/{i}.bin'
                      for i in range(12)})
    return names


def scope(replay, ids, month):
    root = 'users/'+GENERATION+'/'
    hold = 'pending/'+GENERATION+'/response.json'
    names = {'RESULT_PUT':root+'users.json'}
    if replay:
        names.update(RESERVE_GET=root+'reservation.json', HOLD_GET=hold)
    else:
        require(allowances() > 0 and re.fullmatch('[0-9]{6}', month))
        for i in range(allowances()):
            prefix = 'budget/'+month+'/'+str(i)
            names[f'SLOT{i}_PUT'] = prefix+'.json'
            names[f'DONE{i}_PUT'] = prefix+'.done'
            if i+1 < allowances():
                names[f'DONE{i}_GET'] = prefix+'.done'
        names.update(RESERVE_PUT=root+'reservation.json', HOLD_PUT=hold)
        require(len(ids) == len(set(ids)) == 3)
        for i, sid in enumerate(sorted(ids)):
            require(re.fullmatch('[1-9][0-9]{17,18}', sid))
            names['CLAIM%d_PUT'%i] = 'claims/'+sha256(sid.encode()).hexdigest()+'.json'
    return names


def approved_mode(env):
    require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_REF'] == 'refs/heads/main'
            and env['GITHUB_ACTOR'] == env['GITHUB_TRIGGERING_ACTOR'] == REPO.split('/')[0]
            and env['GITHUB_EVENT_NAME'] == 'workflow_dispatch' and env['GITHUB_RUN_ATTEMPT'] == '1'
            and env['GITHUB_SHA'] == env['APPROVED_SHA'] and env.get('RUNNER_DEBUG') != '1')
    require(env['MODE'] in ('approve-selected-3-once', 'reprocess-no-x', *PHOTO_MODES))
    replay = env['MODE'] == 'reprocess-no-x'
    if not replay:
        require(LIVE_UNTIL and datetime.now(timezone.utc) < datetime.fromisoformat(LIVE_UNTIL))
    return replay


def selection(value):
    # Only targets are reused. Old credentials, deadlines and approvals are ignored.
    if value.strip().startswith('{'):
        old = json.loads(value)
        rows, known = old['registrations'], old['authors']
    else:
        rows, known = [], {}
        for url in value.split():
            m = re.fullmatch(r'https://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]+)/status/([0-9]+)/?(?:\?[^#]*)?', url)
            require(m)
            rows.append(dict(url=url, account=m[1], statusId=m[2], store='その他', category='未分類'))
    require(len(rows) == 3 and isinstance(known, dict))
    return dict(registrations=[{k:r[k] for k in ('account','statusId','store','category','url')}
                               for r in rows], authors=known)


def main():
    try:
        env = os.environ
        replay = approved_mode(env)
        require('CARDRADAR_X_BEARER_TOKEN' not in env)
        photo = env.get('PHOTO_STEP') == 'yes'
        require(not photo or env['MODE'] in PHOTO_MODES)
        require(photo or env['MODE'] not in ('approve-photos-no-x', RESUME))
        selected = None if replay or photo else selection(env['SELECTION'])
        ids = [] if replay or photo else [r['statusId'] for r in selected['registrations']]
        month = datetime.now(timezone.utc).strftime('%Y%m')
        names = photo_scope(env['MODE'] == RESUME) if photo else scope(replay, ids, month)
        end = datetime.now(timezone.utc)+timedelta(minutes=10)
        if not replay:
            end = min(end, datetime.fromisoformat(LIVE_UNTIL))
        puts = dict(targets={k:presign(env,k,v) for k,v in names.items()},
                    month=month, selection=selected, expires=end.isoformat(), sha=env['GITHUB_SHA'],
                    host=urlsplit(env['R2_ENDPOINT']).netloc, bucket=env['R2_BUCKET'])
        path = Path(env['RUNNER_TEMP'])/'lookup-puts.json'
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), 'w') as out:
            json.dump(puts, out)
    except Exception:
        raise SystemExit('STOP signer. Do not retry.') from None


if __name__ == '__main__':
    main()
