"""Private, single-batch preview. Never writes to the production checkout."""
import argparse
from datetime import datetime
from html import escape
import json
from pathlib import Path
import re
import tempfile

from selected_lookup import Ledger, ROOT, TYPES, lookup_plan, normalize, replay, require, select

P = replay.posters
NOTICE = '【テスト専用・架空の登録／保存画像の再生】'


def render(row, picker):
    sid = row['id']
    name = escape(row['name'])
    typ = 'x_post_' + TYPES[row['category']]
    attrs = (f'data-status="{sid}" data-store="{name}" data-brand="{row["brand"]}" '
             f'data-types="{typ}" data-search="{name} @{row["account"]} {escape(row.get("text",""))}"')
    link = f'<a class="local-x" href="{row["url"]}">Xで見る</a>'
    if row.get('fictional'):
        link = link.replace('Xで見る','店舗プロフィール')
    store = f'<article class="store-post-card" data-cr-source="{sid}" data-range-default="1" data-range-expanded="1" {attrs}>'
    article = f'<article class="timeline-post post-with-source-rail" {attrs}'
    if not row['photos']:
        fallback = NOTICE + name + ' ' + link + '</article>'
        return article + ' data-cardradar-pilot="' + sid + '">' + fallback, [store + fallback]
    author = (f'<a class="local-author" href="https://x.com/{row["account"]}"><span>'
              f'<strong>{escape(row["author"])}</strong><small>@{row["account"]}</small></span></a>')
    body = (f'<div class="post-body-card post-source-note" data-cr-source="{sid}">{author}{link}'
            f'<time datetime="{row["created"]}"></time><div class="local-text" id="selected-{sid}">'
            f'{NOTICE}{escape(row["text"])}</div></div>')
    article += (f' data-cardradar-pilot="{sid}"><div class="timeline-head"></div>'
                '<div class="timeline-images post-photo-rail" data-post-photo-rail>')
    feed = article + body.replace('id="selected-', 'id="feed-')
    cards = [body]
    for src, w, h in row['photos']:
        image = f'<img src="{src}" width="{w}" height="{h}" alt="検証用保存画像">'
        feed += f'<div class="timeline-image">{image}</div>'
        cards.append(store + '<div class="store-post-meta"></div><div class="store-image-item">'
                     '<div class="timeline-image store-post-image">' + image + '</div>' + picker + '</div></article>')
    return feed + '</div></article>', cards


