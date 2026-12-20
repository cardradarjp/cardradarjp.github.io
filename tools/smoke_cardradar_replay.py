"""Run against CardRadar data.json and the real renderer without contacting X."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test as renderer
from cardradar_replay import replay, save_snapshot


def render_smoke():
    root = Path(__file__).resolve().parents[1]
    old = json.loads((root / 'data.json').read_text(encoding='utf-8'))
    previous = next(row for row in old if 'ds_otaroad_chuo/status/' in row.get('tweet_url', ''))
    shop = {'ds_nipponbashi2': renderer.get_source('ds-dora2-single'),
            'ds_otaroad_chuo': renderer.get_source(previous['source_id'])}
    assert all(shop.values())
    before_rows = deepcopy(old)
    snapshot = {'rows': old, 'cursors': {'nipponbashi': '1'}}
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    common = {'created_at': now, 'text': 'ポケカ 買取表 シングル 見本'}
    rows = [
        dict(common, id='8999999999999999995', author_id='52', attachments={'media_keys': ['one', 'two']}),
        dict(common, id='8999999999999999994', author_id='52', attachments={'media_keys': ['missing']}),
        dict(common, id=str(previous['status_id']), author_id='51', attachments={'media_keys': ['one']}),
    ]
    includes = {'users': [{'id': '52', 'username': 'ds_nipponbashi2'},
                          {'id': '51', 'username': 'ds_otaroad_chuo'}],
                'media': [{'media_key': 'one', 'type': 'photo'},
                          {'media_key': 'two', 'type': 'photo'}]}
    pages = [{'data': rows[:1], 'includes': includes, 'meta': {'next_token': 'page2'}},
             {'data': rows[1:], 'includes': includes, 'meta': {}}]
    optional = {'approved_demo_assets': {'one': 'assets/demo-dora2-a.svg', 'two':'assets/demo-dora2-b.svg'}}
    final, stats = replay(snapshot, {'nipponbashi': pages}, shop, renderer.normalize_post,
                          lambda p: not renderer.is_non_buy_notice_post(p) and not renderer.is_non_pokemon_post(p), **optional)
    assert stats == {'added_images':1,'added_links':1,'duplicate_posts':1,'ignored':0}, stats
    assert final['rows'][:-1] == before_rows and snapshot['rows'] == before_rows
    assert final['cursors']['nipponbashi'] == '8999999999999999995'
    new = final['rows'][-1]
    assert new['image_count'] == 2 and new['shop_slug'] == 'dragonstar-nihonbashi-2'
    updated, again = replay(final, {'nipponbashi': pages}, shop, renderer.normalize_post, lambda _: True, **optional)
    assert updated == final and again['duplicate_posts'] == 3
    try:
        replay(final, {'nipponbashi': pages[:1]}, shop, renderer.normalize_post, lambda _: True, **optional)
    except ValueError as error:
        assert 'incomplete' in str(error)
    else:
        raise AssertionError('A truncated response must be rejected')

    with TemporaryDirectory() as folder:
        path = Path(folder) / 'replay-only.json'
        save_snapshot(path, final)
        assert json.loads(path.read_text(encoding='utf-8')) == final

    display = renderer.posts_by_source_from_data(final['rows'])
    html = renderer.build_area_page(display, now)
    assert 'data-status="8999999999999999995"' in html
    for a in ('assets/demo-dora2-a.svg', 'assets/demo-dora2-b.svg', '縦3分割', '6分割', '拡大', '店舗別', '新着順'):
        assert a in html, a
    # All rendering happened as a string. No browser, filesystem publishing, or network access.
    print(json.dumps({'legacy_rows_unchanged': len(before_rows), 'new_image_posts': stats['added_images'],
                      'new_image_count': new['image_count'], 'link_only': stats['added_links'],
                      'duplicates_skipped': stats['duplicate_posts'], 'new_rows': len(final['rows']),
                      'same_renderer': True, 'replay_did_not_add_rows': True,
                      'incomplete_page_kept_old_snapshot': True}, ensure_ascii=False))


if __name__ == '__main__':
    render_smoke()
