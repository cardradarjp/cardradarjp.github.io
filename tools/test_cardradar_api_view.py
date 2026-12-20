import copy
import unittest

from cardradar_api_view import convert, next_since_id


def norm(item, source):
    return {**item, **source}


class ApiViewTests(unittest.TestCase):
    def setUp(self):
        self.source = {'ds_example': {'shop_name': '見本店舗'}}
        self.payload = {'data': [{
            'id': '1999999999999999999', 'author_id': '10',
            'text': 'ポケカ 買取表', 'created_at': '2026-12-20T16:00:00Z',
            'attachments': {'media_keys': ['m1', 'm2']}
        }], 'includes': {'users': [{'id': '10', 'username': 'DS_Example'}],
                         'media': [{'media_key': 'm1', 'type': 'photo',
                                    'url': 'https://pbs.twimg.com/media/example.png'},
                                   {'media_key': 'm2', 'type': 'video',
                                    'url': 'https://pbs.twimg.com/media/preview.png'}]}}

    def test_no_rehosting_without_approval(self):
        result = convert(self.payload, self.source, norm, lambda _: True)
        self.assertEqual(result.image_posts, [])
        self.assertEqual(result.link_only[0]['tweet_url'], 'https://x.com/ds_example/status/1999999999999999999')

    def test_one_photo_and_no_video(self):
        result = convert(self.payload, self.source, norm, lambda _: True, approve_photo=lambda *_: True)
        self.assertEqual(result.image_posts[0]['image_count'], 1)

    def test_local_fixture_and_duplicate_preserve_id(self):
        self.payload['data'].append(copy.deepcopy(self.payload['data'][0]))
        result = convert(self.payload, self.source, norm, lambda _: True,
                         approved_demo_assets={'m1': 'assets/demo-check.svg'})
        self.assertEqual(result.image_posts[0]['status_id'], 1999999999999999999)
        self.assertEqual(result.image_posts[0]['image_urls'], ['assets/demo-check.svg'])
        self.assertEqual(result.ignored, 1)

    def test_foreign_media_link_is_never_rendered(self):
        self.payload['includes']['media'][0]['url'] = 'https://example.com/media/example.png'
        result = convert(self.payload, self.source, norm, lambda _: True, approve_photo=lambda *_: True)
        self.assertEqual(len(result.link_only), 1)

    def test_disallows_incomplete_response(self):
        self.payload['meta'] = {'next_token': 'pending'}
        with self.assertRaises(ValueError):
            convert(self.payload, self.source, norm, lambda _: True)

    def test_checkpoint_advances_only_after_full_persist(self):
        first = {'data': [{'id':'720'}], 'meta': {'next_token': 'next'}}
        last = {'data': [{'id':'719'}], 'meta': {}}
        self.assertEqual(next_since_id('710', [first, last], True), '720')
        self.assertEqual(next_since_id('710', [first], True), '710')
        self.assertEqual(next_since_id('710', [first, last], False), '710')


if __name__ == '__main__':
    unittest.main()
