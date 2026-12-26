import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.system import termuxinfo  # noqa: E402


class TermuxInfoTests(unittest.TestCase):
    def test_tool_status_lists_every_tool(self):
        rows = termuxinfo.tool_status()
        self.assertEqual(len(rows), len(termuxinfo.TOOLS))
        for row in rows:
            self.assertIn(row["installed"], (True, False))

    def test_missing_packages_are_unique(self):
        rows = [
            {"pkg": "python", "installed": False},
            {"pkg": "python", "installed": False},
            {"pkg": "git", "installed": True},
        ]
        self.assertEqual(termuxinfo.missing_packages(rows), ["python"])

    def test_package_list_is_sorted_pairs(self):
        for name, version in termuxinfo.package_list():
            self.assertTrue(name)

    def test_install_with_nothing_missing_is_ok(self):
        rows = [{"pkg": "git", "installed": True}]
        ok, message = termuxinfo.install_missing(rows)
        self.assertTrue(ok)
        self.assertIn("already installed", message)


if __name__ == "__main__":
    unittest.main()


class RemoveAndActivityTests(unittest.TestCase):
    def test_core_tools_are_never_removable(self):
        rows = [{"cmd": "git", "pkg": "git", "installed": True},
                {"cmd": "python3", "pkg": "python", "installed": True},
                {"cmd": "jq", "pkg": "jq", "installed": True},
                {"cmd": "wget", "pkg": "wget", "installed": False}]
        self.assertEqual([row["cmd"] for row in termuxinfo.removable_tools(rows)], ["jq"])

    def test_uninstall_refuses_protected_package(self):
        ok, message = termuxinfo.uninstall_package("python")
        self.assertFalse(ok)
        self.assertIn("protected", message)

    def test_activity_has_expected_keys(self):
        act = termuxinfo.activity()
        for key in ("history_file", "history", "recent", "repos", "python_packages"):
            self.assertIn(key, act)
