"""Dispatch preflight. Public plan only, never echo event or environment."""
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recent_counts as rc

LIVE = "live-approve-29"
BILLING = "checked-reserve-USD-0.20"
CONTEXT = {
    "GITHUB_EVENT_NAME": ("workflow_dispatch", "EVENT"),
    "GITHUB_REPOSITORY": ("cardradarjp/cardradarjp.github.io", "REPO"),
    "GITHUB_ACTOR": ("cardradarjp", "ACTOR"),
    "GITHUB_REF": ("refs/heads/main", "REF"),
    "GITHUB_RUN_ATTEMPT": ("1", "RERUN"),
}


class Rejected(Exception):
    """Only literal codes from this module may be emitted."""


def require(ok, code):
    if not ok:
        raise Rejected(code)


def field(data, name, fallback, label):
    value = data.get(name, fallback)
    require(type(value) is str, label + "_TYPE")
    require(value.strip() == value, label + "_SPACE")
    return value


def gate(env, sending):
    for name, (expected, code) in CONTEXT.items():
        require(env.get(name) == expected, code)
    require(env.get("RUNNER_DEBUG") != "1", "DEBUG")
    sha = env.get("GITHUB_SHA", "")
    require(re.fullmatch("[a-f0-9]{40}", sha), "SHA")
    try:
        event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_bytes())
        fields = event["inputs"]
    except (OSError, KeyError, TypeError, ValueError):
        raise Rejected("PAYLOAD") from None
    require(type(fields) is dict, "PAYLOAD")
    require(set(fields) <= {"mode", "plan", "billing"}, "FIELDS")
    mode = field(fields, "mode", "dry-run", "MODE")
    require(mode in ("dry-run", "check-only", LIVE), "MODE")
    require(not sending or mode == LIVE, "NO_LIVE")
    ticket = field(fields, "plan", "", "PLAN")
    billing = field(fields, "billing", "unchecked", "BILLING")
    require(billing == (BILLING if mode == LIVE else "unchecked"), "BILLING")

    if mode == "dry-run":
        require(not ticket, "DRY_PLAN")
        t = rc.now().replace(second=0, microsecond=0)
    else:
        require(ticket, "PLAN_EMPTY")
        require(ticket.isascii() and not re.search(r"\s", ticket), "PLAN_CHARS")
        require(ticket.count(".") == 2, "SEPARATOR")
        minute, approved_sha, approved_id = ticket.split(".")
        require(re.fullmatch(r"[0-9]{12}", minute), "T0")
        try:
            t = rc.parse(f"{minute[:4]}-{minute[4:6]}-{minute[6:8]}T"
                         f"{minute[8:10]}:{minute[10:]}:00Z")
        except (ValueError, rc.Stop):
            raise Rejected("T0") from None
        require(approved_sha == sha, "PLAN_SHA")
        require(re.fullmatch("[a-f0-9]{64}", approved_id), "ID_FORMAT")

    p = rc.plan(t)
    require(p["attempts"] == 29 and p["usd"] == .145 and p["reserve_usd"] == .20,
            "BUDGET")
    raw = json.dumps([LIVE, BILLING, sha, p], sort_keys=True).encode()
    plan_id = hashlib.sha256(raw).hexdigest()
    if mode != "dry-run":
        require(plan_id == approved_id, "PLAN_ID")
        now = rc.now()
        require(t <= now, "EARLY")
        require(now < rc.parse(p["utc"]["deadline"]) - timedelta(seconds=rc.TIMEOUT),
                "EXPIRED")
    return mode, p, plan_id


SEND_CODES = frozenset("""
TOKEN_FORMAT DEADLINE BUDGET STAGE_BUDGET DUPLICATE_OR_LIMIT STAGE_TOTAL ALREADY_STARTED
QUERY_LENGTH URL_LENGTH DNS TLS_CERT TLS HTTP_INVALID RATE_HEADER RATE_LOW BODY_SIZE READ_TRUNCATED
CONNECT_ERROR WRITE_ERROR RESPONSE_ERROR READ_ERROR
CONNECT_TIMEOUT WRITE_TIMEOUT RESPONSE_TIMEOUT READ_TIMEOUT
JSON_DUPLICATE JSON_INVALID SCHEMA_ROOT SCHEMA_META SCHEMA_DATA SCHEMA_ROW SCHEMA_COUNT
COUNT_TYPE COUNT_CONFLICT API_ERRORS PAGING DAY_COUNT DAY_TIME DAY_GAP DAY_BOUNDARY DAY_COVERAGE DAY_SUM
""".split())


def main():
    attempts = []
    progress = dict(started=0, received=0)
    phase = "PREFLIGHT_UNKNOWN"
    try:
        require(sys.argv[1:] in ([], ["--send"]), "ARGS")
        sending = bool(sys.argv[1:])
        mode, p, plan_id = gate(os.environ, sending)
        if not sending:
            if mode == "dry-run":
                minute = rc.parse(p["utc"]["t0"]).strftime("%Y%m%d%H%M")
                print(json.dumps(dict(plan_id=plan_id, utc=p["utc"], attempts=29,
                                      estimate_usd=0.145, reserve_usd=0.20)))
                print("COPY_PLAN")
                print(f"{minute}.{os.environ['GITHUB_SHA']}.{plan_id}")
            else:
                print("CHECK_OK" if mode == "check-only" else "APPROVAL_OK")
            return 0
        phase = "SEND_UNKNOWN"
        import counts_once
        try:
            result = counts_once.execute(p, plan_id, attempts, progress)
        except rc.Stop as exc:
            code = exc.args[0] if exc.args else None
            if type(code) is str and (code in SEND_CODES or re.fullmatch(r"HTTP_[1-5][0-9]{2}", code)):
                raise Rejected(code) from None
            raise
        except TimeoutError:
            raise Rejected("TIMEOUT") from None
        except OSError:
            raise Rejected("LOCAL_IO") from None
        print(json.dumps(result, separators=(",", ":")))
        return 0
    except Rejected as exc:
        phase = exc.args[0]
    except Exception:
        pass
    print("STOP", phase, "No retry. Reserved attempts:", len(attempts),
          "Request starts:", progress["started"], "Responses:", progress["received"])
    return 1


if __name__ == "__main__":
    sys.exit(main())
