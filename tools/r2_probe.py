"""R2-only preflight. No X client or third-party runtime dependencies."""
from datetime import datetime, timezone
from hashlib import sha256
import hmac
from http.client import HTTPSConnection
import json
import os
import re
import secrets
import sys
import socket
import ssl
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlencode, urlsplit

ENABLED = True
REPO = 'cardradarjp/cardradarjp.github.io'
PAYLOAD = b'CardRadar conditional write probe\n'


def require(ok):
    if not ok:
        raise ValueError('blocked')


def signature(secret, stamp, region, canonical):
    day = stamp[:8]
    scope = day+'/'+region+'/s3/aws4_request'
    key = ('AWS4'+secret).encode()
    for part in scope.split('/'):
        key = hmac.digest(key, part.encode(), 'sha256')
    message = '\n'.join(('AWS4-HMAC-SHA256', stamp, scope, sha256(canonical.encode()).hexdigest()))
    return hmac.new(key, message.encode(), sha256).hexdigest()


def presign(env, method, key, ttl=300):
    endpoint = env['R2_ENDPOINT'].removesuffix('/')
    require(re.fullmatch(r'https://[a-f0-9]{32}\.r2\.cloudflarestorage\.com', endpoint))
    bucket = env['R2_BUCKET']
    require(re.fullmatch('[a-z0-9][a-z0-9-]{1,61}[a-z0-9]', bucket))
    access = env['R2_ACCESS_KEY_ID']
    secret = env['R2_SECRET_ACCESS_KEY']
    require(re.fullmatch('[a-zA-Z0-9]{16,128}', access) and re.fullmatch('[!-~]{32,128}', secret))
    require(1 <= ttl <= 3600)
    require((method in ('PUT','GET','DELETE') and re.fullmatch('cardradar/probe/[a-f0-9]{32}', key))
            or (method == 'PUT' and key in ('cardradar/first-lookup/reservation.json',
                                            'cardradar/first-lookup/result.zip')))
    path = '/'+bucket+'/'+key
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    headers = 'host:'+urlsplit(endpoint).netloc+'\n'
    names = 'host'
    if method == 'PUT':
        headers += 'if-none-match:*\n'
        names += ';if-none-match'
    params = {'X-Amz-Algorithm':'AWS4-HMAC-SHA256',
              'X-Amz-Credential':access+'/'+stamp[:8]+'/auto/s3/aws4_request',
              'X-Amz-Date':stamp, 'X-Amz-Expires':str(ttl), 'X-Amz-SignedHeaders':names}
    query = urlencode(sorted(params.items()), quote_via=quote)
    canonical = '\n'.join((method, path, query, headers, names, 'UNSIGNED-PAYLOAD'))
    return endpoint+path+'?'+query+'&X-Amz-Signature='+signature(secret, stamp, 'auto', canonical)


def lookup_puts(env, ttl):
    """For a separately reviewed launcher only. No credentials forwarded."""
    return {k: presign(env, 'PUT', 'cardradar/first-lookup/'+name, ttl)
            for k, name in [('RESERVE_PUT','reservation.json'), ('RESULT_PUT','result.zip')]}


def authorize(env):
    require(ENABLED and env['GITHUB_REPOSITORY'] == REPO and
            env['GITHUB_REF'] == 'refs/heads/main' and env['GITHUB_EVENT_NAME'] == 'workflow_dispatch'
            and env['GITHUB_ACTOR'] == env['GITHUB_TRIGGERING_ACTOR'] == REPO.split('/')[0]
            and env['GITHUB_RUN_ATTEMPT'] == '1' and env['R2_CONFIRM'] == 'approve-r2-only'
            and env['GITHUB_SHA'] == env['R2_APPROVED_SHA'] and re.fullmatch('[0-9a-f]{40}', env['GITHUB_SHA'])
            and env.get('RUNNER_DEBUG') != '1')


