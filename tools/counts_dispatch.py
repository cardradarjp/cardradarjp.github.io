"""Single manual dispatch. No network or X credential in preflight."""
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recent_counts as rc

CONFIRM = "ONCE-ABCD-29"


def gate(env, sending):
    rc.check(env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
             and env["GITHUB_REPOSITORY"] == "cardradarjp/cardradarjp.github.io"
             and env["GITHUB_ACTOR"] == "cardradarjp"
             and env["GITHUB_REF"] == "refs/heads/main"
             and env["GITHUB_RUN_ATTEMPT"] == "1"
             and env.get("RUNNER_DEBUG") != "1", "dispatch")
    fields = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_bytes())["inputs"]
    rc.check(isinstance(fields, dict) and set(fields) <= {
        "mode", "t0", "plan_id", "reserve", "billing", "confirm"}, "fields")
    rc.check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00Z",
                          fields["t0"]), "minute")
    t = rc.parse(fields["t0"])
    p = rc.plan(t)
    sha = env["GITHUB_SHA"]
    rc.check(re.fullmatch("[a-f0-9]{40}", sha), "ref")
    raw = json.dumps([CONFIRM, sha, p], sort_keys=True).encode()
    plan_id = hashlib.sha256(raw).hexdigest()
    mode = fields.get("mode", "dry-run")
    supplied = (fields.get("plan_id", ""), fields.get("reserve", "0"),
                fields.get("billing", "unchecked"), fields.get("confirm", ""))
    if mode == "dry-run":
        rc.check(not sending and supplied == ("", "0", "unchecked", ""), "dry")
    else:
        rc.check(mode == "live" and supplied == (plan_id, "0.20", "checked", CONFIRM), "approval")
        rc.check(t <= rc.now() < rc.parse(p["utc"]["deadline"]) - timedelta(seconds=20), "time")
    return p, plan_id


def main():
    attempts = []
    try:
        rc.check(sys.argv[1:] in ([], ["--send"]), "args")
        sending = bool(sys.argv[1:])
        p, plan_id = gate(os.environ, sending)
        if not sending:
            print(json.dumps(dict(plan_id=plan_id, utc=p["utc"], attempts=29,
                                  estimate_usd=0.145, reserve_usd=0.20)))
            return 0
        import counts_once
        result = counts_once.execute(p, plan_id, attempts)
        print(json.dumps(result, separators=(",", ":")))
        return 0
    except Exception:
        print("STOP. No retry. Reserved attempts:", len(attempts))
        return 1


if __name__ == "__main__":
    sys.exit(main())
