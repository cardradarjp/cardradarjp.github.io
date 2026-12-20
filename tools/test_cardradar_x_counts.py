import io
import re
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import cardradar_x_counts as app


class CountsTests(unittest.TestCase):
    def test_pilot_is_one_group(self):
        self.assertEqual(len(app.queries(app.PILOT, 'wide')), 1)

    def test_all_accounts_appear_once(self):
        accounts = app.source_accounts()
        queries = app.queries(accounts, 'wide')
        self.assertGreaterEqual(len(accounts), 50)
        self.assertLessEqual(len(queries), app.MAX_REQUESTS)
        for account in accounts:
            self.assertEqual(sum(len(re.findall(r'from:' + re.escape(account) + r'\b', query)) for query in queries), 1)

    def test_parses_both_documented_response_names(self):
        self.assertEqual(app.count({'meta': {'total_post_count': 100}}), 100)
        self.assertEqual(app.count({'meta': {'total_tweet_count': 0}}), 0)

    def test_no_completion_on_partial_data(self):
        for response in ({'meta': {'total_tweet_count': 2, 'next_token': 'n'}},
                         {'meta': {'total_post_count': 2}, 'errors': [{}]}, {'meta': {}}):
            with self.assertRaises(ValueError):
                app.count(response)

    def test_counts_request_does_not_read_posts_or_media(self):
        opener = type('Fake', (), {})()
        with patch.object(app, 'build_opener', return_value=opener):
            def open_fake(request, timeout):
                url = urlsplit(request.full_url)
                self.assertEqual(url.netloc, 'api.x.com')
                self.assertEqual(url.path, '/2/tweets/counts/recent')
                self.assertEqual(set(parse_qs(url.query)), {'query', 'granularity', 'start_time', 'end_time'})
                self.assertEqual(request.get_header('Authorization'), 'Bearer test-token')
                return io.BytesIO(b'{"meta":{"total_post_count":0}}')
            opener.open = open_fake
            self.assertEqual(app.request_count('test-token', 'example', 'start', 'end'), 0)

    def test_30_day_estimate_and_common_cutoff(self):
        now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
        with patch.object(app, 'request_count', side_effect=[100, 75]) as mock:
            result = app.measurement(['one', 'two'], 'test-token', now)
        self.assertEqual([call.args[2:] for call in mock.call_args_list],
                         [tuple(result['window_utc'])] * 2)
        self.assertEqual(result['total'], 175)
        self.assertEqual(result['average_per_day'], Decimal('25.01'))
        self.assertEqual(result['posts_only_usd_30_days'], Decimal('3.75'))


if __name__ == '__main__':
    unittest.main()
