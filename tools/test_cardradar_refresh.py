from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import run_cardradar_x_refresh as runner


class RefreshTests(unittest.TestCase):
    def test_fetch_uses_existing_id_or_activation_date_without_history(self):
        now = datetime(2026, 12, 20, 1, 0, tzinfo=timezone.utc)
        start = (now - timedelta(minutes=3)).strftime(runner.STAMP)
        sample = {'start_at':start,'cursors':{'ds_nipponbashi2':'52'}}
        calls = []
        def fake(_opener, _token, params):
            calls.append(params.copy())
            return {'data':[], 'meta':{'result_count':0}}
        results = runner.fetch_pilot(sample, 'mock', now=now, request_fn=fake)
        self.assertEqual(list(results), list(runner.PILOT))
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[0]['start_time'], start)
        self.assertEqual(calls[1]['since_id'], '52')
        self.assertNotIn('start_time', calls[1])
        self.assertEqual(calls[0]['expansions'],'attachments.media_keys')

    def test_page_cap_stops_without_retry(self):
        now = datetime(2026, 12, 20, 1, 0, tzinfo=timezone.utc)
        sample = {'start_at':(now - timedelta(minutes=3)).strftime(runner.STAMP)}
        calls = []
        def fake(_opener, _token, params):
            calls.append(params.copy())
            return {'data':[], 'meta':{'next_token':'next-page'}}
        with self.assertRaisesRegex(ValueError,'page budget'):
            runner.fetch_pilot(sample,'mock', now=now, request_fn=fake)
        self.assertEqual(len(calls), 1)

    def test_complete_staging_keeps_old_data_and_adds_images(self):
        root = runner.ROOT
        old = json.loads((root/'data.json').read_text(encoding='utf-8'))
        with TemporaryDirectory() as tmp:
            t = Path(tmp)
            asset = t/'assets'/'demo-replay.svg'
            asset.parent.mkdir()
            asset.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 3"><rect width="4" height="3" fill="blue"/></svg>')
            lookup = {'m1':'assets/demo-replay.svg'}
            files = {'assets/demo-replay.svg':asset}
            batch = {'ds_nipponbashi2': [{
                'data':[{'id':'8999999999999999993','author_id':'52','created_at':datetime.now(timezone.utc).strftime(runner.STAMP),
                         'text':'ポケカ 買取表 シングル 見本','attachments':{'media_keys':['m1']}}],
                'includes':{'users':[{'id':'52','username':'ds_nipponbashi2'}],
                            'media':[{'media_key':'m1','type':'photo'}]},
                'meta':{}
            }]}
            snapshot = {'rows':old, 'cursors':{}}
            out = t/'result'
            stats = runner.run(snapshot, batch, out, lookup, files)
            result = json.loads((out/'snapshot.json').read_text(encoding='utf-8'))
            self.assertEqual(result['rows'][:-1], old)
            self.assertEqual(result['cursors']['ds_nipponbashi2'], '8999999999999999993')
            self.assertEqual(stats['added_images'], 1)
            self.assertTrue((out/'site'/'assets'/'demo-replay.svg').is_file())
            area = (out/'site'/'osaka-nihonbashi.html').read_text(encoding='utf-8')
            self.assertIn('data-status="8999999999999999993"', area)
            self.assertIn('縦3分割', area)
            store = (out/'site'/'stores'/'dragonstar-nihonbashi-2.html').read_text(encoding='utf-8')
            self.assertIn('../assets/demo-replay.svg', store)
            with self.assertRaisesRegex(ValueError,'new output'):
                runner.stage_snapshot(result,out,files)


if __name__ == '__main__':
    unittest.main()
