"""Offline only. No transport, credential handling or public output."""
import ast
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
TYPES = dict(zip(['シングル', 'BOX', '定額', 'PSA・鑑定品', '未分類'],
                 ['single', 'box', 'fixed', 'psa', 'other']))
FIELDS = {'expansions': 'attachments.media_keys',
          'tweet.fields': 'author_id,created_at,attachments,entities,note_tweet,edit_history_tweet_ids,withheld',
          'media.fields': 'type,url,width,height'}
LIMIT = 8 * 1024**2


def require(condition):
    if not condition:
        raise ValueError('Blocked offline selection')


def directory():
    tree = ast.parse((ROOT/'test.py').read_text())
    assignments = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign)
                   and isinstance(n.targets[0], ast.Name)}
    shops = {h.lower(): (slug, name, slug) for slug, name, h in
             ast.literal_eval(assignments['WAITING_SHOPS'])}
    for node in assignments['SOURCES'].elts:
        if not isinstance(node, ast.Dict):
            continue
        row = {k.value: v for k, v in zip(node.keys, node.values)}
        url = row.get('url')
        if isinstance(url, ast.Call) and getattr(url.func, 'id', '') == 'x_search_url':
            key = url.args[0].value.lower()
            shop = tuple(row[k].value for k in ('shop_slug', 'shop_name', 'brand_id'))
            require(shops.setdefault(key, shop) == shop)
    require(len(shops) == 106)
    return shops


def select(rows, blocked=(), *, before=None):
    shops = directory()
    seen = set(blocked)
    for file, key in [('data.json', 'status_id'), ('manual_posts.json', 'statusId')]:
        snapshot = before if key == 'statusId' and before is not None else json.loads((ROOT/file).read_text())
        seen.update(str(x[key]) for x in snapshot)
    # Same snapshot as replay_post.parse, without importing the image stack.
    _, payload = (ROOT/'assets/cardradar-photo-osaka-nihonbashi.js').read_text().split('const data=')
    data, _ = json.JSONDecoder().raw_decode(payload)
    seen.update(k.rsplit('_', 1)[1] for k in data['media'])
    result = {}
    for row in rows:
        m = re.fullmatch(r'https://(?:www\.)?(?:x|twitter)\.com/([a-zA-Z0-9_]{1,15})/status/([1-9][0-9]{17,18})/?(?:\?[^#\s]*)?', row['url'])
        require(m and m[2] == row['statusId'] and m[1].lower() == row['account'].lower())
        h, sid = m[1].lower(), m[2]
        require(h in shops and row['category'] in TYPES)
        slug, name, brand = shops[h]
        require(row['store'] == 'その他' or (h == 'ds_nipponbashi' and row['store'] == 'ドラスタ日本橋') or ''.join(row['store'].split()) == ''.join(name.split()))
        if sid not in seen:
            item = dict(id=sid, account=h, slug=slug, name=name, brand=brand,
                        category=row['category'], url=f'https://x.com/{h}/status/{sid}')
            require(result.setdefault(sid, item) == item)
    require(1 <= len(result) <= 3)
    return result


def lookup_plan(batch, *, combined=False):
    """Inert descriptor only. No request or credential is constructed."""
    require(1 <= len(batch) <= 3)
    params = dict(FIELDS, ids=','.join(batch))
    if combined:
        # Combined GET /2/tweets OpenAPI 2.175: author_id is an expansion.
        del params['tweet.fields']
        params['post.fields'] = 'id,text,created_at,attachments,entities,note_post,withheld'
        params['expansions'] += ',author_id'
        params['user.fields'] = 'id,username,name,profile_image_url,protected,withheld'
    return dict(method='GET', path='/2/tweets', params=params)


