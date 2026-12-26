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
            photos=False, photo_rights=False, remaining_tenths_yen=27,
            expires=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat())
        self.calls, self.objects = [], {}
        self.token = 'offline-only-'*2
        self.fail = False

    def exchange(self, method, host, path, headers, body, limit, mime=None):
        self.calls.append(host)
        if host == self.host:
            self.assertEqual((method, headers), ('PUT', {'If-None-Match':'*'}))
            key = path.split('?')[0].split('/')[-1]
            if key in self.objects:
                raise ValueError('412')
            self.objects[key] = body
            return b''
        self.assertEqual(host, 'api.x.com')
        self.assertIn('entities', path)
        self.assertIn('note_tweet', path)
        if self.fail:
            raise TimeoutError()
        def part(i):
            url = 'https://t.co/'+i
            return dict(text=url, entities=dict(urls=[dict(start=0, end=len(url), url=url,
                                                           display_url=i+'.invalid')]))
        post = dict(id=SID, author_id='1', edit_history_tweet_ids=[SID],
                    created_at='2020-01-01T00:00:00Z', note_tweet=part('long'), **part('short'))
        user = dict(id='1', protected=False, username='Obachan_kaitori')
        return json.dumps(dict(data=[post], includes=dict(users=[user]))).encode()

    def invoke(self):
        keys = dict(R2_ENDPOINT='https://'+self.host, R2_BUCKET='offline-only',
                    R2_ACCESS_KEY_ID='A'*32, R2_SECRET_ACCESS_KEY='B'*48)
        with patch.dict(os.environ,dict(self.env, **keys),clear=True), patch.object(signer,'ENABLED',True):
            signer.main()
        path = Path(self.env['RUNNER_TEMP'])/'lookup-puts.json'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        env = dict(self.env, CARDRADAR_X_BEARER_TOKEN=self.token, MEASUREMENT_TICKET=json.dumps(self.ticket))
        with patch.dict(os.environ,env,clear=True), patch.object(once,'exchange',self.exchange), \
             patch.object(once,'APPROVED',once.fingerprint(self.ticket)):
            once.main()
        self.assertFalse(path.exists())

    def test_receipt_and_duplicate(self):
        self.invoke()
        with ZipFile(BytesIO(self.objects['result.zip'])) as z:
            fields = json.loads(z.read('receipt.json'))['records'][0]['text_fields']
            for key, i in [('regular','short'),('note_tweet','long')]:
                entity = fields[key]['urls'][0]
                self.assertEqual(entity['display_url'], i+'.invalid')
                self.assertEqual(entity['url'], 'https://t.co/'+i)
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com',self.host,self.host])

    def test_stop(self):
        self.fail = True
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com'])

    def test_gates(self):
        for change in [dict(remaining_tenths_yen=26),dict(photos=True, photo_rights=True),
                       dict(registered_snapshot='bad'),dict(expires='2001-01-01T00:00:00Z')]:
            with patch.dict(self.ticket, change), self.assertRaisesRegex(SystemExit,'STOP'):
                self.invoke()
        self.token = ''
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertFalse(self.calls)


if __name__ == '__main__':
    with patch.object(socket,'socket',side_effect=AssertionError):
        unittest.main()
