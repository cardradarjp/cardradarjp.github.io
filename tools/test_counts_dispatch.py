"""Run directly. Fake event and HTTP, isolated environment, no sockets."""
from contextlib import redirect_stdout, redirect_stderr
from datetime import timedelta
from io import StringIO, BytesIO
from http.client import HTTPSConnection
import socket
import ssl
from unittest.mock import MagicMock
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
        self.response.length = None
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

    def stopped(self, code, started=1, received=1):
        self.env[TOKEN] = CANARY
        with tempfile.TemporaryDirectory() as tmp:
            self.env["RUNNER_TEMP"] = tmp
            self.net.reset_mock()
            output = self.run_cli(self.live, status=1)
            self.assertEqual(output.strip(),
                             f"STOP {code} No retry. Reserved attempts: 1 "
                             f"Request starts: {started} Responses: {received}")
            self.assertEqual(self.net.call_count, 1)
            self.assertIn("ALREADY_STARTED", self.run_cli(self.live, status=1))
            self.assertEqual(self.net.call_count, 1)

    def test_transport(self):
        for method, exc, code, started, received in [
                (self.conn.connect, socket.gaierror, "DNS", 0, 0),
                (self.conn.connect, ssl.SSLCertVerificationError, "TLS_CERT", 0, 0),
                (self.conn.connect, ssl.SSLError, "TLS", 0, 0),
                (self.conn.connect, ConnectionRefusedError, "CONNECT_ERROR", 0, 0),
                (self.conn.connect, TimeoutError, "CONNECT_TIMEOUT", 0, 0),
                (self.conn.request, BrokenPipeError, "WRITE_ERROR", 1, 0),
                (self.conn.request, TimeoutError, "WRITE_TIMEOUT", 1, 0),
                (self.conn.getresponse, OSError, "RESPONSE_ERROR", 1, 0),
                (self.conn.getresponse, TimeoutError, "RESPONSE_TIMEOUT", 1, 0),
                (self.response.read, OSError, "READ_ERROR", 1, 1),
                (self.response.read, TimeoutError, "READ_TIMEOUT", 1, 1),
                (self.response.read, RuntimeError, "SEND_UNKNOWN", 1, 1),
                (self.response.read, rc.Stop, "SEND_UNKNOWN", 1, 1)]:
            with self.subTest(code=code):
                method.side_effect = exc(CANARY)
                self.stopped(code, started, received)
                method.side_effect = None

    def test_status_and_rate(self):
        for status in (301, 400, 401, 402, 403, 404, 414, 429, 431, 500, 503):
            self.response.status = status
            self.stopped(f"HTTP_{status}")
            self.response.read.assert_not_called()
        self.response.status = 200
        for header, code in [(CANARY, "RATE_HEADER"), ("27", "RATE_LOW")]:
            self.response.getheader.return_value = header
            self.stopped(code)

    def test_truncated(self):
        self.response.length = len(self.response.read.return_value) + 1
        self.stopped("READ_TRUNCATED")

    def test_schema(self):
        for body, code in [(b"x"*65537, "BODY_SIZE"), (b"{", "JSON_INVALID"),
                           (b'{"data":1,"data":2}', "JSON_DUPLICATE")]:
            self.response.read.return_value = body
            self.stopped(code)
        for payload, code in [
                ([], "SCHEMA_ROOT"), ({"errors": [CANARY]}, "API_ERRORS"),
                ({"meta": {"next_token": CANARY}}, "PAGING"),
                ({}, "SCHEMA_META"), ({"meta": {}}, "SCHEMA_COUNT"),
                (dict(fixture(), data=None), "SCHEMA_DATA"),
                (dict(fixture(), data=[]), "DAY_COUNT"),
                (dict(fixture(), data=[None]*8), "SCHEMA_ROW"),
                (dict(fixture(), data=fixture()["data"][:-1]), "DAY_COVERAGE"),
                (dict(fixture(), meta={"total_tweet_count": True}), "COUNT_TYPE"),
                (dict(fixture(), meta={"total_post_count": 0}), "DAY_SUM"),
                (dict(fixture(), meta={"total_post_count": 8, "total_tweet_count": 9}),
                 "COUNT_CONFLICT")]:
            self.response.read.return_value = json.dumps(payload).encode()
            self.stopped(code)
        for change, code in [({"start": CANARY}, "DAY_TIME"),
                             ({"end": "2026-12-17T02:00:00Z"}, "DAY_BOUNDARY"),
                             ({"start": "2026-12-17T02:01:00Z"}, "DAY_GAP"),
                             ({"tweet_count": -1}, "COUNT_TYPE"),
                             ({"post_count": 2}, "COUNT_CONFLICT")]:
            x = fixture()
            x["data"][0].update(change)
            self.response.read.return_value = json.dumps(x).encode()
            self.stopped(code)

    def test_wire(self):
        # Keep the stdlib HTTP writer/parser. Replace only the connected socket.
        self.env[TOKEN] = CANARY
        queries = []
        for family in ("tweet", "post"):
            data = fixture()
            for row in data["data"]:
                row[family + "_count"] = row.pop("tweet_count")
                for key in ("start", "end"):
                    row[key] = row[key].replace("Z", ".000Z")
            data["meta"] = {"total_" + family + "_count": len(data["data"])}
            data["data"].reverse()
            body = json.dumps(data).encode()
            response = (b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n"
                        b"x-rate-limit-remaining: 100\r\n\r\n" % len(body)) + body

            def connect(conn):
                sock = MagicMock()
                sock.makefile.return_value = BytesIO(response)
                sock.sendall.side_effect = queries.append
                conn.sock = sock

            with tempfile.TemporaryDirectory() as tmp, patch.object(
                    once.http.client, "HTTPSConnection", HTTPSConnection), patch.object(
                        HTTPSConnection, "connect", connect):
                self.env["RUNNER_TEMP"] = tmp
                self.assertIn("Stage D validated", self.run_cli(self.live))
        self.assertEqual(len(queries), 58)
        self.assertEqual(len(set(queries)), 29)
        expected = [q["query"] for s in rc.plan(rc.parse(T))["stages"].values()
                    for q in s["queries"].values()]
        for raw, query in zip(queries, expected*2):
            self.assertIn(b"Host: api.x.com\r\n", raw)
            self.assertIn(b"Authorization: Bearer " + CANARY.encode() + b"\r\n", raw)
            path = raw.split(b" ")[1].decode()
            self.assertNotIn("+", path)
            self.assertIn("%20", path)
            self.assertEqual(parse_qs(urlsplit(path).query)["query"], [query])

    def test_send_budget(self):
        self.env[TOKEN] = CANARY
        with patch.object(once, "LIMITS", (("A", 8, 35),)):
            self.assertIn("STAGE_BUDGET", self.run_cli(self.live, status=1))
        self.net.assert_not_called()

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
