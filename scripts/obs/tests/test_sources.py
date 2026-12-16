import filecmp
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]


class SourceTests(unittest.TestCase):
    def test_tagged_inputs_ignore_working_tree_and_rebuild_identically(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                       CARGO_NET_OFFLINE="true")
            for name in ("core", "linux", "windows/explorer", "scripts/obs", "packaging/obs"):
                shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("Cargo.toml", "Cargo.lock", "README.md", "LICENSE", "ATTRIBUTIONS.md"):
                shutil.copy(ROOT / name, root / name)
            for command in (["init", "-q"], ["add", "."],
                            ["-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                             "commit", "-qm", "test: prepare release fixture"],
                            ["tag", "v1.2.3"]):
                subprocess.run(["git", *command], cwd=root, env=env, check=True)
            (root / "README.md").write_text("unreleased")
            (root / "packaging/obs/gitmun-shell.spec").unlink()
            script = root / "scripts/obs/build-offline-source-inputs.sh"
            for tag in ("1.2.3", "v01.2.3", "v1.2", "v1.2.3-rc"):
                result = subprocess.run([script, "invalid", tag], cwd=root, env=env, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
            for output in ("first", "second"):
                subprocess.run([script, output, "v1.2.3"], cwd=root, env=env, check=True)
            for path in (root / "first").iterdir():
                self.assertTrue(filecmp.cmp(path, root / "second" / path.name, shallow=False), path.name)
            source = root / "first/gitmun-shell-1.2.3.tar.xz"
            licence = subprocess.check_output(["tar", "-xOf", source, "gitmun-shell-1.2.3/LICENSE"])
            self.assertEqual(licence, (ROOT / "LICENSE").read_bytes())
            credits = subprocess.check_output(["tar", "-xOf", source, "gitmun-shell-1.2.3/ATTRIBUTIONS.md"])
            self.assertEqual(credits, (ROOT / "ATTRIBUTIONS.md").read_bytes())
            readme = subprocess.check_output(["tar", "-xOf", source, "gitmun-shell-1.2.3/README.md"])
            self.assertEqual(readme, (ROOT / "README.md").read_bytes())
            config = subprocess.check_output(["tar", "-xOf", root / "first/vendor.tar.xz", ".cargo/config.toml"])
            self.assertIn(b'directory = "vendor"', config)
