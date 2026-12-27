"""No real credentials, sockets or photos."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import lookup_once as once
import sign_lookup as signer

SID = '2135000000000000000'


class PrivateLookup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.env = dict(RUNNER_TEMP=temp.name, GITHUB_REPOSITORY=signer.REPO,
                        GITHUB_ACTOR=once.OWNER, GITHUB_TRIGGERING_ACTOR=once.OWNER,
                        GITHUB_REF='refs/heads/main', GITHUB_RUN_ATTEMPT='1', GITHUB_RUN_ID='1',
                        GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_SHA='a'*40,
                        APPROVED_SHA='a'*40, MEASURE='approve-one-lookup')
        self.host = '0'*32+'.r2.cloudflarestorage.com'
        row = dict(statusId=SID, account='Obachan_kaitori', store='その他',
                   category='未分類', url='https://x.com/Obachan_kaitori/status/'+SID)
        self.ticket = dict(authors={SID:'1'}, registrations=[row], appended=0,
            registered_snapshot=once.fingerprint(json.loads((once.ROOT/'manual_posts.json').read_text())),
            r2_host=self.host, r2_bucket='offline-only', terms=True, cost_known=True,
            balance_checked=True, no_auto_charge=True, exclusive=True, retention_checked=True,
            photos=False, photo_rights=False, posts_remaining_tenths_yen=9, users_remaining_tenths_yen=54,
            shops={h:once.directory()[h][0] for h in ['obachan_kaitori','pokekax','lhub_osaka']},
            stage='users', run='a'*32, source=None, ttl_seconds=3600,
            expires=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat())
        self.calls, self.objects = [], {}
        self.token = 'offline-only-'*2
        self.fail = False
        self.author = '1'
        self.ticket['refresh'] = list(self.ticket['shops'])
        self.profiles = [dict(id=str(i),username=h,name='offline',
            profile_image_url='https://pbs.twimg.com/mock', protected=False)
            for i,h in enumerate(self.ticket['refresh'],1)]

    def bootstrap(self):
        self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com',self.host])
        self.calls.clear()
        self.key = next(k for k in self.objects if k.endswith('/users.json'))
        self.ticket.update(stage='posts', run='b'*32, source='a'*32,
            cache_hash=once.fingerprint(json.loads(self.objects[self.key])))

    def exchange(self, method, host, path, headers, body, limit, mime=None):
        self.calls.append(host)
        if host == self.host:
            key = path.split('?')[0]
            if method == 'GET':
                self.assertEqual(headers,{})
                return self.objects[key]
            self.assertEqual((method, headers), ('PUT', {'If-None-Match':'*'}))
            if key.endswith('/users.json') and self.fail == 'store':
                raise TimeoutError()
            if key in self.objects:
                raise ValueError('412')
            self.objects[key] = body
            return b''
        self.assertEqual(host, 'api.x.com')
        from urllib.parse import parse_qs
        params = parse_qs(path.split('?')[1])
        if path.startswith('/2/users/by?'):
            self.assertEqual(params['usernames'],[','.join(self.ticket['refresh'])])
            return json.dumps(dict(data=self.profiles)).encode()
        self.assertTrue(path.startswith('/2/tweets?'))
        if self.ticket['stage'] == 'combined':
            self.assertIn('protected', params['user.fields'][0])
            self.assertEqual(params['expansions'], ['attachments.media_keys,author_id'])
            self.assertEqual(set(params['ids'][0].split(',')), {r['statusId'] for r in self.ticket['registrations']})
            return json.dumps(dict(data=self.posts, includes=dict(users=self.profiles))).encode()
        self.assertNotIn('user.fields',params)
        self.assertEqual(params['expansions'],['attachments.media_keys'])
        self.assertIn('author_id',params['tweet.fields'][0])
        self.assertIn('entities', path)
        self.assertIn('note_tweet', path)
        if self.fail:
            raise TimeoutError()
        def part(i):
            url = 'https://t.co/'+i
            return dict(text=url, entities=dict(urls=[dict(start=0, end=len(url), url=url,
                                                           display_url=i+'.invalid')]))
        post = dict(id=SID, author_id=self.author, edit_history_tweet_ids=[SID],
                    created_at='2020-01-01T00:00:00Z', note_tweet=part('long'), **part('short'))
        return json.dumps(dict(data=[post])).encode()

    def invoke(self):
        keys = dict(R2_ENDPOINT='https://'+self.host, R2_BUCKET='offline-only',
                    R2_ACCESS_KEY_ID='A'*32, R2_SECRET_ACCESS_KEY='B'*48)
        self.env['STAGE'] = self.ticket['stage']
        scope = tuple(self.ticket[k] for k in ('stage','run','source'))
        with patch.dict(os.environ,dict(self.env, **keys),clear=True), patch.object(signer,'ENABLED',True), patch.object(signer,'SCOPE',scope):
            signer.main()
        path = Path(self.env['RUNNER_TEMP'])/'lookup-puts.json'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        env = dict(self.env, CARDRADAR_X_BEARER_TOKEN=self.token, MEASUREMENT_TICKET=json.dumps(self.ticket))
        with patch.dict(os.environ,env,clear=True), patch.object(once,'exchange',self.exchange), \
             patch.object(once,'APPROVED',once.fingerprint(self.ticket)):
            once.main()
        self.assertFalse(path.exists())

    def combined(self):
        shops = {h:once.directory()[h][0] for h in ('kuro_tcg','cardshop_gotcha','amtaf_shop')}
        self.ticket.update(stage='combined', authors={}, shops=shops, registrations=[],
                           posts_remaining_tenths_yen=27)
        self.posts = []
        self.profiles = [dict(id=str(i),username=h,name='offline',
            profile_image_url='https://pbs.twimg.com/mock', protected=False)
            for i,h in enumerate(shops,1)]
        for i, handle in enumerate(shops):
            sid = str(int(SID)+i)
            self.ticket['registrations'].append(dict(statusId=sid, account=handle, store='その他',
                category='未分類', url=f'https://x.com/{handle}/status/{sid}'))
            self.posts.append(dict(id=sid, author_id=str(i+1), text='offline',
                edit_history_tweet_ids=[sid], created_at='2020-01-01T00:00:00Z'))

    def test_combined_then_post(self):
        self.combined()
        self.profiles.reverse()
        self.bootstrap()
        cache = json.loads(self.objects[self.key])
        self.assertEqual(len(self.objects), 2)
        self.assertEqual(cache['receipt']['reservation']['tenths_yen'], 81)
        self.assertEqual(len(cache['receipt']['records']), 3)
        for row in cache['receipt']['records']:
            self.assertEqual(row['verified_user'], cache['users'][row['account']])
        self.ticket.update(authors={SID:'1'}, registrations=self.ticket['registrations'][:1])
        self.invoke()
        self.assertEqual(self.calls, [self.host,self.host,'api.x.com',self.host])

    def test_combined_stop(self):
        self.combined()
        for change in [dict(posts_remaining_tenths_yen=26),dict(users_remaining_tenths_yen=53),
                       dict(expires='2020-01-01T00:00:00Z'), dict(photos=True)]:
            with patch.dict(self.ticket, change), self.assertRaises(SystemExit):
                self.invoke()
        self.assertFalse(self.calls)
        for fault in ('author','missing','duplicate','extra','protected','edit','known','store'):
            self.calls.clear()
            self.objects.clear()
            self.combined()
            self.fail = fault
            if fault == 'author':
                self.posts[0]['author_id'] = '2'
            elif fault == 'missing':
                self.profiles.pop()
            elif fault == 'duplicate':
                self.profiles[1]['id'] = '1'
            elif fault == 'extra':
                self.profiles.append(self.profiles[0])
            elif fault == 'protected':
                self.profiles[0]['protected'] = True
            elif fault == 'edit':
                self.posts[0]['edit_history_tweet_ids'].append('2')
            elif fault == 'known':
                self.ticket['authors'] = {SID:'9'}
            with self.assertRaises(SystemExit):
                self.invoke()
            self.assertEqual(len(self.objects), 1)
            self.assertTrue(next(iter(self.objects)).endswith('/reservation.json'))
            with self.assertRaises(SystemExit):
                self.invoke()
            self.assertEqual(self.calls.count('api.x.com'), 1)

    def test_receipt_and_duplicate(self):
        self.bootstrap()
        self.invoke()
        with ZipFile(BytesIO(next(v for k,v in self.objects.items() if k.endswith('/result.zip')))) as z:
            self.assertEqual(json.loads(z.read('receipt.json'))['records'][0]['verified_user']['id'],'1')
            fields = json.loads(z.read('receipt.json'))['records'][0]['text_fields']
            for key, i in [('regular','short'),('note_tweet','long')]:
                entity = fields[key]['urls'][0]
                self.assertEqual(entity['display_url'], i+'.invalid')
                self.assertEqual(entity['url'], 'https://t.co/'+i)
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,self.host,'api.x.com',self.host,self.host,self.host])

    def test_metadata_only(self):
        import sys
        self.assertNotIn('PIL', sys.modules)
        self.ticket['shops'] = dict(kuro_tcg='kuro', cardshop_gotcha='gotcha', amtaf_shop='amtaf')
        self.ticket['refresh'] = list(self.ticket['shops'])
        for user, handle in zip(self.profiles, self.ticket['refresh'], strict=True):
            user['username'] = handle.upper()
        self.bootstrap()
        self.ticket['registrations'][0].update(account='kuro_tcg',store='KURO',
                                               url='https://x.com/kuro_tcg/status/'+SID)
        with patch.dict(self.ticket, photos=True, photo_rights=True), \
             patch.dict(self.env, PHOTOS='approve-12-96MiB'), self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertFalse(self.calls)
        self.invoke()
        self.assertEqual(self.calls,[self.host,self.host,'api.x.com',self.host])
        self.assertNotIn('PIL',sys.modules)

    def test_stop(self):
        self.bootstrap()
        self.fail = True
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,self.host,'api.x.com'])

    def test_gates(self):
        self.bootstrap()
        for change in [dict(posts_remaining_tenths_yen=8),dict(photos=True, photo_rights=True),
                       dict(registered_snapshot='bad'),dict(expires='2001-01-01T00:00:00Z')]:
            with patch.dict(self.ticket, change), self.assertRaisesRegex(SystemExit,'STOP'):
                self.invoke()
        self.token = ''
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertNotIn('api.x.com',self.calls)

    def test_identity(self):
        self.bootstrap()
        self.author = '2'
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,self.host,'api.x.com'])

    def test_bad_cache(self):
        self.bootstrap()
        original = self.objects[self.key]
        for change in [dict(id='8'),dict(protected=True),dict(withheld={}),dict(protected=None),
                       dict(username='different'),dict(checked_at='2020-01-01T00:00:00Z')]:
            cache = json.loads(original)
            cache['users']['obachan_kaitori'].update(change)
            self.objects[self.key] = json.dumps(cache).encode()
            self.ticket['cache_hash'] = once.fingerprint(cache)
            with self.assertRaisesRegex(SystemExit,'STOP'):
                self.invoke()
        self.objects[self.key] = original
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertNotIn('api.x.com',self.calls)

    def test_refresh(self):
        self.bootstrap()
        self.ticket.update(stage='users', refresh=['pokekax'])
        self.profiles = self.profiles[1:2]
        self.invoke()
        updated = json.loads(self.objects[self.key.replace('a'*32,'b'*32)])
        self.assertEqual(updated['users']['lhub_osaka'],json.loads(self.objects[self.key])['users']['lhub_osaka'])

    def test_user_gates(self):
        for change in [dict(users_remaining_tenths_yen=53),dict(refresh=['pokekax']),
                       dict(shops=dict(ds_nipponbashi='dragonstar-nihonbashi-honten',
                                       pokekax='cardex', lhub_osaka='lhub-osaka'))]:
            with patch.dict(self.ticket,change), self.assertRaisesRegex(SystemExit,'STOP'):
                self.invoke()
        self.assertFalse(self.calls)
        self.profiles[0].pop('protected')
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com'])


if __name__ == '__main__':
    with patch.object(socket,'socket',side_effect=AssertionError):
        unittest.main()
