"""Offline replay of a complete X response into the existing CardRadar data list."""
from collections import defaultdict
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile

from cardradar_api_view import ID, convert, next_since_id


def _flatten(pages):
    if not pages or any(not isinstance(page, dict) or page.get('errors') for page in pages):
        raise ValueError('Every response page must be successful')
    tokens = []
    combined = {'data': [], 'includes': defaultdict(list)}
    for i, page in enumerate(pages):
        token = (page.get('meta') or {}).get('next_token')
        if i + 1 < len(pages):
            if not isinstance(token, str) or not token or token in tokens:
                raise ValueError('Missing or repeated pagination token')
            tokens.append(token)
        elif token:
            raise ValueError('Last page is incomplete')
        records = page.get('data', [])
        if not isinstance(records, list) or any(
            not isinstance(post, dict) or not isinstance(post.get('id'), str)
            or not ID.fullmatch(post['id']) for post in records
        ):
            raise ValueError('Invalid Post IDs')
        combined['data'].extend(records)
        for key in ('users', 'media'):
            combined['includes'][key].extend((page.get('includes') or {}).get(key, []))
    return combined


def _known_id(row):
    ident = row.get('status_id')
    key = str(ident) if isinstance(ident, (int, str)) and not isinstance(ident, bool) else ''
    return key if ID.fullmatch(key) else ''


def replay(snapshot, batches, stores, normalize, keep, **options):
    """Return a new snapshot, leaving inputs intact if one or more batches fail.

    snapshot = {rows: legacy data.json list, link_only: list, cursors: {search_group: id}}.
    Real HTTP requests, retention purges, and publishing are intentionally outside this helper.
    """
    merged_payloads = {group: _flatten(pages) for group, pages in batches.items()}
    result = deepcopy(snapshot)
    rows = result.setdefault('rows', [])
    links = result.setdefault('link_only', [])
    cursors = result.setdefault('cursors', {})
    archive_ids = {_known_id(row) for row in rows}
    link_ids = {_known_id(row) for row in links}
    added = dropped_duplicates = added_links = ignored = 0
    for group, payload in merged_payloads.items():
        cursor = cursors.get(group)
        if cursor is not None and (not isinstance(cursor, str) or not ID.fullmatch(cursor)):
            raise ValueError('Invalid saved cursor')
        posts = convert(payload, stores, normalize, keep, **options)
        ignored += posts.ignored
        for row in posts.image_posts:
            key = _known_id(row)
            if key in archive_ids:
                dropped_duplicates += 1
                continue
            rows.append(row)
            archive_ids.add(key)
            if key in link_ids:
                links[:] = [item for item in links if _known_id(item) != key]
                link_ids.remove(key)
            added += 1
        for row in posts.link_only:
            key = _known_id(row)
            if key in archive_ids or key in link_ids:
                dropped_duplicates += 1
                continue
            links.append(row)
            link_ids.add(key)
            added_links += 1
        cursors[group] = next_since_id(cursor, batches[group], persisted=True)
    return result, {'added_images': added, 'added_links': added_links,
                    'duplicate_posts': dropped_duplicates, 'ignored': ignored}


def save_snapshot(target, snapshot):
    """Atomically commit rows and cursors together; an interrupted write leaves the old file."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent,
                                         prefix='.' + target.name + '-', delete=False) as handle:
            temp = Path(handle.name)
            json.dump(snapshot, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
