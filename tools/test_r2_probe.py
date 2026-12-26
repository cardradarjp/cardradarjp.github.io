"""Offline only. Uses dummy environment values, never opens sockets."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import socket
import unittest
from unittest.mock import patch
import yaml

import lookup_once
import r2_probe as app


class Check(unittest.TestCase):
    def setUp(self):
        self.env = dict(GITHUB_ACTOR='cardradarjp', GITHUB_TRIGGERING_ACTOR='cardradarjp',
                        GITHUB_REF='refs/heads/main', GITHUB_EVENT_NAME='workflow_dispatch',
                        GITHUB_REPOSITORY=app.REPO, GITHUB_SHA='1'*40, R2_APPROVED_SHA='1'*40,
                        GITHUB_RUN_ATTEMPT='1', R2_CONFIRM='approve-r2-only',
                        R2_ACCESS_KEY_ID='x'*32, R2_SECRET_ACCESS_KEY='y'*64,
                        R2_BUCKET='test-only', R2_ENDPOINT='https://'+'0'*32+'.r2.cloudflarestorage.com')
        self.calls = []

    def test_lock(self):
        with self.assertRaisesRegex(SystemExit, 'LOCKED'):
            app.main()
        with patch.object(app, 'ENABLED', True):
            for field in self.env:
                if field.startswith('GITHUB_') or field in ('R2_CONFIRM','R2_APPROVED_SHA'):
                    with self.assertRaises(ValueError):
                        app.authorize(dict(self.env, **{field:'invalid'}))

    def test_compatibility(self):
        urls = app.lookup_puts(self.env, 600)
        for key, name in [('RESERVE_PUT','reservation.json'), ('RESULT_PUT','result.zip')]:
            lookup_once.signed(urls[key], name, datetime.now(timezone.utc).timestamp()+300,
                               self.env['R2_ENDPOINT'][8:], self.env['R2_BUCKET'])
        with self.assertRaises(ValueError):
            app.presign(self.env, 'DELETE', 'cardradar/first-lookup/reservation.json')

    def test_vector(self):
        # Public AWS S3 SigV4 example, GET /test.txt, 24 May 2013.
        canonical = ('GET\n/test.txt\nX-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential='
                     'AKIAIOSFODNN7EXAMPLE%2F20130524%2Fus-east-1%2Fs3%2Faws4_request&'
                     'X-Amz-Date=20130524T000000Z&X-Amz-Expires=86400&X-Amz-SignedHeaders=host\n'
                     'host:examplebucket.s3.amazonaws.com\n\nhost\nUNSIGNED-PAYLOAD')
        result = app.signature('wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', '20130524T000000Z',
                               'us-east-1', canonical)
        self.assertTrue(result.startswith('aeeed9bbccd4d02ee5c0109b86d86835'))

    def invoke(self, fail=0):
        calls = self.calls
        calls.clear()
        test = self
        class Fake:
            def __init__(self, host, timeout):
                test.assertEqual(host, test.env['R2_ENDPOINT'][8:])

            def request(self, method, path, body, headers):
                idx = len(calls)
                calls.append(method)
                test.assertEqual(method, ('PUT','PUT','PUT','GET','GET','DELETE','GET')[idx])
                test.assertEqual(headers, {'If-None-Match':'*'} if idx < 2 else {})
                test.assertEqual('?' in path, idx != 4)
                test.assertRegex(path.split('?')[0], '^/test-only/cardradar/probe/[a-f0-9]{32}$')
                if idx < 3:
                    test.assertLessEqual(len(body), 1024)

            def getresponse(self):
                if len(calls) == fail:
                    raise TimeoutError('private diagnostic')
                r = BytesIO(app.PAYLOAD)
                r.status = (200,412,403,200,403,204,404)[len(calls)-1]
                return r

            def close(self):
                pass

        def child(exe, argv, env):
            self.assertFalse(set(env) & {'R2_ACCESS_KEY_ID','R2_SECRET_ACCESS_KEY','R2_ENDPOINT','R2_BUCKET'})
            with patch.dict(app.os.environ, env, clear=True), patch.object(app.sys,'argv',argv[-2:]):
                app.main()

        out = StringIO()
        with patch.dict(app.os.environ, self.env, clear=True), patch.object(app.sys,'argv',['probe']), \
             patch.object(app,'ENABLED',True), patch.object(app.os,'execve',child), \
             patch.object(app,'HTTPSConnection',Fake), redirect_stdout(out):
            if fail:
                with self.assertRaisesRegex(SystemExit,'^STOP R2. No retry. Check for residual test object.$'):
                    app.main()
                self.assertEqual(out.getvalue(),'')
            else:
                app.main()
                self.assertEqual(out.getvalue(),'PASS R2 only. 7 requests.\n')
        self.assertEqual(len(calls), fail or 7)

    def test_sequence(self):
        self.invoke()
        for n in range(1,8):
            self.invoke(n)

    def test_template(self):
        template = Path('docs/r2-probe.yml.disabled').read_text()
        doc = yaml.load(template, Loader=yaml.BaseLoader)
        self.assertEqual(list(doc['on']), ['workflow_dispatch'])
        self.assertEqual(doc['permissions'], {'contents':'read'})
        self.assertIn(sha256(Path('tools/r2_probe.py').read_bytes()).hexdigest(), template)
        self.assertEqual(template.count('secrets.'), 4)
        self.assertNotRegex(template, 'BEARER|upload-artifact|cache:|pull_request')


if __name__ == '__main__':
    with patch.object(socket, 'socket', side_effect=AssertionError):
        unittest.main()
