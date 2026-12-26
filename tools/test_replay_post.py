"""Run at repo root with python tools/test_replay_post.py SAVED."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import replay_post as app


def run(source):
    return app.stage(Path.cwd(), saved, work, source)


class Replay(unittest.TestCase):
    def test_transaction(self):
        first = run(a)
        self.assertEqual(run(a), first)
        current = work / "CURRENT"
        self.assertEqual(current.read_text(), first.name)
        # A different saved post replaces the same mock identity.
        second = run(b)
        self.assertNotEqual(first, second)
        self.assertEqual(app.stage(Path.cwd(), saved, work, rollback=first.name), first)
        with self.assertRaises(ValueError):
            app.stage(Path.cwd(), work, work.parent / "incomplete", a)
        with patch.object(app.posters, "atomic", side_effect=OSError):
            with self.assertRaises(OSError):
                run(b)
        self.assertEqual(current.read_text(), first.name)
        (work / "analysis.json").write_text("invalid")
        self.assertEqual(run(a), first)
        restored = work.parent / "restored"
        restored.mkdir(mode=0o700)
        (restored / "analysis.json").write_bytes((work / "analysis.json").read_bytes())
        with patch.object(app.posters.poster_layouts, "detect", side_effect=AssertionError):
            self.assertEqual(app.stage(Path.cwd(), saved, restored, a).name, first.name)
        with ProcessPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(run, [a, b])), [first, second])
        self.assertIn(app.verify(work, current.read_text()), [first, second])
        (second / app.PAGE).write_bytes(b"interrupted")
        run(a)
        with self.assertRaises(ValueError):
            app.stage(Path.cwd(), saved, work, rollback=second.name)
        self.assertEqual(current.read_text(), first.name)

    def test_fallback(self):
        samples = work.parent / "samples"
        samples.mkdir()
        old = app.stage(Path.cwd(), saved, work, a, samples=samples)
        record = json.loads((old / "record.json").read_text())
        self.assertTrue(all(x["reason"] == "missing" for x in record["attachments"]))
        for item in record["attachments"]:
            f = item["filename"] + ".jpg"
            (samples / f).write_bytes((saved / f).read_bytes())
        (samples / f).write_bytes(b"invalid")
        failed = app.stage(Path.cwd(), saved, work, a, samples=samples)
        self.assertFalse(list((failed / "assets").glob("*.jpg")))
        self.assertIn("unverified_bytes", (failed / "record.json").read_text())
        (samples / f).write_bytes((saved / f).read_bytes())
        self.assertEqual(app.stage(Path.cwd(), saved, work, a, samples=samples), run(a))


if __name__ == "__main__":
    saved = Path(sys.argv.pop(1))
    data = app.parse((Path("assets") / app.posters.AREA).read_text())[1]
    a, b = [key.split("_")[-1] for key in data["media"]][:2]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        unittest.main()
