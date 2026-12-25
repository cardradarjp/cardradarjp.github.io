"""Offline integration tests. Pass the existing 41-file folder."""
import json
from pathlib import Path
import socket
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from selected_preview import Ledger, ROOT, replay, run, select, stage
from selected_lookup import directory, normalize

SID = '2135000000000000000'
SAVED = Path(sys.argv.pop(1))


def fixture(saved, handle='Obachan_kaitori'):
    data = replay.parse((ROOT/'assets'/replay.posters.AREA).read_text())[1]
    url = next(u for item in data['media'].values() for u in item['image_urls']
               if u.endswith('.jpg') and replay.posters.analyse(saved/u.split('/')[-1], {})[1]['mode'] == 'grid4x2')
    path = saved/url.split('/')[-1]
    digest, info = replay.posters.analyse(path, {})
    registration = dict(statusId=SID, account=handle, category='未分類',
                        url=f'https://x.com/{handle}/status/{SID}', store=directory()[handle.lower()][1])
    post = dict(id=SID, author_id='1', created_at='2026-12-21T18:00:00Z', text='分割・画面連携の確認用（実際の投稿ではありません）',
                edit_history_tweet_ids=[SID], attachments=dict(media_keys=['3_1']))
    media = dict(media_key='3_1', type='photo', url=url, width=info['size'][0], height=info['size'][1])
    user = dict(id='1', username=handle, protected=False, name='テスト専用')
    grant = dict(author_id='1', origin='lookup', current=True, split=True, display=True, test_only=True, fictional=True,
                 media={'3_1': dict(sha256=digest, url=url)})
    return dict(registrations=[registration], response=dict(data=[post], includes=dict(users=[user], media=[media])),
                grants={SID: grant}, status=200, simulated_cost_known=True)


class TestSelection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.req = fixture(SAVED)

    def test_directory(self):
        row = self.req['registrations'][0]
        alt = dict(row, url=row['url'].replace('x.com', 'twitter.com')+'?s=20')
        self.assertEqual(list(select([row, alt])), [SID])
        for field in row:
            with self.assertRaises(ValueError):
                select([dict(row, **{field:'invalid'})])
        self.assertEqual(len(directory()), 106)

    def test_budget(self):
        ledger = Ledger(self.work)
        ledger.reserve([SID], True)
        with self.assertRaises(ValueError):
            Ledger(self.work).reserve([str(int(SID)+1)], True)
        ledger.finish(True)
        with self.assertRaises(sqlite3.IntegrityError):
            Ledger(self.work).reserve([SID], True)
        for i in range(1, 240):
            ledger.reserve([str(int(SID)+i)], True)
            ledger.finish(True)
        with self.assertRaises(ValueError):
            ledger.reserve([str(int(SID)+240)], True)

    def test_unknown(self):
        with self.assertRaises(ValueError):
            Ledger(self.work).reserve([SID])
        with self.assertRaises(ValueError):
            Ledger(self.work).reserve([SID], True)

    def test_atomic(self):
        folder = run(SAVED, self.work, self.req)
        for rel in [replay.PAGE, 'stores/obachan.html', 'assets/'+replay.posters.AREA]:
            self.assertTrue((folder/rel).exists())
        with patch.object(replay, 'verify', side_effect=ValueError):
            with self.assertRaises(ValueError):
                stage(self.work, {'dummy':b'1'})
        self.assertEqual((self.work/'CURRENT').read_text(), folder.name)
        replay.verify(self.work, folder.name)

    def test_fallback(self):
        ledger = Ledger(self.work)
        batch = select(self.req['registrations'])
        response = self.req['response']
        def adapt():
            return normalize(batch, response, self.req['grants'], SAVED, dict(images={}, cache={}), ledger)
        for field, value in [('display', False), ('current', False), ('media', {})]:
            with patch.dict(self.req['grants'][SID], {field:value}):
                self.assertFalse(adapt()[1])
        for field, value in [('width', 0), ('type', 'video'), ('url','https://invalid.example/x.jpg')]:
            with patch.dict(response['includes']['media'][0], {field:value}):
                self.assertFalse(adapt()[1])
        with patch.dict(response['includes']['users'][0], username='other'):
            with self.assertRaises(ValueError):
                adapt()
        with patch.dict(response['includes']['users'][0], protected=True):
            self.assertFalse(adapt()[0])
        self.assertFalse(adapt()[0])

    def test_three(self):
        from copy import deepcopy
        rows = self.req['registrations']
        data = self.req['response']
        for offset, handle in enumerate(('ds_nipponbashi2', 'amtaf_shop'), 1):
            sid = str(int(SID)+offset)
            slug, name, _ = directory()[handle]
            rows.append(dict(rows[0], statusId=sid, account=handle, store=name,
                             url=f'https://x.com/{handle}/status/{sid}'))
            data['data'].append(dict(data['data'][0], id=sid, author_id=str(offset+1),
                                     edit_history_tweet_ids=[sid]))
            data['includes']['users'].append(dict(data['includes']['users'][0],
                                                  id=str(offset+1), username=handle))
            self.req['grants'][sid] = deepcopy(self.req['grants'][SID])
            self.req['grants'][sid].update(author_id=str(offset+1), display=offset == 1)
        release = run(SAVED, self.work, self.req)
        self.assertEqual(len(list((release/'assets').glob('*.jpg'))), 1)
        for row in rows:
            slug = directory()[row['account'].lower()][0]
            html = (release/'stores'/(slug+'.html')).read_text()
            self.assertIn(row['statusId'], html)
            self.assertEqual('selected_' in html, slug != directory()['amtaf_shop'][0])

    def test_error(self):
        self.req['status'] = 429
        with self.assertRaises(ValueError):
            run(SAVED, self.work, self.req)
        with self.assertRaises(ValueError):
            Ledger(self.work).reserve([str(int(SID)+1)], True)


if __name__ == '__main__':
    with patch.object(socket, 'socket', side_effect=AssertionError):
        unittest.main()
