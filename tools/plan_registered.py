"""Offline only. No workflow, environment, credential or transport entry point.

Inputs must be owner-reviewed policy and verified private state, never Issue
parameters. The caller must reconcile prior usage (including first-run slots),
claims and unfinished reservations before setting ready. No budget defaults.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from lookup_once import fingerprint, validate_user
from selected_lookup import lookup_plan, require, select


def prefix(rows):
    # Rendered oEmbed HTML is not registration identity.
    return fingerprint([[r[k] for k in ('statusId','url','account','store','category')] for r in rows])


def plan(rows, state, cache, *, policy=None, now=None):
    require(policy and policy['enabled'] is True and state['ready'] is True)
    require(state['policy'] == fingerprint(policy) and state['cache'] == fingerprint(cache))
    require(now is None or now.tzinfo is not None)
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    month = now.strftime('%Y%m')
    end = min(datetime.fromisoformat(policy['until']), now + timedelta(minutes=10))
    require(datetime.fromisoformat(policy['start']) <= now < end)
    require(state['month'] == month == end.strftime('%Y%m'))
    cursor = state['cursor']
    require(type(cursor) is int and 0 <= cursor <= len(rows))
    require(prefix(rows[:cursor]) == state['prefix'])
    if len(rows) == cursor:
        return None
    tail = rows[cursor:cursor+3]
    batch = select(tail, before=rows[:cursor])
    require(len(batch) == len(tail))
    users = cache['users']
    authors, refresh = {}, set()
    for sid, row in batch.items():
        h = row['account']
        expected = policy['targets'][h]
        require(row['slug'] == expected['slug'] and row['brand'] != 'dragonstar')
        require(sid not in state['blocked'] and h not in state['blocked'])
        u = users[h]
        validate_user(h, row['slug'], u)
        require(u['id'] == expected['id'])
        checked = datetime.fromisoformat(u['checked_at'])
        require(checked <= now)
        if checked + timedelta(seconds=u['ttl_seconds']) <= end:
            refresh.add(h)
        authors[sid] = u['id']
    # Never combine User refresh with a Post charge. Resume the same cursor
    # only after a verified refresh of those handles with unchanged numeric IDs.
    if refresh:
        require(policy['refresh'] is True)
        stage, n, m = 'users', 0, len(refresh)
        params = dict(usernames=','.join(sorted(refresh)))
        params['user.fields'] = 'username,name,profile_image_url,protected,withheld'
        request = dict(method='GET', path='/2/users/by', params=params)
    else:
        stage, n, m = 'posts', len(batch), 0
        request = lookup_plan(batch)
        require('user.fields' not in request['params'] and
                'author_id' not in request['params']['expansions'].split(','))
    charge = dict(posts=n, users=m, tenths_yen=9*n+18*m)
    totals = {}
    for key, amount in charge.items():
        used, cap = state['used'][key], policy['monthly'][key]
        require(type(used) is int and type(cap) is int and 0 <= used <= cap-amount)
        totals[key] = used+amount
    slot = state['slot']
    require(type(slot) is int and slot >= 0)
    generation = fingerprint([state['policy'], state['cache'], state['prefix'],
                              stage, authors, month, slot, prefix(tail)])[:32]
    claims = ['claims/'+sha256(sid.encode()).hexdigest()+'.json' for sid in sorted(batch)] if n else []
    return dict(stage=stage, generation=generation, month=month, slot=slot,
                expires=end.isoformat(), budget=charge, totals=totals,
                cursor=cursor+n, prefix=prefix(rows[:cursor+n]), authors=authors,
                request=request, claims=claims, source=cache['run'], cache_hash=state['cache'])


def reserve(candidate, create_only, now):
    """For a private If-None-Match:* adapter. No retry, skip or rollback.
    Only a verified completion marker may advance the durable cursor/slot.
    """
    require(now.tzinfo is not None)
    now = now.astimezone(timezone.utc)
    require(now < datetime.fromisoformat(candidate['expires']))
    require(candidate['month'] == now.strftime('%Y%m'))
    key = 'budget/{month}/{slot}.json'.format(**candidate)
    item = dict(candidate['budget'], generation=candidate['generation'],
                month=candidate['month'], slot=candidate['slot'], plan=fingerprint(candidate))
    require(create_only(key, item) is True)
    for claim in candidate['claims']:
        require(create_only(claim, item['plan']) is True)
    return item


def complete(candidate, state, verified, create_only):
    """After full response validation + private commit only. Never mark a partial batch done."""
    require(verified['run'] == candidate['generation'] and state['ready'] is True)
    require(state['month'] == candidate['month'] and state['slot'] == candidate['slot'])
    require(state['cache'] == candidate['cache_hash'])
    progress = dict(slot=state['slot']+1, used=candidate['totals'], cache=state['cache'],
                    prefix=candidate['prefix'], cursor=candidate['cursor'])
    if candidate['stage'] == 'posts':
        records = verified['receipt']['records']
        require(len(records) == candidate['budget']['posts'])
        require({row['id']:row['author_id'] for row in records} == candidate['authors'])
    else:
        require(candidate['stage'] == 'users')
        progress['cache'] = fingerprint(verified)
    marker = dict(month=state['month'], slot=state['slot'], verified=True,
                  plan=fingerprint(candidate), result=fingerprint(verified), progress=progress)
    require(create_only('budget/{month}/{slot}.done'.format(**state), marker) is True)
    return dict(state, **progress)