class Ledger:
    """One private SQLite file, integer tenths of yen. Never automatically reset."""
    def __init__(self, work):
        work = work.resolve()
        require(work.is_dir() and not work.stat().st_mode & 0o077 and
                not any((p/'.git').exists() for p in (work, *work.parents)))
        self.db = sqlite3.connect(work/'offline.sqlite', isolation_level=None)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, month TEXT, state TEXT);
        CREATE TABLE IF NOT EXISTS stops(reason TEXT);
        CREATE TABLE IF NOT EXISTS withheld(id TEXT PRIMARY KEY);
        """)

    def reserve(self, ids, known=False):
        db = self.db
        month = datetime.now(timezone.utc).strftime('%Y-%m')
        db.execute('BEGIN IMMEDIATE')
        try:
            if known is not True:
                db.execute("INSERT INTO stops VALUES ('unknown')")
                db.commit()
                raise ValueError('Unknown cost')
            require(not db.execute("SELECT 1 FROM stops UNION SELECT 1 FROM jobs WHERE state='pending'").fetchone())
            n = db.execute('SELECT count(*) FROM jobs WHERE month=?', (month,)).fetchone()[0]
            require(1 <= len(ids) <= 3 and (n+len(ids))*9 <= 6500)
            for sid in ids:
                require(re.fullmatch('[1-9][0-9]{17,18}', sid) and not self.blocked(sid))
                db.execute("INSERT INTO jobs VALUES (?,?,'pending')", (sid, month))
            db.commit()
        except Exception:
            db.rollback()
            raise

    def finish(self, ok):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if ok is not True:
                self.db.execute("INSERT INTO stops VALUES ('failure')")
            self.db.execute("UPDATE jobs SET state=? WHERE state='pending'", ('done' if ok is True else 'failed',))

    def blocked(self, sid):
        return self.db.execute('SELECT 1 FROM withheld WHERE id=?', (sid,)).fetchone()

    def suppress(self, ids):
        self.db.executemany('INSERT OR IGNORE INTO withheld VALUES (?)', ((i,) for i in ids))


def normalize(batch, response, grants, saved, state, ledger, *, receive=None, measurement=False, verified_users=None):
    """Map one simulated GET /2/tweets response. Grants are independent local evidence."""
    require(not response.get('errors') and not response.get('meta', {}).get('next_token'))
    def index(rows, key):
        out = {r[key]: r for r in rows}
        require(len(out) == len(rows))
        return out
    posts = index(response['data'], 'id')
    require(not measurement or verified_users is not None)
    users = index(verified_users if verified_users is not None else response['includes']['users'], 'id')
    media = index(response.get('includes', {}).get('media', []), 'media_key')
    require(posts.keys() == batch.keys() and users.keys() == {p['author_id'] for p in posts.values()})
    require(media.keys() == {k for p in posts.values() for k in p.get('attachments', {}).get('media_keys', [])})
    out, files = [], {}
    for sid, row in batch.items():
        p = posts[sid]
        u = users[p['author_id']]
        grant = grants.get(sid, {})
        history = p['edit_history_tweet_ids']
        require(history and history[-1] == sid and u['username'].lower() == row['account'])
        require(isinstance(u['id'], str) and u['id'].isdecimal())
        require(isinstance(history, list) and all(isinstance(i,str) and i.isdecimal() for i in history))
        if len(history) > 1 or any(ledger.blocked(i) for i in history) or u.get('protected') is not False or u.get('withheld') or 'withheld' in p:
            ledger.suppress(history)
            continue
        stamp = datetime.fromisoformat(p['created_at'])
        require(stamp.tzinfo and stamp <= datetime.now(timezone.utc))
        record = dict(row, created=stamp.isoformat(), photos=[])
        if grant.get('fictional') is True:
            record['url'] = 'https://x.com/' + row['account']
            record['fictional'] = True
        out.append(record)
        keys = p.get('attachments', {}).get('media_keys', [])
        allowed = (grant.get('test_only') is True
                and grant.get('origin') in ('lookup', 'shop') and grant.get('split') is True
                and grant.get('current') is True and grant.get('display') is True)
        if not ((allowed or (measurement and receive is not None)) and grant.get('author_id') == u['id']
                and 0 < len(keys) <= (12 if measurement else 4) and len(set(keys)) == len(keys)):
            continue
        import replay_post as replay
        verified = []
        if not (isinstance(p.get('text'), str) and isinstance(u.get('name'), str)):
            continue
        try:
            for key in keys:
                photo = media[key]
                require(photo['type'] == 'photo' and re.fullmatch(r'3_[0-9]+', key))
                m = re.fullmatch(r'https://pbs\.twimg\.com/media/([A-Za-z0-9_-]+\.jpg)', photo['url'])
                require(m and grant['media'][key]['url'] == photo['url'])
                require(all(type(photo[k]) is int and photo[k] >= 128 for k in ('width', 'height'))
                        and photo['width'] * photo['height'] <= 16_000_000)
                path = receive(photo, m[1]) if receive else saved/m[1]
                require(not path.is_symlink() and path.stat().st_size <= LIMIT)
                digest, layout = replay.posters.analyse(path, state['cache'])
                raw = path.read_bytes()
                require(digest == replay.digest(raw) == grant['media'][key]['sha256'])
                require(layout['size'] == [photo['width'], photo['height']])
                verified.append((digest, raw, layout['size']))
        except (KeyError, ValueError, OSError, TypeError):
            if measurement:
                raise
            continue
        for digest, raw, size in verified:
            key = 'selected_' + digest
            state['images'][key] = digest
            files['assets/'+key+'.jpg'] = raw
            record['photos'].append(('/assets/'+key+'.jpg', *size))
        record.update(text=p['text'], author=u['name'], provenance='lookup' if measurement else grant['origin'])
    return out, files