def compile_files(rows, state, files, withheld=()):
    assets = ROOT/'assets'
    page = (ROOT/replay.PAGE).read_text()
    manual = (assets/replay.MANUAL).read_text()
    prefix, data, suffix = replay.parse((assets/P.AREA).read_text())
    pilot = P.render((assets/P.PILOT).read_text(), state)
    css = (assets/'cardradar-photo-pilot.css').read_text()
    picker = re.search(r'<label class="store-image-controls store-split-picker">.*?</label>',
                       data['stores'][0]['html'][1], re.S)[0]
    details = {}
    for row in sorted(rows, key=lambda r: datetime.fromisoformat(r['created'])):
        slug = row['slug']
        feed, cards = render(row, picker)
        data['timeline'].insert(0, feed)
        details.setdefault(slug, []).insert(0, feed)
        shop = next((s for s in data['stores'] if s['slug'] == slug), None)
        if not shop:
            shop = dict(slug=slug, railId='selected-'+slug, shortcut='', html=[])
            data['stores'].append(shop)
        shop.update(name=row['name'], latest=max(shop.get('latest',''), row['created'][:10]))
        shop['html'][:0] = cards
    suffix = replay.once(suffix, "const name='ドラスタ", "const name=s.name?s.name+' ':'ドラスタ")
    suffix = replay.once(suffix, "    const rail=group?.querySelector('.store-post-carousel');", """
    if(s.name && group){
      const panel=document.querySelector('.store-panel-card[href="stores/'+s.slug+'.html"]');
      if(panel?.classList.contains('is-waiting')){
        panel.classList.remove('is-waiting');
        panel.querySelector('.store-panel-meta').textContent='テスト専用・手動登録';
      }
      group.dataset.selected='true';
      delete group.dataset.waiting;
      delete group.dataset.noVisiblePosts;
      group.classList.remove('is-waiting');
      group.querySelector('.store-status-badge')?.remove();
      if(!group.querySelector('.store-post-carousel')){
        const el=document.createElement('div');el.className='store-post-carousel';group.append(el);
      }
      group.dataset.defaultMeta=group.dataset.expandedMeta='テスト専用';
      group.querySelector('.store-group-meta').textContent='テスト専用';
    }
    const rail=group?.querySelector('.store-post-carousel');""")
    suffix = replay.once(suffix, '      rail.prepend(addition);', """
      for(const card of addition.querySelectorAll('[data-status]')){
        rail.querySelector('[data-manual-post][data-status="'+card.dataset.status+'"]')?.remove();
      }
      rail.prepend(addition);""")
    manual = replay.once(manual, '      items.forEach(item => {',
                         '      items.forEach(item => {\n        if(' + json.dumps(list(withheld)) +
                         '.includes(String(item.statusId)))return;')
    manual = replay.once(manual, '        const group = findStoreGroup(item.store);',
                         """        if(document.querySelector('.store-post-card[data-cr-source="'+CSS.escape(String(item.statusId))+'"]'))return;
        const group = findStoreGroup(item.store);""")
    suffix = replay.once(suffix, '    Object.assign(keys,data.media);',
                         '    Object.assign(keys,data.media);'+''.join(
                             'postTimes.set('+json.dumps(r['id'])+',Date.parse('+json.dumps(r['created'])+'));'
                             for r in rows))
    area = prefix + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + suffix
    pilot = replay.once(pilot, "x.textContent='Xで見る ↗';",
                        "x.textContent=x.href.includes('/status/')?'Xで見る ↗':'店舗X ↗';")
    pilot = replay.once(pilot, 'posterLayouts.get(key)', r"posterLayouts.get(key||(url.origin===location.origin&&url.pathname.match(/^\/assets\/(selected_[a-f0-9]+)\.jpg$/)?.[1]))")
    pilot = pilot.replace('const area=[', 'const area=!!document.querySelector("[data-selected-detail]")||[')
    pilot = pilot.replace('.store-group[data-brand=dragonstar] .store-post-card[data-cr-source]',
                          '.store-group .store-post-card[data-cr-source]')
    pilot = pilot.replace('#storeView .store-group[data-brand="dragonstar"] .store-split-picker',
                          '#storeView .store-group:is([data-brand="dragonstar"],[data-selected]) .store-split-picker')
    pilot = pilot.replace(r'.store-group[data-brand=\"dragonstar\"]',
                          r'.store-group:is([data-brand=\"dragonstar\"],[data-selected])')
    css = css.replace('.store-group[data-brand=dragonstar]', '.store-group:is([data-brand=dragonstar],[data-selected])')
    version = replay.digest((area+pilot+manual+css+page).encode())[:20]
    for slug, feeds in details.items():
        path = 'stores/'+slug+'.html'
        html = (ROOT/path).read_text().replace('>取得待ち<', '>テスト専用<')
        fragment = f"""
<link rel="stylesheet" href="/assets/cardradar-photo-pilot.css?v={version}">
<section data-selected-detail id="timelineView"><div id="timelineList">{''.join(feeds)}</div></section>
<div id="storeView" hidden><div class="store-group" data-selected><div class="store-image-item">{picker}</div></div></div>
<script>
window.postTimes=new Map();
for(const post of document.querySelectorAll('[data-selected-detail] .timeline-post[data-cardradar-pilot]')){{
 if(!post.querySelector('.local-author'))continue;
 const row=document.createElement('div');row.className='cr-pilot-attribution';
 row.append(post.querySelector('.local-author'),post.querySelector('.local-x'));
 post.querySelector('.timeline-head').append(row);
}}
</script><script src="/assets/{P.PILOT}?v={version}"></script>"""
        files[path] = replay.once(html, '</main>', fragment+'</main>').encode()
    for path, source, tag in [(replay.PAGE, page, replay.MANUAL+'?v=20261224-151'),
                              ('assets/'+replay.MANUAL, manual, P.AREA+'?v=8'),
                              ('assets/'+P.AREA, area.replace('pilot.css?v=6','pilot.css?v='+version), P.PILOT+'?v=8')]:
        files[path] = replay.once(source, tag, tag.split('?')[0]+'?v='+version).encode()
    files['assets/'+P.PILOT] = pilot.encode()
    files['assets/cardradar-photo-pilot.css'] = css.encode()


def stage(work, files):
    manifest = json.dumps({k: replay.digest(v) for k, v in files.items()}, sort_keys=True)
    generation = replay.digest(manifest.encode())
    releases = work/'releases'
    releases.mkdir(exist_ok=True)
    if not (releases/generation).exists():
        with tempfile.TemporaryDirectory(dir=releases) as tmp:
            folder = Path(tmp)/'bundle'
            for path, raw in files.items():
                (folder/path).parent.mkdir(parents=True, exist_ok=True)
                (folder/path).write_bytes(raw)
            (folder/'manifest.json').write_text(manifest)
            folder.rename(releases/generation)
    folder = replay.verify(work, generation)
    P.atomic(work/'CURRENT', generation)
    return folder


def run(saved, work, request):
    ledger = Ledger(work)
    batch = select(request['registrations'])
    data = replay.parse((ROOT/'assets'/P.AREA).read_text())[1]
    state, _ = P.register(data['media'], saved)
    require(len(state['images']) == 41 and P.render((ROOT/'assets'/P.PILOT).read_text(), state)
            == (ROOT/'assets'/P.PILOT).read_text())
    # This tool produces one complete snapshot, never incremental replacement.
    require(not (work/'CURRENT').exists())
    plan = lookup_plan(batch)
    ledger.reserve(plan['params']['ids'].split(','), request.get('simulated_cost_known'))
    try:
        require(request['status'] == 200)
        rows, files = normalize(batch, request['response'], request['grants'], saved, state, ledger)
        compile_files(rows, state, files, [i for i in batch if ledger.blocked(i)])
        folder = stage(work, files)
    except Exception:
        ledger.finish(False)
        raise
    ledger.finish(True)
    return folder


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('saved', 'work', 'mock'):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    try:
        print(run(args.saved, args.work, json.loads(args.mock.read_text())).name)
    except Exception:
        raise SystemExit('Stopped. Preserve registration and ledger. No retry.') from None