def probe(urls):
    require(ENABLED and 0 < len(PAYLOAD) <= 1024)
    target = urlsplit(urls['PUT'])
    require(re.fullmatch(r'[0-9a-f]{32}\.r2\.cloudflarestorage\.com', target.netloc)
            and re.fullmatch('/[a-z0-9-]{3,63}/cardradar/probe/[0-9a-f]{32}', target.path))
    for method in ('PUT','GET','DELETE'):
        u = urlsplit(urls[method])
        require(u.scheme == 'https' and u.netloc == target.netloc and u.path == target.path and u.query)
    # The duplicate and missing-header writes are intentional negative controls.
    for stage, (method, expected, conditional, tamper_expiry) in enumerate((
            ('PUT',200,True,False), ('PUT',412,True,False), ('PUT',403,False,False),
            ('GET',200,False,False), ('GET',403,False,True), ('DELETE',204,False,False),
            ('GET',404,False,False)), 1):
        # R2 limits same-key writes to one per second. Never retry a failure.
        if stage in (2, 3, 6):
            time.sleep(1.25)
        status = 0
        reason = 'TRANSPORT'
        path = target.path+'?'+urlsplit(urls[method]).query
        if tamper_expiry:
            # Same signed GET as stage 4, with only its signed TTL changed.
            require(path.count('&X-Amz-Expires=300&') == 1)
            path = path.replace('&X-Amz-Expires=300&', '&X-Amz-Expires=301&')
        conn = HTTPSConnection(target.netloc, timeout=10)
        try:
            conn.request(method, path, body=PAYLOAD if method == 'PUT' else None,
                         headers={'If-None-Match':'*'} if conditional else {})
            with conn.getresponse() as response:
                status = response.status if type(response.status) is int and 100 <= response.status <= 599 else 0
                reason = {429:'RATE', 412:'PRECONDITION', 401:'AUTH', 403:'FORBIDDEN',
                          404:'NOT_FOUND'}.get(status, 'UNEXPECTED_HTTP')
                require(status == expected)
                reason = 'READ'
                if tamper_expiry:
                    reason = 'SIGNATURE_CONTROL'
                    raw = response.read(8193)
                    require(len(raw) <= 8192 and b'<!' not in raw and b'\x00' not in raw)
                    root = ET.fromstring(raw.decode('utf-8'))
                    require(root.tag in ('Error', '{http://s3.amazonaws.com/doc/2006-03-01/}Error'))
                    codes = root.findall('{*}Code')
                    require(len(codes) == 1 and not len(codes[0]) and codes[0].text == 'SignatureDoesNotMatch')
                if method == 'GET' and expected == 200:
                    body = response.read(1025)
                    reason = 'CONTENT'
                    require(body == PAYLOAD)
        except Exception as exc:
            if isinstance(exc, TimeoutError):
                reason = 'TIMEOUT'
            elif isinstance(exc, socket.gaierror):
                reason = 'DNS'
            elif isinstance(exc, ssl.SSLError):
                reason = 'TLS'
            elif isinstance(exc, ConnectionError):
                reason = 'CONNECTION'
            print(f'R2 stage={stage} http={status:03d} reason={reason}', flush=True)
            raise
        finally:
            conn.close()


def main():
    if not ENABLED:
        raise SystemExit('LOCKED. No requests.')
    try:
        authorize(os.environ)
        if sys.argv[1:] == ['--probe-child']:
            probe(json.loads(os.environ['PRIVATE_PROBE']))
            print('PASS R2 only. 7 requests.')
            return
        require(len(sys.argv) == 1)
        key = 'cardradar/probe/'+secrets.token_hex(16)
        urls = {m: presign(os.environ, m, key) for m in ('PUT','GET','DELETE')}
        # Replace the signer. Explicitly allow only nonsecret gate values.
        child = {k: os.environ[k] for k in (
            'GITHUB_REPOSITORY','GITHUB_REF','GITHUB_EVENT_NAME','GITHUB_ACTOR',
            'GITHUB_TRIGGERING_ACTOR','GITHUB_RUN_ATTEMPT','GITHUB_SHA','R2_CONFIRM','R2_APPROVED_SHA')}
        os.execve(sys.executable, [sys.executable,'-I','-S','-B',os.path.abspath(__file__),'--probe-child'],
                  dict(child, PRIVATE_PROBE=json.dumps(urls)))
    except BaseException:
        raise SystemExit('STOP R2. No retry. Check for residual test object.') from None


if __name__ == '__main__':
    main()
