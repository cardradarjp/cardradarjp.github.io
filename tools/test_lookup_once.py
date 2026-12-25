"""Only the changed one-shot entry. All HTTPS calls are intercepted."""
from datetime import timedelta
from io import BytesIO
import json
from pathlib import Path
import socket
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import lookup_once as once
from test_selected import fixture, SAVED, SID


class Response(BytesIO):
    def __init__(self, code, data=b'', mime=''):
        super().__init__(data)
        self.status = code
        self.headers = {'Content-Type':mime, 'Content-Length':str(len(data))}

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class Entry(unittest.TestCase):
    def setUp(self):
        req = fixture(SAVED)
        now = once.datetime.now(once.timezone.utc)
        self.ticket = dict(appended=0, registered_snapshot=once.fingerprint(
            json.loads((once.ROOT/'manual_posts.json').read_text())), registrations=req['registrations'], authors={SID:'1'}, terms=True,
                           cost_known=True, balance_checked=True, no_auto_charge=True,
                           exclusive=True, retention_checked=True, remaining_tenths_yen=27,
                           photos=False, photo_rights=False, expires=(now+timedelta(minutes=10)).isoformat())
        self.reply = req['response']
        self.host = '0'*32+'.r2.cloudflarestorage.com'
        self.ticket.update(r2_host=self.host, r2_bucket='offline-only')
        self.prefix = '/offline-only'+once.PREFIX
        def url(name):
            return ('https://'+self.host+self.prefix+name+'?X-Amz-Algorithm=AWS4-HMAC-SHA256'
                    '&X-Amz-SignedHeaders=host%3Bif-none-match&X-Amz-Expires=1800&X-Amz-Date='+
                    now.strftime('%Y%m%dT%H%M%SZ')+'&X-Amz-Signature='+'0'*64+
                    '&X-Amz-Credential=mock%2F'+now.strftime('%Y%m%d')+'%2Fauto%2Fs3%2Faws4_request')
        self.env = dict(GITHUB_REPOSITORY='cardradarjp/cardradarjp.github.io', GITHUB_ACTOR=once.OWNER,
                        GITHUB_REF='refs/heads/main', GITHUB_EVENT_NAME='workflow_dispatch',
                        GITHUB_RUN_ATTEMPT='1', GITHUB_RUN_ID='10', GITHUB_SHA='a'*40,
                        APPROVED_SHA='a'*40, MEASURE='approve-one-lookup', RESERVE_PUT=url('reservation.json'),
                        RESULT_PUT=url('result.zip'), CARDRADAR_X_BEARER_TOKEN='mock-only-'*3)
        self.calls, self.objects = [], {}
        self.status = 200

    def connection(self, host, timeout):
        test = self
        class Fake:
            def request(self, method, path, body, headers):
                test.calls.append(host)
                test.assertEqual('Authorization' in headers, host == 'api.x.com')
                if host == 'api.x.com':
                    test.assertTrue(path.startswith('/2/tweets?') and SID in path)
                    self.response = Response(test.status, json.dumps(test.reply).encode(), 'application/json')
                elif host == 'pbs.twimg.com':
                    self.response = Response(200, (SAVED/Path(path).name).read_bytes(), 'image/jpeg')
                else:
                    test.assertEqual((host, method, headers), (test.host, 'PUT', {'If-None-Match':'*'}))
                    key = path.split('?')[0]
                    self.response = Response(412 if key in test.objects else 200)
                    test.objects.setdefault(key, body)
            def getresponse(self):
                return self.response
            def close(self):
                pass
        return Fake()

    def invoke(self):
        self.env['MEASUREMENT_TICKET'] = json.dumps(self.ticket)
        with patch.object(once, 'APPROVED', once.fingerprint(self.ticket)), \
             patch.dict(once.os.environ,self.env,clear=True), patch.object(once,'HTTPSConnection', self.connection):
            once.main()

    def test_lock(self):
        with self.assertRaisesRegex(SystemExit, 'LOCKED'):
            once.main()
        self.ticket.update(photos=True, photo_rights=True)
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.env.update(PHOTOS='approve-12-96MiB', GITHUB_RUN_ATTEMPT='2')
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertFalse(self.calls)

    def test_r2_scope(self):
        original = self.env['RESERVE_PUT']
        for old, new in [(self.host, self.host+'.example'), ('offline-only','other-bucket'),
                         ('reservation.json','result.zip'), ('auto','us-east-1'),
                         ('host%3Bif-none-match','host'), ('1800&','3601&'),
                         ('%2Fs3%2F','%2Fother%2F'), ('?','?acl=public-read&'),
                         ('?', '?X-Amz-Expires=10&')]:
            with self.subTest(field=old):
                self.env['RESERVE_PUT'] = original.replace(old,new)
                with self.assertRaisesRegex(SystemExit, 'STOP'):
                    self.invoke()
        self.assertFalse(self.calls)

    def test_once(self):
        self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com',self.host])
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls.count('api.x.com'),1)

    def test_photos(self):
        self.ticket.update(photos=True, photo_rights=True)
        self.env.update(PHOTOS='approve-12-96MiB')
        self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com','pbs.twimg.com',self.host])
        with ZipFile(BytesIO(self.objects[self.prefix+'result.zip'])) as z:
            self.assertIsNone(z.testzip())
            data = json.loads(z.read('receipt.json'))
            digest = data['evidence']['3_1']['sha256']
            self.assertEqual(once.replay.digest(z.read('assets/selected_'+digest+'.jpg')),digest)
            self.assertEqual(data['layouts']['cache'][digest]['mode'],'grid4x2')

    def test_stop(self):
        self.status = 429
        with self.assertRaisesRegex(SystemExit,'STOP'):
            self.invoke()
        self.assertEqual(self.calls,[self.host,'api.x.com'])
        self.assertEqual(len(self.objects),1)


if __name__ == '__main__':
    with patch.object(socket,'socket',side_effect=AssertionError):
        unittest.main()
