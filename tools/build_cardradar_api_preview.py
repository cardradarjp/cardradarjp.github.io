"""Build an offline demo with the unchanged CardRadar renderer and invented data."""
from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import re
import shutil
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import test as renderer
from cardradar_api_view import convert

SHOPS = {
    'ds_nipponbashi2': 'ds-dora2-single',
    'ds_nipponbashi3': 'ds-dora3-single',
    'cardshop_gotcha': 'gotcha-single',
    'art_card_': 'art-card-single',
    'ado_renalinemax': 'adrenaline-single',
}

DEMO = [
    ('ds_nipponbashi2', 'ポケカ シングル買取 WANTED 更新買取表', 'シングル買取', ('dora2-a', 'dora2-b'), 12),
    ('ds_nipponbashi3', 'ポケカ BOX買取表 未開封BOX', '未開封BOX', ('dora3-box',), 33),
    ('cardshop_gotcha', 'ポケカ 定額買取 ノーマル・AR・RR買取表', '定額買取', ('gotcha-fixed',), 49),
    ('art_card_', 'ポケモンカード PSA10 買取表', 'PSA買取', ('art-psa',), 88),
    ('ado_renalinemax', 'ポケカ 強化買取 買取表 画像は現在確認できません', '画像なし', ('missing',), 97),
    ('ds_nipponbashi2', 'ポケカ シングル買取 前回分 買取表', '過去の買取表', ('dora2-old',), 9 * 1440),
]


