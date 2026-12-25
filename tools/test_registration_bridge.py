"""Pass the same offline saved directory as test_selected.py."""
from copy import deepcopy
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from registration_bridge import Ledger, ROOT, SavedTransport, initialize, process, verified_release
from test_selected import fixture, SAVED, SID


class Bridge(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.before = json.loads((ROOT/'manual_posts.json').read_text())
        initialize(self.work, self.before)
        self.mock = fixture(SAVED)
        self.mock.update(selected_ids=[SID], simulated_permissions=True)
        self.after = self.before+self.mock['registrations']
        self.transport = SavedTransport(self.mock, SAVED)

    def send(self):
        return process(self.work, SAVED, self.before, self.after, self.mock, self.transport)

    def test_restart(self):
        first = self.send()
        self.assertEqual((self.transport.calls, self.transport.images), (1,1))
        self.assertIn('ids='+SID, self.transport.target)
        with self.assertRaises(ValueError):
            self.send()
        new = str(int(SID)+1)
        self.before = self.after
        row = self.after[-1]
        self.after = self.before+[dict(row, statusId=new, url=row['url'].replace(SID,new))]
        self.mock['selected_ids'] = [new]
        self.mock['response']['data'][0].update(id=new, edit_history_tweet_ids=[new])
        self.mock['grants'][new] = deepcopy(self.mock['grants'][SID])
        self.mock['grants'][new]['split'] = False
        self.transport = SavedTransport(self.mock, SAVED)
        second = self.send()
        self.assertNotEqual(first, second)
        self.assertEqual(verified_release(self.work, self.after), second)
        with self.assertRaises(ValueError):
            verified_release(self.work, self.before)
        Ledger(self.work).suppress([SID])
        with self.assertRaises(ValueError):
            verified_release(self.work, self.after)
        self.assertEqual(self.transport.images, 0)
        html = (second/'stores/obachan.html').read_text()
        for sid in [SID, new]:
            self.assertIn(sid, html)
        self.assertEqual(len(list((second/'assets').glob('*.jpg'))), 1)

    def test_reject(self):
        self.after.reverse()
        with self.assertRaises(ValueError):
            self.send()
        self.after.reverse()
        self.mock['selected_ids'] = []
        with self.assertRaises(ValueError):
            self.send()
        self.assertEqual(self.transport.calls, 0)

    def test_error(self):
        self.mock['image_status'] = {'3_1':[302,'image/jpeg']}
        with self.assertRaises(RuntimeError):
            self.send()
        self.assertFalse((self.work/'CURRENT').exists())
        with self.assertRaises(ValueError):
            Ledger(self.work).reserve([str(int(SID)+1)], True)

    def test_delete(self):
        self.mock['response']['includes']['users'][0]['protected'] = True
        release = self.send()
        self.assertTrue(Ledger(self.work).blocked(SID))
        self.assertEqual(self.transport.images, 0)
        self.assertFalse((release/'stores/obachan.html').exists())


if __name__ == '__main__':
    with patch.object(socket, 'socket', side_effect=AssertionError):
        unittest.main()
