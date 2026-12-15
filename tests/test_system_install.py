import os
from pathlib import Path
import subprocess
import tempfile
import unittest


LINUX = Path(__file__).resolve().parents[1] / "linux"


class SystemInstallTest(unittest.TestCase):
    def test_gnome_component_uses_system_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build = root / "build"
            stage = root / "stage"
            subprocess.run([
                "cmake", "-S", LINUX, "-B", build,
                "-DBUILD_CORE=OFF", "-DBUILD_KDE=OFF", "-DBUILD_GNOME=ON",
                "-DCMAKE_INSTALL_PREFIX=/usr", "-DCMAKE_INSTALL_LIBDIR=lib/test-arch",
            ], check=True, capture_output=True)
            subprocess.run(["cmake", "--install", build], check=True, capture_output=True,
                           env={**os.environ, "DESTDIR": str(stage)})
            extension = stage / "usr/share/nautilus-python/extensions/gitmun.py"
            source = extension.read_text()
            self.assertIn('LAUNCHER = "/usr/bin/gitmun-shell-core"', source)
            self.assertIn('LIBRARY = Path("/usr/lib/test-arch/gitmun-shell/libgitmun_shell_core.so")', source)
            self.assertNotIn(".local/bin/gitmun-shell-core", source)
            self.assertEqual([path for path in stage.rglob("*") if path.is_file()], [extension])


if __name__ == "__main__":
    unittest.main()
