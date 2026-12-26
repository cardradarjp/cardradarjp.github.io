"""Run with python tools/test_register_posters.py [saved-image-directory]."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import register_posters as app

SAVED = Path(sys.argv.pop(1)) if len(sys.argv) > 1 else None
ASSETS = Path("assets")


def batch(*names):
    return {"test": {"image_urls": ["https://pbs.twimg.com/media/" + k + ".jpg" for k in names]}}


class Registration(unittest.TestCase):
    def test_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "bad.jpg").write_bytes(b"broken")
            app.Image.new("RGB", (400, 565), "white").save(folder / "unknown.jpg")
            media = batch("bad", "missing", "unknown")
            state, _ = app.register(media, folder)
            self.assertTrue(state["images"]["bad"].startswith("error:"))
            self.assertEqual(state["images"]["missing"], "missing")
            self.assertEqual(state["cache"][state["images"]["unknown"]]["mode"], "unknown")
            self.assertNotIn("posterLayouts.set(", app.render((ASSETS / app.PILOT).read_text(), state))

    @unittest.skipUnless(SAVED, "requires local saved JPEGs")
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            app.build(ASSETS, SAVED, out)
            self.assertEqual((out / app.PILOT).read_bytes(), (ASSETS / app.PILOT).read_bytes())
            before = (out / "analysis.json").read_bytes()
            self.assertEqual(len(json.loads(before)["images"]), 41)
            with patch.object(app.poster_layouts, "detect", side_effect=AssertionError):
                app.build(ASSETS, SAVED, out)
            self.assertEqual(before, (out / "analysis.json").read_bytes())
            with patch.object(app.os, "replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    app.atomic(out / app.PILOT, "incomplete")
            self.assertEqual((out / app.PILOT).read_bytes(), (ASSETS / app.PILOT).read_bytes())

    @unittest.skipUnless(SAVED, "requires local saved JPEGs")
    def test_new_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first = folder / "first.jpg"
            first.write_bytes((SAVED / "HZ-_LqUW4AIJ8Kw.jpg").read_bytes())
            (folder / "second.jpg").write_bytes(first.read_bytes())
            media = batch("first", "second", "first")
            manifest = folder / "sample.json"
            manifest.write_bytes(json.dumps({"media": media}).encode())
            out = folder / "result"
            app.build(ASSETS, folder, out, manifest=manifest)
            state = json.loads((out / "analysis.json").read_bytes())
            self.assertEqual((len(state["images"]), len(state["cache"])), (2, 1))
            self.assertIn('["first", "second"]', (out / app.PILOT).read_text())
            self.assertIn('["first", "second"]', app.render((ASSETS / app.PILOT).read_text(), state))
            self.assertEqual(app.register(media, folder, state)[1], 0)
            self.assertEqual(app.register(media, folder, state, retry=True)[1], 1)
            self.assertEqual(app.register(media, folder, dict(state, version="old"))[1], 1)
            damaged = dict(state, checksum="invalid")
            self.assertEqual(app.register(media, folder, damaged)[1], 1)
            with patch.object(app.poster_layouts, "detect", return_value=("grid4x2", [])):
                self.assertEqual(app.register(media, folder)[0]["images"]["first"], "inconsistent")
            first.write_bytes(b"broken")
            broken, _ = app.register(media, folder, state)
            self.assertTrue(broken["images"]["first"].startswith("error:"))
            first.write_bytes((SAVED / "HZ9ZcquWgAAGM5y.jpg").read_bytes())
            repaired, fresh = app.register(media, folder, broken)
            self.assertEqual(fresh, 1)
            self.assertEqual(repaired["cache"][repaired["images"]["first"]]["mode"], "mixed")


if __name__ == "__main__":
    unittest.main()
