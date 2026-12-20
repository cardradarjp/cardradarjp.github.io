import unittest

from cardradar_x_pilot import QUERY, preview


class PilotTests(unittest.TestCase):
    def payload(self):
        def row(ident, author, text):
            return {'id': ident, 'author_id': author, 'text': text,
                    'created_at': '2026-12-20T03:00:00Z'}
        return {
            'data': [
                row('1001', 'allowed', 'ポケカ 買取表 更新'),
                row('1002', 'allowed', 'BOX買取'),
                row('1003', 'unknown', 'ポケカ 買取表'),
                row('1004', 'allowed', 'ガンダム 買取'),
                row('1005', 'allowed', '買取 シングル'),
                row('1005', 'allowed', '買取 シングル'),
            ],
            'includes': {'users': [{'id': 'allowed', 'username': 'DS_NIPPONBASHI2'},
                                  {'id': 'unknown', 'username': 'another_shop'}]},
            'meta': {'result_count': 6},
        }

    def test_preview_filters_orders_and_uses_urls(self):
        result = preview(self.payload())
        self.assertEqual(result['matched'], 2)
        self.assertEqual([p['statusId'] for p in result['posts']], ['1005', '1001'])
        self.assertEqual(result['posts'][0]['url'], 'https://x.com/ds_nipponbashi2/status/1005')
        self.assertNotIn('text', result['posts'][0])

    def test_no_results(self):
        self.assertEqual(preview({'meta': {'result_count': 0}}), {'matched': 0, 'posts': []})

    def test_does_not_hide_incomplete_results(self):
        response = self.payload()
        response['meta']['next_token'] = 'next'
        with self.assertRaisesRegex(ValueError, 'More than 10'):
            preview(response)

    def test_partial_errors(self):
        response = self.payload()
        response['errors'] = [{'title': 'Forbidden'}]
        with self.assertRaisesRegex(ValueError, 'returned errors'):
            preview(response)

    def test_query_keeps_store_and_category_filters_separate(self):
        self.assertTrue(QUERY.startswith('(from:ds_nipponbashi OR '))
        self.assertIn(') (買取 OR 買取表', QUERY)
        self.assertTrue(QUERY.endswith('has:images -is:retweet -is:reply'))


if __name__ == '__main__':
    unittest.main()
