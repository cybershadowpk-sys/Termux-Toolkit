"""End-to-end tests: installer, uninstaller, git update, archive update, rollback.

They use a local git repository and local files as the 'GitHub' side, so they
run offline. Requires git and a POSIX shell.
"""
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import settings  # noqa: E402
from core import updater  # noqa: E402

GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="t@example.com")


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True,
                          text=True, check=True).stdout


def set_version(tree, version):
    path = Path(tree) / "core" / "version.py"
    text = path.read_text(encoding="utf-8")
    import re
    path.write_text(re.sub(r'VERSION = "[^"]+"', f'VERSION = "{version}"', text), encoding="utf-8")


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cshb-test-"))
        self.src = self.tmp / "src"
        self.remote = self.tmp / "remote.git"
        self.home = self.tmp / "home" / "CSP TERMUX TOOLKIT"
        self.prefix = self.tmp / "prefix"
        self.cfg = self.tmp / "cfg"
        (self.prefix / "bin").mkdir(parents=True)
        shutil.copytree(ROOT, self.src, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "logs", "config/settings.json"))
        git("init", "-q", "-b", "main", cwd=self.src)
        git("add", "-A", cwd=self.src)
        git("commit", "-q", "-m", "1.2.0", cwd=self.src)
        git("init", "-q", "--bare", str(self.remote))
        git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.remote)
        git("push", "-q", str(self.remote), "main", cwd=self.src)
        self.env = dict(os.environ,
                        CSP_TERMUX_REPO=self.remote.as_uri(),
                        CSP_TERMUX_HOME=str(self.home),
                        CSP_TERMUX_CONFIG_DIR=str(self.cfg),
                        CSP_TERMUX_ALLOW_NON_TERMUX="1",
                        CSP_TERMUX_RAW_BASE=self.src.as_uri(),
                        PREFIX=str(self.prefix))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, name, *args, env=None):
        return subprocess.run(["bash", str(ROOT / name), *args], env=env or self.env,
                              capture_output=True, text=True, timeout=120)

    def test_install_twice_gives_single_working_command(self):
        first = self.run_script("install.sh")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        link = self.prefix / "bin" / "csp-termux"
        self.assertTrue(link.is_symlink())
        upper = self.prefix / "bin" / "CSP-TERMUX-TOOLKIT"
        self.assertTrue(upper.is_symlink(), "the uppercase command must exist")
        self.assertEqual(Path(os.readlink(link)).resolve(), (self.home / "launcher.sh").resolve())
        out = subprocess.run([str(link), "--version"], env=self.env, capture_output=True, text=True)
        self.assertIn("1.2.0", out.stdout)

        second = self.run_script("install.sh")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertIn("Existing install found", second.stdout)
        backups = list(self.home.parent.glob("CSP-TERMUX-TOOLKIT.backup-*"))
        self.assertEqual(backups, [])

    def test_installer_refuses_non_termux(self):
        env = dict(self.env)
        env.pop("CSP_TERMUX_ALLOW_NON_TERMUX")
        env["PREFIX"] = "/usr"
        result = self.run_script("install.sh", env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Termux", result.stdout + result.stderr)
        self.assertFalse(self.home.exists())

    def test_uninstall_removes_command_and_files(self):
        self.assertEqual(self.run_script("install.sh").returncode, 0)
        result = self.run_script("uninstall.sh", "--yes", "--purge")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.prefix / "bin" / "csp-termux").exists())
        self.assertFalse(self.home.exists())

    def test_uninstall_refuses_unknown_folder(self):
        self.home.mkdir(parents=True)
        (self.home / "important.txt").write_text("keep me", encoding="utf-8")
        result = self.run_script("uninstall.sh", "--yes")
        self.assertIn("does not look like", result.stdout)
        self.assertTrue((self.home / "important.txt").exists())

    def test_git_update_keeps_settings(self):
        self.assertEqual(self.run_script("install.sh").returncode, 0)
        settings.save(self.cfg, {**settings.DEFAULTS, "theme": "amber"})
        set_version(self.src, "1.2.1")
        git("commit", "-q", "-am", "1.2.1", cwd=self.src)
        git("push", "-q", str(self.remote), "main", cwd=self.src)
        result = subprocess.run([sys.executable, str(self.home / "main.py"), "--update"],
                                env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1.2.1", result.stdout)
        self.assertEqual(settings.load(self.cfg)["theme"], "amber")

    def test_archive_update_and_rollback(self):
        self.assertEqual(self.run_script("install.sh").returncode, 0)
        shutil.rmtree(self.home / ".git")  # simulate a non-git (zip) install
        settings.save(self.cfg, {**settings.DEFAULTS, "theme": "mono"})

        set_version(self.src, "1.3.0")
        archive = self.tmp / "good.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(self.src, arcname="Termux-Toolkit-main", filter=lambda t: None if ".git" in t.name.split("/") else t)
        env = dict(self.env, CSP_TERMUX_TARBALL_URL=archive.as_uri(),
                   CSP_TERMUX_RAW_BASE=self.src.as_uri())
        result = subprocess.run([sys.executable, str(self.home / "main.py"), "--update"],
                                env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1.3.0", result.stdout)
        self.assertEqual(settings.load(self.cfg)["theme"], "mono")

        # Malicious archive with a path traversal entry must be refused, nothing changed.
        evil_src = self.tmp / "evil.txt"
        evil_src.write_text("x", encoding="utf-8")
        evil = self.tmp / "evil.tar.gz"
        with tarfile.open(evil, "w:gz") as tar:
            tar.add(evil_src, arcname="Termux-Toolkit-main/core/version.py")
            info = tarfile.TarInfo("Termux-Toolkit-main/../../escape.txt")
            info.size = 1
            import io
            tar.addfile(info, io.BytesIO(b"x"))
        before = (self.home / "core" / "version.py").read_text(encoding="utf-8")
        with self.assertRaises(updater.UpdateError):
            updater._update_archive_from(self.home, evil.as_uri())
        self.assertEqual((self.home / "core" / "version.py").read_text(encoding="utf-8"), before)

    def test_legacy_settings_migrate_once(self):
        legacy_root = self.tmp / "legacy"
        (legacy_root / "config").mkdir(parents=True)
        (legacy_root / "config" / "settings.json").write_text('{"theme": "cyber"}', encoding="utf-8")
        settings.migrate_legacy(legacy_root, self.cfg)
        self.assertEqual(settings.load(self.cfg)["theme"], "cyber")


if __name__ == "__main__":
    unittest.main()
