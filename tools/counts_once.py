"""One job, one process, one local exclusive journal. No resume."""
from datetime import timedelta
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import ssl
from urllib.parse import quote, urlencode

import recent_counts as rc
from recent_counts import GROUPS, MAIN, EXTRA, STAGES, TIMEOUT, check

LIMITS = (("A", 7, 35), ("B", 7, 70), ("C", 7, 105), ("D", 8, 145))


def timeout(*_):
    raise TimeoutError


def execute(p, plan_id, attempts, progress):
    token = os.environ.get("CARDRADAR_X_BEARER_TOKEN", "")
    check(token and token.isascii() and token.isprintable() and " " not in token, "TOKEN_FORMAT")
    w = p["utc"]
    start, deadline = rc.parse(w["t0"]), rc.parse(w["deadline"])

    def ready():
        check(start <= rc.now() < deadline - timedelta(seconds=TIMEOUT), "DEADLINE")

    check(not attempts and p["attempts"] == 29 and p["reserve_usd"] == 0.20
          and p["usd"] == 0.145 and tuple(p["stages"]) == tuple("ABCD"), "BUDGET")
    ready()
    directory = Path(os.environ["RUNNER_TEMP"]) / "cardradar-158-once"
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError:
        raise rc.Stop("ALREADY_STARTED") from None
    results = {}
    seen = set()
    with (directory / "attempts.jsonl").open("x") as log:
        for stage, maximum, mills in LIMITS:
            item = p["stages"][stage]
            check(item["attempts_max"] == maximum <= 8 and item["usd"] == maximum * 5 / 1000
                  and item["reserve_usd"] == .05 and len(item["queries"]) == maximum,
                  "STAGE_BUDGET")
            groups = {}
            for key, spec in item["queries"].items():
                ready()
                query = spec["query"]
                n = len(attempts) + 1
                check(query not in seen and len(groups) < maximum and n <= 29
                      and n * 5 <= mills <= 145, "DUPLICATE_OR_LIMIT")
                path = target(dict(query=query, start_time=w["start"], end_time=w["end"],
                                   granularity="day"))
                seen.add(query)
                attempts.append((stage, key))
                log.write(json.dumps([plan_id, n, stage, key, rc.stamp(rc.now())]) + "\n")
                log.flush()
                os.fsync(log.fileno())
                ready()
                previous = signal.signal(signal.SIGALRM, timeout)
                try:
                    signal.alarm(TIMEOUT)
                    payload = request(path, token, progress)
                finally:
                    signal.alarm(0)
                    signal.signal(signal.SIGALRM, previous)
                groups[key] = rc.validate(payload, w)
                check(start <= rc.now() < deadline, "DEADLINE")
            check(len(groups) == maximum and len(attempts) * 5 == mills, "STAGE_TOTAL")
            results[stage] = groups
            print(f"Stage {stage} validated. Attempts {len(attempts)}. Estimate USD {mills/1000:.3f}",
                  flush=True)
    return report(p, results)


def target(params):
    query = params["query"]
    check(0 < len(query) <= 512 and len(query.encode()) <= 500, "QUERY_LENGTH")
    path = "/2/tweets/counts/recent?" + urlencode(params, quote_via=quote)
    check(len("https://api.x.com" + path) < 16000, "URL_LENGTH")
    return path


def unique_fields(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "JSON_DUPLICATE")
    return obj


def request(path, token, progress):
    conn = http.client.HTTPSConnection("api.x.com", timeout=TIMEOUT)
    phase = "CONNECT"
    try:
        conn.connect()
        phase = "WRITE"
        progress["started"] += 1
        conn.request("GET", path, headers={"Authorization": "Bearer " + token})
        phase = "RESPONSE"
        response = conn.getresponse()
        progress["received"] += 1
        status = response.status
        check(type(status) is int and 100 <= status <= 599, "HTTP_INVALID")
        if status != 200:
            raise rc.Stop(f"HTTP_{status}")
        phase = "READ"
        left = response.getheader("x-rate-limit-remaining")
        if left is not None:
            check(isinstance(left, str) and re.fullmatch("[0-9]{1,10}", left), "RATE_HEADER")
            check(int(left) >= 29 - progress["started"], "RATE_LOW")
        expected = response.length
        body = response.read(65537)
        check(len(body) <= 65536, "BODY_SIZE")
        check(expected is None or len(body) == expected, "READ_TRUNCATED")
        try:
            return json.loads(body.decode("utf-8"), object_pairs_hook=unique_fields)
        except (ValueError, RecursionError):
            raise rc.Stop("JSON_INVALID") from None
    except socket.gaierror:
        raise rc.Stop("DNS") from None
    except ssl.SSLCertVerificationError:
        raise rc.Stop("TLS_CERT") from None
    except ssl.SSLError:
        raise rc.Stop("TLS") from None
    except TimeoutError:
        raise rc.Stop(phase + "_TIMEOUT") from None
    except (OSError, http.client.HTTPException):
        raise rc.Stop(phase + "_ERROR") from None
    finally:
        conn.close()


def percent(x, denominator):
    return round(100 * x / denominator, 4) if denominator else None


def summarize(groups, keys):
    daily = {day: sum(groups[k][day] for k in keys) for day in groups[keys[0]]}
    n = sum(len(GROUPS[k].split()) for k in keys)
    total = sum(daily.values())
    return dict(daily=daily, total=total, shops=n, per_shop_day=round(total * 24 / 167 / n, 5))


def report(p, results):
    output = dict(utc=p["utc"], jst=p["jst"], warning=rc.WARNING,
                  missing=[s for s, g in results.items() if not g])
    for s in "ABC":
        groups = results[s]
        if not groups:
            continue
        parts = {k: summarize(groups, [k]) for k in groups}
        for name, keys in (("old", MAIN[:4]), ("new", MAIN[4:]), ("all", MAIN)):
            parts[name] = summarize(groups, keys)
        total = parts["all"]["total"]
        for part in parts.values():
            part["share_pct"] = percent(part["total"], total)
        monthly = total * 720 / 167
        output[STAGES[s]] = dict(parts=parts, monthly_posts=round(monthly, 2),
                                 monthly_yen=round(542.8 + .9 * monthly, 2))
    if results["D"]:
        d = results["D"]
        major = {k: summarize(d, [k]) for k in EXTRA}
        major["unique"] = summarize(d, [k for k in EXTRA if k != "D2"])
        for row in major.values():
            row["W_pct"] = percent(row["total"], output["W"]["parts"]["all"]["total"]) if results["A"] else None
        output["major_W"] = major
    comparison = {}
    for key in (*MAIN, "old", "new", "all"):
        counts = {r: output[r]["parts"][key]["total"] for r in "WFI" if r in output}
        row = {}
        for r in "WF":
            if r in counts and "I" in counts:
                row[r + "_reduction_pct"] = percent(counts["I"] - counts[r], counts["I"])
        if "W" in counts and "F" in counts:
            row["F_minus_W"] = counts["F"] - counts["W"]
        comparison[key] = row
    output["comparison"] = comparison
    return output
