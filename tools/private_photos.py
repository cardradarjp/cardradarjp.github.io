"""One private image batch from a committed receipt. No X credentials."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile
from zipfile import ZipFile

import lookup_once as lookup
from selected_lookup import Ledger, LIMIT, normalize, require, select, ROOT
from selected_preview import compile_files
from sign_lookup import GENERATION, PHOTO_MODES, approved_mode, photo_scope

CDN = 'pbs.twimg.com'


def validate(reservation, result, pending):
    receipt = result['receipt']
    require(result['run'] == reservation['generation'] == GENERATION)
    require(receipt['reservation'] == {k:v for k,v in reservation.items() if k != 'selection'})
    raw, acquired = lookup.recover(pending, reservation)
    require(acquired == receipt['acquired'] and sha256(raw).hexdigest() == receipt['response_sha256'])
    response = lookup.decode_lookup(raw, 3)
    selected = reservation['selection']
    registered = json.loads((ROOT/'manual_posts.json').read_text())
    targets = selected['registrations']
    if registered[-3:] and len(registered)>=3 and all(
            all(a[k] == b[k] for k in a) for a,b in zip(targets, registered[-3:])):
        before = registered[:-3]
    else:
        before = registered
    batch = select(targets, before=before)
    cohort = {'kuro_tcg':'kuro', 'cardshop_gotcha':'gotcha', 'amtaf_shop':'amtaf'}
    proof = dict(selection=selected, generation=GENERATION, photos=False, shops=cohort,
                 cost=81, registered_snapshot=lookup.fingerprint(registered))
    require(lookup.fingerprint(proof) == reservation['ticket'])
    require(list(batch) == reservation['ids'] and len(batch) == len(receipt['records']) == 3)
    require({r['account'] for r in batch.values()} == cohort.keys() == result['users'].keys())
    includes = response['includes']
    require(includes.keys() <= {'users','media'} and 'next_token' not in response.get('meta', {}))
    users = {u['id']:u for u in includes['users']}
    require(len(users) == len(includes['users']) == 3)
    records = {r['id']:r for r in receipt['records']}
    authors = {}
    for sid, row in batch.items():
        h = row['account']
        u = result['users'][h]
        lookup.validate_user(h, cohort[h], u)
        require(u['checked_at'] == acquired and row['slug'] == cohort[h])
        require(datetime.fromisoformat(acquired).timestamp()+u['ttl_seconds'] > datetime.now(timezone.utc).timestamp())
        source = users[u['id']]
        require('withheld' not in source and source['protected'] is False)
        require(all(source[k] == u[k] for k in ('id','username','name','profile_image_url')))
        record = records[sid]
        require(all(record[k] == row[k] for k in row) and record['verified_user'] == u)
        require(record['author_id'] == selected['authors'].get(sid,u['id']) == u['id'])
        authors[sid] = u['id']
    media = includes['media']
    lookup.check_links(response['data'], authors, batch, media)
    require(1 <= len(media) <= 12)
    table = {}
    for item in media:
        key = item['media_key']
        require(item['type']=='photo' and re.fullmatch('3_[0-9]+', key))
        require(re.fullmatch(r'https://pbs\.twimg\.com/media/[A-Za-z0-9_-]+\.jpg', item['url']))
        w,h = item['width'],item['height']
        require(type(w) is int and type(h) is int and min(w,h)>=128 and w*h<=16_000_000)
        table[key] = {'url':item['url']}
    grants = {}
    for post in response['data']:
        record = records[post['id']]
        require(record['text_fields'] == lookup.text_fields(post) and record['created'] == datetime.fromisoformat(post['created_at']).isoformat())
        keys = post.get('attachments',{}).get('media_keys',[])
        grants[post['id']] = dict(author_id=post['author_id'], media={k:table[k] for k in keys})
    return batch, response, grants, table


def package(work, validated, receipt_hash, check):
    batch, response, grants, table = validated
    total = 0
    def receive(photo, name):
        nonlocal total
        require(photo['url'] == 'https://'+CDN+'/media/'+name)
        path = work/name
        if not path.exists():
            check()
            raw = lookup.exchange('GET',CDN,'/media/'+name,{},None,LIMIT,'image/jpeg')
            total += len(raw)
            require(0 < len(raw) <= LIMIT and total <= 12*LIMIT)
            path.write_bytes(raw)
        table[photo['media_key']]['sha256'] = sha256(path.read_bytes()).hexdigest()
        return path

    ledger = Ledger(work)
    ledger.reserve(batch, True)
    state = dict(images={}, cache={})
    rows, files = normalize(batch,response,grants,work,state,ledger,receive=receive,
                           measurement=True, verified_users=response['includes']['users'])
    require(len(rows)==3 and all(len(r['photos'])==len(grants[r['id']]['media']) for r in rows))
    for row in rows:
        post = next(p for p in response['data'] if p['id']==row['id'])
        if post.get('note_tweet'):
            row['text'] = post['note_tweet']['text']
    compile_files(rows,state,files)
    manifest = dict(generation=GENERATION, receipt=receipt_hash, bytes=total,
                    files={p:sha256(v).hexdigest() for p,v in files.items()})
    buf = BytesIO()
    with ZipFile(buf,'w') as archive:
        archive.writestr('manifest.json',json.dumps(manifest))
        for path, raw in files.items():
            archive.writestr('overlay/'+path,raw)
    require(buf.tell() <= 110*1024**2)
    return buf.getvalue()


def main():
    try:
        env = os.environ
        require(not any(k in env for k in ('CARDRADAR_X_BEARER_TOKEN','SELECTION',
                                            'R2_SECRET_ACCESS_KEY','R2_ACCESS_KEY_ID')))
        require(env['MODE'] in PHOTO_MODES)
        approved_mode(env)
        path = Path(env['RUNNER_TEMP'])/'lookup-puts.json'
        try:
            hand = json.loads(path.read_text())
        finally:
            path.unlink(missing_ok=True)
        end = datetime.fromisoformat(hand['expires'])
        def check():
            approved_mode(env)
            require(0 < (end-datetime.now(timezone.utc)).total_seconds() <= 600)
        check()
        host = hand['host']
        require(hand['sha']==env['GITHUB_SHA'] and hand['targets'].keys()==photo_scope().keys())
        paths = {k:lookup.signed(hand['targets'][k],v,end.timestamp(),host,hand['bucket'],
                                 k.endswith('_GET')) for k,v in photo_scope().items()}
        def get(k, limit=65536):
            check()
            return lookup.exchange('GET',host,paths[k],{},None,limit)
        def put(k, data):
            check()
            lookup.exchange('PUT',host,paths[k],{'If-None-Match':'*'},data,0)
        print('VERIFY_PRIVATE_RECEIPT',flush=True)
        receipt = get('RESULT_GET')
        validated = validate(json.loads(get('RESERVE_GET')), json.loads(receipt),
                             get('HOLD_GET',3*1024**2))
        digest = sha256(receipt).hexdigest()
        put('PHOTO_LOCK_PUT',digest.encode())
        print('PRIVATE_IMAGES',flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            payload = package(Path(tmp), validated, digest, check)
        put('PACKAGE_PUT',payload)
        print('PRIVATE_OVERLAY_CONFIRMED')
    except Exception as error:
        raise SystemExit('STOP PHOTOS '+lookup.failure_code(error)+'. Do not retry.') from None
