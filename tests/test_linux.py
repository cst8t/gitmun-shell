import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import unittest


LINUX = Path(__file__).resolve().parents[1] / "linux"


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name) / "A & B"
        self.repo = self.home / "Notes (é) & $HOME 'quoted' %f"
        self.repo.mkdir(parents=True)
        self.data = self.home / "data"
        self.config = self.home / "config/gitmun-shell/config.toml"
        self.kde = self.home / ".local/lib/gitmun-shell/plugins/kf6/kfileitemaction/gitmunmenu.so"
        self.gnome = self.data / "nautilus-python/extensions/gitmun.py"
        self.library = self.home / ".local/lib/gitmun-shell/libgitmun_shell_core.so"
        self.core = self.home / ".local/bin/gitmun-shell-core"
        self.env = dict(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / "config"),
                        XDG_DATA_HOME=str(self.data), XDG_CURRENT_DESKTOP="KDE",
                        PATH=f"{self.home}:/usr/bin:/bin")
        self.app = self.home / 'Gitmun "development" & テスト.AppImage'
        self.app.write_text('#!/bin/sh\nprintf "%s\\n" "$0" "$@"\n')
        self.app.chmod(0o755)
        (self.home / "gitmun").symlink_to(self.app)

    def execute(self, *args, success=True):
        result = subprocess.run(args, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout.splitlines()

    @unittest.skipIf(os.geteuid() == 0, "root bypasses directory permissions")
    def test_unavailable_destination_leaves_no_partial_install(self):
        blocked = self.data / "icons"
        self.data.mkdir()
        blocked.mkdir(mode=0o500)
        self.execute(LINUX / "install.sh", "--gnome", "--gitmun", self.app, success=False)
        self.assertFalse(self.config.exists() or self.core.exists())
        blocked.chmod(0o700)
        self.execute(LINUX / "install.sh", "--gnome", "--gitmun", self.app)
        self.execute(LINUX / "uninstall.sh", "--gnome")
        self.assertFalse(self.config.exists() or self.core.exists())

    def test_interrupted_first_install_can_be_removed(self):
        state = self.data / "gitmun-shell"
        state.mkdir(parents=True)
        self.core.parent.mkdir(parents=True)
        self.core.write_bytes(b"installed")
        self.gnome.parent.mkdir(parents=True)
        self.gnome.write_bytes(b"unrelated")
        intended = {str(path): hashlib.sha256(b"installed").hexdigest()
                    for path in (self.core, self.library, self.gnome)}
        journal = state / "pending.json"
        journal.write_text(json.dumps([{}, intended]))
        self.execute(LINUX / "uninstall.sh", "--gnome")
        self.assertFalse(self.core.exists() or journal.exists() or (state / "installed.json").exists())
        self.assertEqual(self.gnome.read_bytes(), b"unrelated")

    def test_interrupted_upgrade_preserves_edits_and_links(self):
        self.execute(LINUX / "install.sh", "--gnome", "--gitmun", self.app)
        manifest = self.data / "gitmun-shell/installed.json"
        previous = json.loads(manifest.read_text())
        journal = manifest.with_name("pending.json")
        self.core.write_bytes(b"upgraded")
        self.gnome.write_text("edited")
        self.library.unlink()
        self.library.symlink_to(self.app)
        intended = {path: hashlib.sha256(b"upgraded").hexdigest() for path in previous}
        journal.write_text(json.dumps([previous, intended]))
        self.execute(LINUX / "uninstall.sh", "--gnome")
        self.assertFalse(self.core.exists() or self.config.exists() or journal.exists())
        self.assertTrue(self.library.is_symlink())
        self.assertEqual(self.gnome.read_text(), "edited")
        self.assertFalse(manifest.exists())

    def test_manifest_failure_recovers_on_retry(self):
        manifest = self.data / "gitmun-shell/installed.json"
        self.env["REAL_CMAKE"] = shutil.which("cmake", path=self.env["PATH"])
        cmake = self.home / "cmake"
        cmake.write_text('#!/bin/sh\nmkdir -p "$XDG_DATA_HOME/gitmun-shell/installed.json"\nexec "$REAL_CMAKE" "$@"\n')
        cmake.chmod(0o755)
        self.execute(LINUX / "install.sh", "--kde", success=False)
        self.assertTrue(self.core.exists())
        self.assertTrue(manifest.with_name("pending.json").exists())
        manifest.rmdir()
        cmake.unlink()
        self.execute(LINUX / "install.sh", "--kde")
        self.assertFalse(manifest.with_name("pending.json").exists())
        self.execute(LINUX / "uninstall.sh", "--kde")
        self.assertFalse(self.core.exists() or self.kde.exists() or manifest.exists())

    def test_locked_manifest_rejects_install_and_removal(self):
        directory = self.data / "gitmun-shell"
        directory.mkdir(parents=True)
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            for script in ("install.sh", "uninstall.sh"):
                self.execute(LINUX / script, "--gnome", success=False)
            self.assertFalse(self.core.exists())
        finally:
            os.close(descriptor)

    def test_install_excludes_removal_until_process_exits(self):
        self.execute(LINUX / "install.sh", "--gnome")
        cmake = self.home / "cmake"
        cmake.write_text("#!/bin/sh\necho building\nread reply\n")
        cmake.chmod(0o755)
        with subprocess.Popen([LINUX / "install.sh", "--kde"], env=self.env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            try:
                self.assertTrue(select.select([process.stdout], [], [], 10)[0])
                self.assertEqual(process.stdout.readline(), b"building\n")
                self.execute(LINUX / "uninstall.sh", "--gnome", success=False)
                self.assertTrue(self.gnome.exists())
            finally:
                process.kill()
        self.execute(LINUX / "uninstall.sh", "--gnome")
        self.assertFalse(self.gnome.exists() or self.core.exists())

    def test_source_build_refreshes_plugin_and_stops_on_error(self):
        checkout = self.home / "source"
        release = checkout / "target/release"
        release.mkdir(parents=True)
        binary = release / "gitmun-shell-core"
        shutil.copy2(LINUX.parent / "target/release" / binary.name, binary)
        shutil.copy2(LINUX.parent / "target/release" / self.library.name, release)
        source = checkout / "linux/kde"
        source.mkdir(parents=True)
        shutil.copy2(LINUX / "gitmun-shell.png", source.parent)
        project = source / "CMakeLists.txt"
        project.write_text("cmake_minimum_required(VERSION 3.20)\nproject(test NONE)\n"
                           "add_custom_target(gitmunmenu COMMAND ${CMAKE_COMMAND} -E copy "
                           " ${CMAKE_CURRENT_SOURCE_DIR}/plugin gitmunmenu.so VERBATIM)\n")
        plugin = source / "plugin"
        plugin.write_bytes(b"first")
        built = checkout / "target/kde/gitmunmenu.so"
        built.parent.mkdir()
        built.write_bytes(b"stale")
        self.execute(binary, "install", "--kde")
        self.assertEqual(self.kde.read_bytes(), b"first")
        plugin.write_bytes(b"second")
        self.execute(binary, "install", "--kde")
        self.assertEqual(self.kde.read_bytes(), b"second")
        plugin.unlink()
        self.execute(binary, "install", "--kde", "--gitmun", self.app, success=False)
        self.assertEqual(self.kde.read_bytes(), b"second")
        self.assertFalse(self.config.exists())

    @unittest.skipUnless(os.getenv("GITMUN_SHELL_RELEASE"), "requires an extracted Linux archive")
    def test_kde_release_without_python(self):
        release = Path(os.environ["GITMUN_SHELL_RELEASE"])
        self.assertFalse((release / "integration.py").exists())
        tools = self.home.parent / "tools"
        tools.mkdir()
        for name in ("dirname", "cmake", "make", "c++", "g++", "as", "ld", "ar", "ranlib", "pkg-config", "sh"):
            if command := shutil.which(name):
                (tools / name).symlink_to(command)
        self.env["PATH"] = str(tools)
        self.execute(release / "install.sh", "--kde", "--gitmun", self.app)
        self.env.update(QT_QPA_PLATFORM="offscreen", QT_PLUGIN_PATH=str(self.kde.parents[2]))
        self.execute(LINUX.parent / "target/kde/menu-check", "4", self.home)
        self.assertEqual(self.execute(self.core, "open", self.repo)[0], str(self.app))
        self.execute(release / "uninstall.sh", "--kde")
        for path in (self.core, self.kde, self.config, self.data / "gitmun-shell/installed.json"):
            self.assertFalse(path.exists())

    def test_modified_and_symlinked_files_are_preserved(self):
        self.execute(LINUX / "install.sh", "--all")
        self.gnome.write_text("edited")
        self.kde.unlink()
        self.kde.symlink_to(self.app)
        self.execute(LINUX / "install.sh", "--all", "--gitmun", self.app, success=False)
        self.assertFalse(self.config.exists())
        self.execute(LINUX / "uninstall.sh", "--all")
        self.assertTrue(self.kde.is_symlink())
        self.assertEqual(self.gnome.read_text(), "edited")

    def test_remove_gnome_first(self):
        self.env.update(XDG_CURRENT_DESKTOP="ubuntu:GNOME:kde", GITMUN_EXE=str(self.app))
        self.execute(LINUX / "install.sh")
        del self.env["GITMUN_EXE"]
        manifest = self.data / "gitmun-shell/installed.json"
        for path, digest in json.loads(manifest.read_text()).items():
            self.assertEqual(hashlib.sha256(Path(path).read_bytes()).hexdigest(), digest)
        self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        self.assertTrue(self.gnome.exists())
        self.execute(LINUX / "uninstall.sh", "--gnome")
        self.assertTrue(self.kde.exists())
        self.assertEqual(self.execute(self.core, "open", self.repo)[0], str(self.app))
        self.execute(LINUX / "uninstall.sh", "--kde")
        self.assertFalse(self.config.exists() or self.core.exists())

    def test_kde_plugin_visibility_and_removal(self):
        self.execute(LINUX / "install.sh", "--kde")
        self.assertTrue(self.kde.is_file())
        self.assertFalse(self.library.with_name("menus.json").exists())
        check = LINUX.parent / "target/kde/menu-check"
        if check.exists():
            self.env.update(QT_QPA_PLATFORM="offscreen", QT_PLUGIN_PATH=str(self.kde.parents[2]))
            self.execute("git", "init", "-q", self.repo)
            self.execute(check, "9", self.repo)
            theme = self.home / "themes/gitmun-test"
            (theme / "16x16/actions").mkdir(parents=True)
            (theme / "index.theme").write_text(
                "[Icon Theme]\nName=Gitmun Test\nDirectories=16x16/actions\n"
                "[16x16/actions]\nSize=16\nType=Fixed\nContext=Actions\n")
            for name in ("vcs-commit", "object-select-symbolic", "go-up", "view-history"):
                shutil.copyfile(LINUX / "gitmun-shell.png", theme / f"16x16/actions/{name}.png")
            self.env["GITMUN_TEST_ICON_PATH"] = str(theme.parent)
            self.env["GITMUN_TEST_EXPECTED_ICONS"] = ",,,vcs-commit,go-up,,view-history,,"
            self.execute(check, "9", self.repo)
            del self.env["GITMUN_TEST_ICON_PATH"]
            del self.env["GITMUN_TEST_EXPECTED_ICONS"]
            self.execute(check, "4", self.home)
            files = [self.repo / "a", self.repo / "b"]
            for path in files:
                path.touch()
            self.execute(check, "1", *files)
            self.execute(check, "0", *files, self.home)
            self.library.unlink()
            self.execute(check, "0", self.repo)
            self.execute(check, "0", self.home)
            self.execute(check, "0", *files)
            self.library.symlink_to(self.kde)
            self.execute(check, "0", self.repo)
            self.library.unlink()
        self.execute(LINUX / "uninstall.sh", "--kde")
        self.assertFalse(self.kde.exists())
        self.assertFalse((self.home / "config/plasma-workspace/env/gitmun-shell.sh").exists())

    def test_repository_actions(self):
        self.execute(LINUX / "install.sh", "--gnome")
        self.execute(self.core, "log", self.repo, success=False)
        self.execute("git", "init", "-q", self.repo)
        for action in ("update", "commit", "push", "log", "add"):
            self.assertEqual(self.execute(self.core, action, self.repo),
                             [str(self.home / "gitmun"), "--reuse-window", action, str(self.repo)])
        files = [self.repo / "file [1]", self.repo / ":note"]
        for path in files:
            path.touch()
        self.assertEqual(self.execute(self.core, "add", *files)[3:], list(map(str, files)))
        self.execute(self.core, "add", *files, self.app, success=False)
        self.execute(self.core, "log", self.repo / ".git", success=False)
        nested = self.repo / "nested"
        self.execute("git", "init", "-q", nested)
        self.execute(self.core, "add", nested, *files, success=False)
        self.execute("git", "init", "--bare", "-q", self.repo / "bare")
        self.execute(self.core, "commit", self.repo / "bare", success=False)
        self.execute("git", "-C", self.repo, "-c", "user.name=Tester", "-c", "user.email=test@example.invalid",
                     "commit", "-qm", "first", "--allow-empty")
        linked = self.home / "linked"
        self.execute("git", "-C", self.repo, "worktree", "add", "-q", linked)
        self.execute(self.core, "log", linked)
        self.execute(self.core, "add", linked, *files, success=False)
        (linked / ".git").write_text("gitdir: missing")
        self.execute(self.core, "log", linked, success=False)

    def test_all_actions_and_executable_precedence(self):
        self.execute(LINUX / "install.sh", "--all", "--gitmun", self.app)
        for action, args in {
            "open": ["--reuse-window", "open"],
            "open-new": ["--new-window", "open"],
            "clone-here": ["--reuse-window", "clone", "--parent"],
            "init-here": ["--reuse-window", "init"],
        }.items():
            self.assertEqual(self.execute(self.core, action, self.repo),
                             [str(self.app), *args, str(self.repo)])
        self.env["GITMUN_EXE"] = str(self.home / "gitmun")
        self.assertEqual(self.execute(self.core, "open", self.repo)[0], self.env["GITMUN_EXE"])
        self.env["GITMUN_EXE"] = "/missing/gitmun"
        self.execute(self.core, "open", self.repo, success=False)
        del self.env["GITMUN_EXE"]
        self.config.write_text('[gitmun]\nexecutable = "/missing/gitmun"')
        self.execute(self.core, "open", self.repo, success=False)
        self.execute(LINUX / "uninstall.sh", "--all")
        self.assertTrue(self.config.exists())

    def test_missing_gitmun_explains_configuration(self):
        self.execute(LINUX / "install.sh", "--gnome")
        (self.home / "gitmun").unlink()
        self.env["PATH"] = str(self.home)
        result = subprocess.run([self.core, "open", self.repo], env=self.env,
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Install Gitmun", result.stderr)
        self.assertIn("gitmun-shell/config.toml", result.stderr)

    def test_install_and_remove_components_independently(self):
        desktop = self.data / "applications/com.cst8t.gitmun.desktop"
        desktop.parent.mkdir(parents=True)
        desktop.write_text("original")
        self.execute(LINUX / "install.sh")
        self.assertTrue(os.access(self.kde, os.X_OK))
        self.assertIn("QT_PLUGIN_PATH", (self.home / "config/plasma-workspace/env/gitmun-shell.sh").read_text())
        self.assertFalse(self.gnome.exists())
        self.assertEqual(self.execute(self.core, "open", self.repo)[0], str(self.home / "gitmun"))
        self.execute(self.core, "unsupported", self.repo, success=False)
        self.execute(self.core, "init-here", self.app, success=False)
        self.execute(LINUX / "install.sh", "--all")
        self.execute(LINUX / "uninstall.sh", "--kde")
        self.assertFalse(self.kde.exists())
        self.assertTrue(self.gnome.exists() and self.core.exists() and self.library.exists())
        self.execute(LINUX / "uninstall.sh", "--gnome")
        self.execute(LINUX / "uninstall.sh", "--all")
        self.assertFalse(self.gnome.exists() or self.core.exists() or self.library.exists())
        self.assertEqual(desktop.read_text(), "original")

    def test_refuses_unowned_files_and_missing_executables(self):
        self.execute(LINUX / "install.sh", "--kde", "--gitmun", "/missing/gitmun", success=False)
        self.kde.parent.mkdir(parents=True)
        self.kde.write_text("unrelated")
        self.execute(LINUX / "install.sh", "--all", success=False)
        self.execute(LINUX / "uninstall.sh", "--all")
        self.assertEqual(self.kde.read_text(), "unrelated")
        self.assertFalse(self.core.exists())
