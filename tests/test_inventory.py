"""Exercise the inventory using only temporary, synthetic projects."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from skills.shipready.scripts import inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Temporary directory aliases on macOS can themselves be symlinks.
        self.root = Path(tmp.name).resolve() / "project"
        self.root.mkdir()

    def test_collects_unique_sorted_categories_in_nested_projects(self):
        for name in [
            "web/next.config.mjs", "web/package.json", "web/api/auth/route.ts",
            "server/pyproject.toml", "server/migrations/001", "server/AIClient.py",
            "server/__tests__/issueRefund.py", "web/applyCredits.tsx", "web/billing",
        ]:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        result = json.loads(json.dumps(inventory.scan(self.root)))
        self.assertEqual(result, {
            "source": "path_names_only",
            "hints": ["ai", "auth", "credits", "database", "javascript", "nextjs",
                      "payments", "python", "refunds", "tests"],
            "limited": False,
        })

    def test_ignored_paths_and_substrings_give_no_hints(self):
        for folder in [
            ".git", ".next", ".venv", "node_modules", "vendor", "dist", "__pycache__",
        ]:
            (self.root / folder).mkdir()
            (self.root / folder / "payments.py").touch()
        for name in [".auth.ts", "mail", "maintain", "authors", "contest"]:
            (self.root / name).touch()
        self.assertEqual(inventory.scan(self.root)["hints"], [])

    def test_does_not_read_contents_or_report_names(self):
        (self.root / "private-account-name.txt").write_text("refund auth stripe")
        (self.root / "package.json").write_text('{"dependencies":{"openai":"*"}}')
        forbidden = AssertionError("Unexpected file read")
        with patch("builtins.open", side_effect=forbidden), \
                patch("io.open", side_effect=forbidden), \
                patch.object(os, "open", wraps=os.open) as opens:
            result = inventory.scan(self.root)
        for call in opens.call_args_list:
            flags = call.args[1]
            self.assertTrue(flags & os.O_DIRECTORY)
            self.assertTrue(flags & os.O_NOFOLLOW)
            self.assertFalse(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC))
        self.assertEqual(result, {
            "source": "path_names_only", "hints": ["javascript"], "limited": False,
        })

    def test_ignores_links_and_special_files(self):
        sibling = self.root.parent / "external"
        sibling.mkdir()
        (sibling / "checkout.ts").touch()
        (self.root / "payments").symlink_to(sibling)
        (self.root / "auth.py").symlink_to(sibling / "checkout.ts")
        (self.root / "credits").symlink_to(self.root)
        os.mkfifo(self.root / "refund.py")
        self.assertEqual(inventory.scan(self.root), {
            "source": "path_names_only", "hints": [], "limited": False,
        })

    def test_rejects_symlink_components_and_invalid_roots_without_echo(self):
        link = self.root.parent / "private-link"
        link.symlink_to(self.root)
        regular = self.root / "private-file"
        regular.touch()
        (self.root / "inner").mkdir()
        for root in [link, link / "inner", regular, self.root / "private-missing"]:
            with self.assertRaises(ValueError) as error:
                inventory.scan(root)
            self.assertNotIn("private", str(error.exception))

    def test_partial_results_on_unreadable_directory(self):
        (self.root / "private-folder").mkdir()
        (self.root / "private-folder" / "payment.ts").touch()
        (self.root / "requirements.txt").touch()
        original_open = os.open

        def deny(name, *args, **kwargs):
            if name == "private-folder":
                raise PermissionError(name)
            return original_open(name, *args, **kwargs)

        with patch.object(os, "open", side_effect=deny):
            self.assertEqual(inventory.scan(self.root), {
                "source": "path_names_only", "hints": ["python"], "limited": True,
            })

    def test_depth_and_entry_budgets_apply_across_the_tree(self):
        (self.root / "one" / "two").mkdir(parents=True)
        (self.root / "one" / "two" / "stripe.py").touch()
        for limit in ["_MAX_DEPTH", "_MAX_ENTRIES"]:
            with self.subTest(limit=limit), patch.object(inventory, limit, 1):
                result = inventory.scan(self.root)
                self.assertTrue(result["limited"])
                self.assertEqual(result["hints"], [])