def svg(title, kind, key):
    color = {'シングル買取': '#e05242', '未開封BOX': '#eb8b31', '定額買取': '#147878',
             'PSA買取': '#6e55a5'}.get(kind, '#3d6091')
    pag = '2 / 2' if key.endswith('-b') else '1 / 2' if key.endswith('-a') else 'サンプル'
    labels = ['見本カード A', '見本カード B', '見本カード C', '見本カード D', '見本カード E', '見本カード F']
    motifs = ('△', '○', '◇', '◎', '□', '☆')
    blocks = []
    for i in range(6):
        x, y = 36 + i % 2 * 550, 167 + i // 2 * 185
        blocks.append(f'''
          <g transform="translate({x} {y})">
            <rect width="529" height="167" rx="10" fill="#fff" stroke="#d6dce6" stroke-width="2"/>
            <rect x="17" y="17" width="91" height="127" rx="9" fill="{color}" opacity=".18"/>
            <text x="62" y="96" text-anchor="middle" font-size="51" fill="{color}">{motifs[i]}</text>
            <text x="131" y="48" font-size="25" font-weight="700" fill="#151a26">{labels[i]}</text>
            <text x="132" y="82" font-size="17" fill="#354058">仮データ / SAMPLE 0{i+1}</text>
            <text x="507" y="132" text-anchor="end" font-size="39" font-weight="800" fill="{color}">¥{(9800-1110*i):,}</text>
          </g>''')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="770" viewBox="0 0 1160 770" font-family="system-ui,sans-serif">
      <rect width="1160" height="770" fill="#f0f3f7"/>
      <path fill="{color}" d="M0 0h1160v142H0z"/>
      <text x="35" y="51" font-size="29" fill="white" font-weight="700">{escape(title)}</text>
      <text x="35" y="108" font-size="47" fill="white" font-weight="900">{escape(kind)}の見本</text>
      <text x="1124" y="99" text-anchor="end" font-size="23" fill="white">{pag}</text>
      {''.join(blocks)}
      <text x="38" y="747" font-size="21" font-weight="700" fill="#343a48">架空の画像・価格です。店舗発行の買取表ではありません。</text>
    </svg>'''


def fixture(stores, out):
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    users = [{'id': str(i + 1), 'username': name} for i, name in enumerate(stores)]
    account_ids = {u['username']: u['id'] for u in users}
    payload = {'data': [], 'includes': {'users': users, 'media': []}}
    demo_assets = {}
    for i, (name, body, kind, keys, minutes) in enumerate(DEMO):
        payload['data'].append({
            'id': str(900000000000000009 - i), 'author_id': account_ids[name],
            'text': '【架空サンプル】' + body,
            'created_at': (now - timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'attachments': {'media_keys': list(keys)},
        })
        for key in keys:
            if key == 'missing':
                continue
            payload['includes']['media'].append({'media_key': key, 'type': 'photo'})
            demo_assets[key] = f'assets/demo-{key}.svg'
            (out / demo_assets[key]).write_text(svg(stores[name]['shop_name'], kind, key), encoding='utf-8')
    return payload, demo_assets


def local_links(markup):
    return re.sub(r'https://x\.com/[A-Za-z0-9_]+/status/(90000000000000000[4-9])',
                  r'demo-source.html#\1', markup)


def decorate(markup, result):
    link_rows = ''.join(f'''
        <li><strong>{escape(post["shop_name"])}</strong> ・ {escape(post["display_type_label"])}
        <a href="{escape(post["tweet_url"], quote=True)}">元の投稿へ（見本）</a></li>'''
        for post in result.link_only)
    missing = f'''
    <details class="cr-preview-missing">
      <summary>画像を表示できない投稿：{len(result.link_only)}件</summary>
      <ul>{link_rows}</ul>
    </details>''' if result.link_only else ''
    note = f'''
    <aside class="cr-preview-banner" aria-label="試作の説明">
      <span class="cr-preview-tag">非公開プレビュー</span>
      <h2>API版の買取表を試す</h2>
      <p>架空の買取画像・価格です。店舗名は表示確認用です。<strong>Xへの通信・課金はありません。</strong></p>
      <p class="cr-preview-tip">ドラスタの画像で「縦3分割」や「6分割」を試せます。</p>
      {missing}
    </aside>'''
    css = '''<style>
      .cr-preview-banner{margin:12px 0 16px;padding:14px 16px;border:1px solid #444d5c;background:#1a202a;color:#eef0f5;border-radius:14px;max-width:100%}
      .cr-preview-tag{font-size:11px;font-weight:800;display:inline-block;border-radius:25px;padding:3px 8px;color:#0c3128;background:#a7ead3}
      .cr-preview-banner h2{font-size:18px;margin:.35rem 0}
      .cr-preview-banner p{margin:.35rem 0;font-size:12px;color:#e2e9f4;line-height:1.55}
      .cr-preview-banner .cr-preview-tip{color:#bfcde3}
      .cr-preview-missing{font-size:12px;border-top:1px solid #455061;margin-top:10px;padding-top:9px;line-height:1.6}
      .cr-preview-missing summary{cursor:pointer;min-height:32px}
      .cr-preview-missing ul{margin:0;padding:0 0 0 18px}
      .cr-preview-missing a{color:#b7e9ff;display:inline-flex;min-height:36px;align-items:center}
    </style>'''
    markup = markup.replace('</head>', '<meta name="robots" content="noindex,nofollow">' + css + '</head>', 1)
    markup = markup.replace('  <div class="search-area"', note + '  <div class="search-area"', 1)
    markup = markup.replace('LAST CHECK : ', '見本の生成日時：')
    markup = markup.replace('確認：', '見本の投稿：').replace('Xで開く', '元の投稿へ（見本）')
    return local_links(markup)


def build(out):
    out = out.resolve()
    if out == ROOT or out == ROOT.parent or (out.is_relative_to(ROOT) and out.relative_to(ROOT).parts[0] in {'assets', 'stores', '.github'}):
        raise ValueError('Use a separate output directory, not a production directory')
    (out / 'assets').mkdir(parents=True, exist_ok=True)
    (out / 'stores').mkdir(exist_ok=True)
    for name in ('cardradar-theme.css', 'cardradar-header-logo-transparent.png'):
        shutil.copyfile(ROOT / 'assets' / name, out / 'assets' / name)
    icon = ROOT / 'icon-512.png'
    if icon.exists():
        shutil.copyfile(icon, out / 'icon-512.png')
    else:
        shutil.copyfile(ROOT/'assets'/'cardradar-header-logo-transparent.png', out/'icon-512.png')
    shops = {account: renderer.get_source(source) for account, source in SHOPS.items()}
    if not all(shops.values()):
        raise ValueError(f'Missing fixture stores: {[a for a in shops if not shops[a]]}')
    payload, assets = fixture(shops, out)
    result = convert(payload, shops, renderer.normalize_post,
                     lambda p: not renderer.is_non_pokemon_post(p) and not renderer.is_non_buy_notice_post(p),
                     approved_demo_assets=assets)
    if [len(result.image_posts), len(result.link_only)] != [5, 1]:
        raise ValueError('Fixture rendering has unexpected coverage')
    data = renderer.posts_by_source_from_data(result.image_posts)
    update = datetime.now(timezone(timedelta(hours=9))).strftime('%Y/%m/%d %H:%M JST')
    demo_slugs = {v['shop_slug'] for v in shops.values()}
    real_get_shops = renderer.get_physical_shops
    def shown_shops(*args, **kwargs):
        return [shop for shop in real_get_shops(*args, **kwargs) if shop['shop_slug'] in demo_slugs]
    with patch.object(renderer, 'get_physical_shops', shown_shops):
        page = decorate(renderer.build_area_page(data, update), result)
    (out / 'index.html').write_text(page, encoding='utf-8')
    (out / 'osaka-nihonbashi.html').write_text(page, encoding='utf-8')
    (out / 'osaka.html').write_text(page, encoding='utf-8')
    for shop in renderer.get_physical_shops('osaka-nihonbashi'):
        if shop['shop_slug'] not in demo_slugs:
            continue
        page = renderer.build_store_page(shop, data, update)
        page = local_links(page).replace('demo-source.html#', '../demo-source.html#').replace('assets/demo-', '../assets/demo-').replace('Xで開く', '元の投稿へ（見本）')
        page = page.replace('</head>', '<meta name="robots" content="noindex,nofollow"></head>', 1)
        page = page.replace('<body>', '<body><p style="text-align:center;background:#163b32;color:white;padding:10px">非公開プレビュー：架空データ</p>', 1)
        (out / 'stores' / (shop['shop_slug'] + '.html')).write_text(page, encoding='utf-8')
    (out / 'demo-source.html').write_text('''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CardRadar：元投稿リンクの見本</title><body style="font:1rem system-ui;margin:2rem"><h1>元の投稿へ（見本）</h1><p>このプレビューは架空データのため、Xの投稿はありません。実際のデータではここから元投稿を開きます。</p><a href="./">プレビューへ戻る</a></body></html>''', encoding='utf-8')
    print(f'Built with {len(result.image_posts)} image posts and {len(result.link_only)} link-only post; no network calls.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    build(parser.parse_args().output)
