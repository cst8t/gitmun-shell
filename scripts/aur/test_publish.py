import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from publish import git, publish


class PublicationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.inputs = self.root / "inputs"
        environment = patch.dict(os.environ, {
            "GIT_CONFIG_GLOBAL": str(self.root / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file",
        })
        environment.start()
        self.addCleanup(environment.stop)
        git(self.root, "config", "--global", "user.name", "Test")
        git(self.root, "config", "--global", "user.email", "test@example.org")
        git(self.root, "config", "--global", f"url.{self.root}/.insteadOf",
            "ssh://aur@aur.archlinux.org/")
        for component in ("core", "kde", "gnome"):
            name = f"gitmun-shell-{component}"
            git(self.root, "init", "--bare", "-b", "master", f"{name}.git")
            directory = self.inputs / name
            directory.mkdir(parents=True)
            (directory / "PKGBUILD").write_text(f"pkgname={name}\n")
            (directory / ".SRCINFO").write_text(
                f"pkgbase = {name}\n\tpkgver = 1.0.0\n\tpkgrel = 1\n\npkgname = {name}\n"
            )

    def test_repeat_then_upgrade_and_refuse_downgrade(self):
        publish(self.inputs, "v1.0.0")
        publish(self.inputs, "v1.0.0")
        originals = {path: path.read_text() for path in self.inputs.glob("*/.SRCINFO")}
        for path, original in originals.items():
            path.write_text(original.replace("1.0.0", "1.1.0"))
        publish(self.inputs, "v1.1.0")
        for path, original in originals.items():
            path.write_text(original)
        with self.assertRaisesRegex(ValueError, "newer"):
            publish(self.inputs, "v1.0.0")
        for repo in self.root.glob("*.git"):
            self.assertEqual(subprocess.check_output(
                ["git", "rev-list", "--count", "master"], cwd=repo, text=True
            ).strip(), "2")

    def test_conflict_in_last_repository_prevents_all_pushes(self):
        publish(self.inputs, "v1.0.0")
        core = self.inputs / "gitmun-shell-core/.SRCINFO"
        core.write_text(core.read_text().replace("pkgrel = 1", "pkgrel = 2"))
        (self.inputs / "gitmun-shell-gnome/PKGBUILD").write_text("changed")
        with self.assertRaisesRegex(ValueError, "equal"):
            publish(self.inputs, "v1.0.0")
        self.assertEqual(subprocess.check_output(
            ["git", "show", "master:.SRCINFO"], cwd=self.root / "gitmun-shell-core.git", text=True
        ), core.read_text().replace("pkgrel = 2", "pkgrel = 1"))

    def test_retry_after_interrupted_push(self):
        failed = self.root / "gitmun-shell-kde.git/hooks/pre-receive"
        failed.write_text("#!/bin/sh\nexit 1\n")
        failed.chmod(0o755)
        with self.assertRaises(subprocess.CalledProcessError):
            publish(self.inputs, "v1.0.0")
        failed.unlink()
        publish(self.inputs, "v1.0.0")
        for repo in self.root.glob("*.git"):
            self.assertEqual(subprocess.check_output(
                ["git", "rev-list", "--count", "master"], cwd=repo, text=True
            ).strip(), "1")
