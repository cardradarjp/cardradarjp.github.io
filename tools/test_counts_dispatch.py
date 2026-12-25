"""Run directly. Fake event and HTTP, isolated environment, no sockets."""
from contextlib import redirect_stdout, redirect_stderr
from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import counts_dispatch as cli
import counts_once as once
import recent_counts as rc

SOURCE = (ROOT / ".github/workflows/recent-counts.yml").read_text()
FLOW = yaml.load(SOURCE, Loader=yaml.BaseLoader)
STEPS = FLOW["jobs"]["counts"]["steps"]
T = "2026-12-24T01:00:00Z"
TOKEN = "CARDRADAR_X_BEARER_TOKEN"
CANARY = "PRIVATE_TEST_ONLY"


def offline(event, args):
    if event.startswith("socket."):
        raise AssertionError("network blocked")


def fixture():
    end = rc.parse(T) - timedelta(minutes=1)
    a = end - 167 * rc.HOUR
    rows = []
    while a < end:
        b = min(end, a.replace(hour=0, minute=0) + 24 * rc.HOUR)
        rows.append(dict(start=rc.stamp(a), end=rc.stamp(b), tweet_count=1))
        a = b
    return dict(data=rows, meta=dict(total_post_count=len(rows)), private=CANARY)


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.tmp) / "event.json"
        self.log = Path(self.tmp) / "cardradar-158-once/attempts.jsonl"
        self.env = dict(PATH="/usr/bin:/bin", GITHUB_EVENT_NAME="workflow_dispatch",
                        GITHUB_REF="refs/heads/main", GITHUB_SHA="a"*40,
                        GITHUB_ACTOR="cardradarjp", GITHUB_RUN_ATTEMPT="1",
                        GITHUB_REPOSITORY="cardradarjp/cardradarjp.github.io",
                        GITHUB_EVENT_PATH=str(self.path), RUNNER_TEMP=self.tmp)
        self.enterContext(patch.object(cli.os, "environ", self.env))
        self.clock = self.enterContext(patch.object(rc, "now", return_value=rc.parse(T)))
        self.net = self.enterContext(patch.object(once.http.client, "HTTPSConnection"))
        self.conn = self.net.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.response.getheader.return_value = "99"
        self.response.read.return_value = json.dumps(fixture()).encode()
        dry = self.run_cli({}, send=False).splitlines()
        self.dry = json.loads(dry[0])
        self.ticket = dry[-1]
        self.live = dict(mode="live-approve-29", billing="checked-reserve-USD-0.20",
                         plan=self.ticket)
        self.net.assert_not_called()

    def run_cli(self, fields, send=True, status=0):
        self.path.write_text(json.dumps(dict(inputs=fields, sender=CANARY)))
        output = StringIO()
        argv = ["counts_dispatch.py"] + (["--send"] if send else [])
        with patch.object(sys, "argv", argv), redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(cli.main(), status, output.getvalue())
        self.assertNotIn(CANARY, output.getvalue())
        self.assertNotIn("from:", output.getvalue())
        return output.getvalue()

    def test_workflow(self):
        self.assertEqual(list(FLOW["on"]), ["workflow_dispatch"])
        self.assertEqual(FLOW["permissions"], {"contents": "read"})
        self.assertEqual(FLOW["concurrency"]["cancel-in-progress"], "false")
        self.assertEqual(list(FLOW["jobs"]), ["counts"])
        checkout, preflight, send = STEPS
        self.assertRegex(checkout["uses"], r"^actions/checkout@[a-f0-9]{40}$")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        self.assertEqual(SOURCE.count("secrets."), 1)
        self.assertEqual(send["env"], {TOKEN: "${{ secrets.CARDRADAR_X_BEARER_TOKEN }}"})
        self.assertIn("success() && inputs.mode == 'live-approve-29'", send["if"])
        self.assertIn("github.run_attempt == '1'", send["if"])
        self.assertEqual(send["run"], "python3 -ISB tools/counts_dispatch.py --send")
        self.assertNotIn("env", preflight)
        fields = FLOW["on"]["workflow_dispatch"]["inputs"]
        defaults = {k: v["default"] for k, v in fields.items() if "default" in v}
        self.assertEqual(defaults["mode"], "dry-run")
        self.run_cli(defaults, send=False)
        result = subprocess.run(["/bin/bash", "-c", preflight["run"]], cwd=ROOT,
                                env=self.env, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout.splitlines()[-3])["attempts"], 29)
        self.assertRegex(result.stdout.splitlines()[-1], r"^[0-9]{12}\.[a-f0-9]{40}\.[a-f0-9]{64}$")
        self.assertNotIn(CANARY, result.stdout + result.stderr)

    def test_hash_mismatch(self):
        import hashlib
        digest = hashlib.sha256((ROOT / "tools/counts_dispatch.py").read_bytes()).hexdigest()
        cmd = STEPS[1]["run"].replace(digest, "0"*64)
        result = subprocess.run(["/bin/bash", "-c", cmd], cwd=ROOT, env=self.env,
                                capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout.strip()), (1, "STOP HASH"))

    def test_check_only(self):
        fields = dict(mode="check-only", plan=self.ticket)
        self.assertEqual(self.run_cli(fields, send=False), "CHECK_OK\n")
        self.assertIn("NO_LIVE", self.run_cli(fields, status=1))
        self.assertIn("NO_LIVE", self.run_cli({}, status=1))
        self.assertIn("APPROVAL_OK", self.run_cli(self.live, send=False))
        self.net.assert_not_called()

    def test_diagnostics(self):
        minute, sha, pid = self.ticket.split(".")
        for change, code in [
            (dict(mode="live"), "MODE"), (dict(mode=True), "MODE_TYPE"),
            (dict(mode=" live"), "MODE_SPACE"), (dict(billing=True), "BILLING_TYPE"),
            (dict(billing="checked "), "BILLING_SPACE"), (dict(billing="unchecked"), "BILLING"),
            (dict(reserve=.2), "FIELDS"), (dict(plan=12), "PLAN_TYPE"),
            (dict(plan=""), "PLAN_EMPTY"), (dict(plan=" "+self.ticket), "PLAN_SPACE"),
            (dict(plan=self.ticket+"\n"), "PLAN_SPACE"),
            (dict(plan=self.ticket.replace(".", "。")), "PLAN_CHARS"),
            (dict(plan=self.ticket.replace(".", "-")), "SEPARATOR"),
            (dict(plan=self.ticket.replace(minute, "202613240000")), "T0"),
            (dict(plan=self.ticket.replace(sha, "b"*40)), "PLAN_SHA"),
            (dict(plan=self.ticket[:-1]), "ID_FORMAT"),
            (dict(plan=self.ticket.replace(pid, "0"*64)), "PLAN_ID"),
            (dict(plan=self.ticket.replace(minute, "202612240101")), "PLAN_ID"),
        ]:
            result = self.run_cli(self.live | change, send=False, status=1)
            self.assertEqual(result.split()[1], code)
            self.assertNotIn(pid, result)
        for k, (_, code) in cli.CONTEXT.items():
            with patch.dict(self.env, {k: CANARY}):
                self.assertIn("STOP "+code+" ", self.run_cli(self.live, send=False, status=1))
        with patch.object(cli.rc, "plan", side_effect=RuntimeError(CANARY)):
            self.assertIn("PREFLIGHT_UNKNOWN", self.run_cli(self.live, send=False, status=1))
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            self.assertIn("PAYLOAD", self.run_cli(self.live, send=False, status=1))
        for dt, code in [(-1, "EARLY"), (3220, "EXPIRED"), (3240, "EXPIRED")]:
            self.clock.return_value = rc.parse(T) + timedelta(seconds=dt)
            self.assertIn(code, self.run_cli(self.live, send=False, status=1))
        self.net.assert_not_called()

    def test_complete(self):
        self.run_cli(self.live, send=False)
        self.env[TOKEN] = CANARY
        queries = []

        def inspect(method, url, headers):
            self.assertEqual(headers["Authorization"], "Bearer " + CANARY)
            self.assertEqual((method, urlsplit(url).path), ("GET", "/2/tweets/counts/recent"))
            params = parse_qs(urlsplit(url).query)
            self.assertEqual(set(params), {"query", "start_time", "end_time", "granularity"})
            self.assertEqual(params["start_time"], ["2026-12-17T01:59:00Z"])
            self.assertEqual(params["end_time"], ["2026-12-24T00:59:00Z"])
            self.assertEqual(params["granularity"], ["day"])
            queries.append(params["query"][0])
            self.assertEqual(json.loads(self.log.read_text().splitlines()[-1])[1], len(queries))

        self.conn.request.side_effect = inspect
        lines = self.run_cli(self.live).splitlines()
        self.assertEqual([x.split()[-1] for x in lines[:4]], ["0.035","0.070","0.105","0.145"])
        report = json.loads(lines[-1])
        self.assertEqual(report["W"]["parts"]["all"]["total"], 56)
        self.assertEqual(report["major_W"]["unique"]["total"], 56)
        self.assertEqual(report["missing"], [])
        self.assertEqual(len(set(queries)), 29)
        self.assertNotIn(CANARY, self.log.read_text())
        self.net.assert_called_with("api.x.com", timeout=20)
        self.run_cli(self.live, status=1)
        self.assertEqual(self.net.call_count, 29)

    def test_reject(self):
        self.run_cli(self.live, status=1)
        self.env[TOKEN] = CANARY
        for k in self.live:
            self.run_cli(dict(self.live, **{k: ""}), status=1)
        for k in ("GITHUB_RUN_ATTEMPT", "GITHUB_ACTOR", "GITHUB_REF", "GITHUB_EVENT_NAME",
                  "GITHUB_REPOSITORY", "GITHUB_SHA", "RUNNER_DEBUG"):
            with patch.dict(self.env, {k: "1" if k == "RUNNER_DEBUG" else "b"*40}):
                self.run_cli(self.live, status=1)
        for dt in (-1, 3220, 3240):
            self.clock.return_value = rc.parse(T) + timedelta(seconds=dt)
            self.run_cli(self.live, status=1)
        self.net.assert_not_called()

    def test_stop_each_stage(self):
        self.env[TOKEN] = CANARY
        for n in (1, 8, 15, 22, 29):
            with tempfile.TemporaryDirectory() as tmp:
                self.env["RUNNER_TEMP"] = tmp
                self.net.reset_mock()
                self.response.read.side_effect = [json.dumps(fixture()).encode()]*(n-1) + [TimeoutError(CANARY)]
                self.run_cli(self.live, status=1)
                self.run_cli(self.live, status=1)
                self.assertEqual(self.net.call_count, n)

    def test_bad_response(self):
        self.env[TOKEN] = CANARY
        for status, left, data in [(302, "90", {}), (401, "90", {}), (429, "90", {}),
                                   (503, "90", {}), (200, "27", fixture()),
                                   (200, "99", dict(fixture(), errors=[CANARY])),
                                   (200, "99", dict(fixture(), meta={"next_token": CANARY})),
                                   (200, "99", dict(fixture(), meta={"total_post_count": 0})),
                                   (200, "99", dict(fixture(), data=[]))]:
            with tempfile.TemporaryDirectory() as tmp:
                self.env["RUNNER_TEMP"] = tmp
                self.net.reset_mock()
                self.response.status = status
                self.response.getheader.return_value = left
                self.response.read.return_value = json.dumps(data).encode()
                self.run_cli(self.live, status=1)
                self.assertEqual(self.net.call_count, 1)

    def test_late(self):
        self.env[TOKEN] = CANARY

        def late(size):
            self.clock.return_value += timedelta(minutes=54)
            return json.dumps(fixture()).encode()

        self.response.read.side_effect = late
        self.run_cli(self.live, status=1)
        self.assertEqual(self.net.call_count, 1)


if __name__ == "__main__":
    sys.addaudithook(offline)
    unittest.main()
