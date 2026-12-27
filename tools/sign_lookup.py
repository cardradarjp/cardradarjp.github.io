"""Step 1 only. Standard library and the reviewed R2 signer, no X token."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r2_probe import require, REPO, signature
from datetime import datetime, timezone
import re
from urllib.parse import quote, urlencode, urlsplit

ENABLED = True
SCOPE = ('combined','84d554fdb56c47868154850e7a8f6925',None)  # reviewed (stage, run, source)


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
    get = key == 'CACHE_GET'
    headers = 'host:'+urlsplit(endpoint).netloc+'\n'+('' if get else 'if-none-match:*\n')
    names = 'host' if get else 'host;if-none-match'
    params = {'X-Amz-Algorithm':'AWS4-HMAC-SHA256',
              'X-Amz-Credential':access+'/'+stamp[:8]+'/auto/s3/aws4_request',
              'X-Amz-Date':stamp, 'X-Amz-Expires':'900', 'X-Amz-SignedHeaders':names}
    query = urlencode(sorted(params.items()), quote_via=quote)
    canonical = '\n'.join(('GET' if get else 'PUT', path, query, headers, names, 'UNSIGNED-PAYLOAD'))
    return endpoint+path+'?'+query+'&X-Amz-Signature='+signature(secret, stamp, 'auto', canonical)


def main():
    if not ENABLED:
        raise SystemExit('LOCKED')
    try:
        env = os.environ
        require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_REF'] == 'refs/heads/main'
                and env['GITHUB_ACTOR'] == env['GITHUB_TRIGGERING_ACTOR'] == REPO.split('/')[0]
                and env['GITHUB_EVENT_NAME'] == 'workflow_dispatch' and env['GITHUB_RUN_ATTEMPT'] == '1'
                and env['GITHUB_SHA'] == env['APPROVED_SHA'] and env.get('RUNNER_DEBUG') != '1'
                and env['MEASURE'] == 'approve-one-lookup' and 'CARDRADAR_X_BEARER_TOKEN' not in env)
        require(env['STAGE'] == SCOPE[0])
        puts = {k: presign(env,k,v) for k,v in paths(*SCOPE).items()}
        path = Path(env['RUNNER_TEMP'])/'lookup-puts.json'
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), 'w') as out:
            json.dump(puts, out)
    except Exception:
        raise SystemExit('STOP signer. Do not retry.') from None


if __name__ == '__main__':
    main()
