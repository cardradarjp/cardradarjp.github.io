"""Offline invariants for the generated display-only shop directory."""
import ast
import json
from pathlib import Path
import unittest

from cardradar_x_counts import source_accounts

ROOT = Path(__file__).resolve().parents[1]


class WaitingShops(unittest.TestCase):
    def test_directory(self):
        tree = ast.parse((ROOT / "test.py").read_text(encoding="utf-8"))
        rows, = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "WAITING_SHOPS" for t in n.targets)]
        area = (ROOT / "osaka-nihonbashi.html").read_text(encoding="utf-8")
        accounts = {account.lower(): name for _, name, account in rows}
        self.assertEqual(len(accounts), len(rows))
        self.assertTrue(set(accounts).isdisjoint(source_accounts()))
        self.assertEqual(len(set(name for _, name, _ in rows)), len(rows))
        script = (ROOT / "assets/waiting-shops.js").read_text(encoding="utf-8")
        self.assertEqual(json.loads(script.split(" = ", 1)[1].strip().removesuffix(";")), accounts)
        for slug, name, account in rows:
            with self.subTest(shop=slug):
                self.assertRegex(slug, r"^[a-z0-9-]+$")
                self.assertRegex(account, r"^[a-zA-Z0-9_]{1,15}$")
                link = f"stores/{slug}.html"
                page = (ROOT / link).read_text(encoding="utf-8")
                self.assertEqual(area.count(f'href="{link}"'), 2)
                self.assertEqual(area.count(f'data-manual-account="{account}"'), 1)
                self.assertIn(f'href="https://x.com/{account}"', page)
                self.assertIn("取得待ち", page)
                self.assertIn(name, page)
        self.assertEqual(area.count('src="assets/manual-posts-integration.js?'), 1)
        for entry in ["manual-posts.html", "manual-batch.html"]:
            self.assertIn("assets/waiting-shops.js?", (ROOT / entry).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
