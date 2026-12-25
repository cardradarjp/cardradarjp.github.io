"""Offline registration handoff. No HTTP client, token, workflow or deployment."""
import argparse
import fcntl
import json
from pathlib import Path
import tempfile
from urllib.parse import urlencode

from selected_lookup import Ledger, LIMIT, ROOT, lookup_plan, normalize, replay, require, select
from selected_preview import P, compile_files, stage


def fingerprint(rows):
    return replay.digest(json.dumps(rows, sort_keys=True).encode())


def initialize(work, before):
    require(isinstance(before, list) and not any(work.iterdir()))
    ledger = Ledger(work)
    ledger.db.execute('CREATE TABLE snapshot(source TEXT, generation TEXT, records TEXT)')
    ledger.db.execute("INSERT INTO snapshot VALUES (?, '', '[]')", (fingerprint(before),))


class SavedTransport:
    """Only saved responses. The API and media channels are deliberately separate."""
    def __init__(self, mock, saved):
        self.mock, self.saved = mock, saved
        self.calls = self.images = self.total = 0

    def lookup(self, plan):
        require(self.calls == 0 and plan['method'] == 'GET' and plan['path'] == '/2/tweets')
        self.calls += 1
        self.target = 'https://api.x.com' + plan['path'] + '?' + urlencode(plan['params'])
        require(self.mock['status'] == 200 and not self.mock.get('redirect'))
        return self.mock['response']

    def receive(self, photo, name, tmp):
        target = tmp/name
        if target.exists():
            return target
        # normalize validates the exact CDN host, path, dimensions and grant first.
        require(self.calls == 1 and self.images < 12)
        self.images += 1
        headers = self.mock.get('image_status', {}).get(photo['media_key'], [200, 'image/jpeg'])
        if headers != [200, 'image/jpeg']:
            raise RuntimeError('Media stopped')
        source = self.saved/name
        if source.is_symlink() or not source.is_file():
            raise RuntimeError('Missing saved input')
        try:
            with source.open('rb') as src, target.open('xb') as dst:
                while chunk := src.read(65536):
                    self.total += len(chunk)
                    if dst.tell()+len(chunk) > LIMIT or self.total > 12*LIMIT:
                        raise RuntimeError('Transfer stopped')
                    dst.write(chunk)
        except OSError:
            raise RuntimeError('Media stopped') from None
        return target


def restore(folder, old, ledger, state, files, grants):
    """Rebuild prior overlays only from verified bytes and re-attested grants."""
    rows = []
    for row in old:
        sid = row['id']
        if ledger.blocked(sid):
            continue
        grant = grants.get(sid, {})
        if row['photos'] and (grant.get('current') is not True or
                              row.get('proof') != fingerprint(grant)):
            row = {k: v for k, v in row.items() if k not in ('text', 'author', 'proof')}
            row['photos'] = []
        for url, w, h in row['photos']:
            path = folder/url.lstrip('/')
            require(path.resolve().is_relative_to(folder.resolve()))
            digest, layout = P.analyse(path, state['cache'])
            require(digest and url == '/assets/selected_'+digest+'.jpg' and layout['size'] == [w,h])
            state['images'][path.stem] = digest
            files[url[1:]] = path.read_bytes()
        rows.append(row)
    return rows


def process(work, saved, before, after, mock, transport):
    require((work/'offline.sqlite').is_file())
    ledger = Ledger(work)
    with (work/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        [(source, generation, records)] = ledger.db.execute('SELECT * FROM snapshot')
        require(source == fingerprint(before) and isinstance(after, list) and after[:len(before)] == before)
        current = work/'CURRENT'
        require((current.read_text() if current.exists() else '') == generation)
        previous = replay.verify(work, generation) if generation else None
        delta = after[len(before):]
        require(1 <= len(delta) <= 3)
        batch = select(delta, before=before)
        require(set(batch) == {r['statusId'] for r in delta} == set(mock['selected_ids']))
        require(mock['simulated_permissions'] is True)
        data = replay.parse((ROOT/'assets'/P.AREA).read_text())[1]
        state, _ = P.register(data['media'], saved)
        require(len(state['images']) == 41 and P.render((ROOT/'assets'/P.PILOT).read_text(), state)
                == (ROOT/'assets'/P.PILOT).read_text())
        plan = lookup_plan(batch)
        ledger.reserve(batch, mock.get('simulated_cost_known'))
        try:
            response = transport.lookup(plan)
            with tempfile.TemporaryDirectory(dir=work) as tmp:
                rows, files = normalize(batch, response, mock['grants'], saved, state, ledger,
                                        receive=lambda photo, name: transport.receive(photo, name, Path(tmp)))
            for row in rows:
                if row['photos']:
                    row['proof'] = fingerprint(mock['grants'][row['id']])
            rows = restore(previous, json.loads(records), ledger, state, files, mock['grants']) + rows
            withheld = [i for i, in ledger.db.execute('SELECT id FROM withheld')]
            compile_files(rows, state, files, withheld)
            folder = stage(work, files)
            # A crash before completion leaves pending jobs or a pointer mismatch.
            # Never resume by issuing another request.
            ledger.db.execute('UPDATE snapshot SET source=?, generation=?, records=?',
                              (fingerprint(after), folder.name, json.dumps(rows)))
            ledger.finish(True)
            return folder
        except Exception:
            ledger.finish(False)
            raise


def verified_release(work, snapshot):
    """Only a fully settled, matched generation may be handed to private staging."""
    require((work/'offline.sqlite').is_file())
    ledger = Ledger(work)
    with (work/'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        [(source, generation, records)] = ledger.db.execute('SELECT * FROM snapshot')
        require(generation and fingerprint(snapshot) == source)
        require((work/'CURRENT').read_text() == generation)
        require(not ledger.db.execute("SELECT 1 FROM stops UNION SELECT 1 FROM jobs WHERE state!='done'").fetchone())
        require(not any(ledger.blocked(row['id']) for row in json.loads(records)))
        return replay.verify(work, generation)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('work', type=Path)
    cli.add_argument('before', type=Path)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument('--verify', action='store_true')
    action.add_argument('--init', action='store_true')
    action.add_argument('--simulate', nargs=3, metavar=('AFTER','MOCK','SAVED'), type=Path)
    args = cli.parse_args()
    before = json.loads(args.before.read_text())
    if args.verify:
        print('OFFLINE VERIFIED', verified_release(args.work, before).name)
        return
    if args.init:
        initialize(args.work, before)
        return
    after, mock, saved = args.simulate
    request = json.loads(mock.read_text())
    transport = SavedTransport(request, saved)
    folder = process(args.work, saved, before, json.loads(after.read_text()), request, transport)
    print('OFFLINE', folder.name, transport.calls, transport.images, transport.total)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        raise SystemExit('STOP. Preserve registration and private state. No retry.') from None
