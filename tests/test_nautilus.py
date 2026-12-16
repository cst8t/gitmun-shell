import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock, patch


class Item:
    def __init__(self, **props):
        self.name = props["name"]
        self.label = props["label"]
        self.icon = props.get("icon")

    def set_submenu(self, menu):
        self.menu = menu

    def connect(self, signal, handler, *args):
        self.activate = lambda: handler(self, *args)


class Menu(list):
    append_item = list.append


def local_item(path, scheme="file"):
    return SimpleNamespace(get_uri_scheme=lambda: scheme,
                           get_location=lambda: SimpleNamespace(get_path=lambda: path))


class NautilusTest(unittest.TestCase):
    def test_selection_and_background_callbacks_do_not_collide(self):
        gio = Mock()
        api = SimpleNamespace(MenuItem=Item, Menu=Menu, MenuProvider=type("Provider", (), {}))
        repository = SimpleNamespace(GObject=SimpleNamespace(GObject=type("Object", (), {})),
                                     Nautilus=api, GLib=Mock(), Gio=gio)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        linux = Path(__file__).resolve().parents[1] / "linux"
        subprocess.run([linux / "install.sh", "--gnome", "--gitmun", sys.executable],
                       env={"HOME": str(home), "PATH": os.defpath}, check=True, capture_output=True)
        path = home / ".local/share/nautilus-python/extensions/gitmun.py"
        spec = importlib.util.spec_from_file_location("gitmun", path)
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"gi.repository": repository}), patch.object(Path, "home", return_value=home):
            spec.loader.exec_module(module)
        provider = module.GitmunMenu()
        directory = home / "Atlas Notes"
        directory.mkdir()
        selected = local_item(str(directory))
        self.assertEqual(provider.get_file_items([selected, selected]), [])
        self.assertEqual(provider.get_background_items(local_item(None, "smb")), [])
        self.assertEqual(provider.get_file_items([local_item(None)]), [])
        selection, = provider.get_file_items([selected])
        background, = provider.get_background_items(local_item(str(home)))
        items = [selection, background, *selection.menu, *background.menu]
        self.assertEqual(len(set(item.name for item in items)), 10)
        ordinary = ["open", "open-new", "clone-here", "init-here"]
        for menu, target in [(selection.menu, directory), (background.menu, home)]:
            for item, action in zip(menu, ordinary, strict=True):
                item.activate()
                gio.Subprocess.new.assert_called_with([module.LAUNCHER, action, str(target)],
                                                      gio.SubprocessFlags.NONE)
        subprocess.run(["git", "init", "-q", directory], check=True)
        repo, = provider.get_background_items(selected)
        self.assertEqual([item.label for item in repo.menu], [
            "Open Repository in Gitmun", "Open Repository in New Window", "Update…",
            "Commit…", "Push…", "Add", "Show Commit Log", "Clone Repository Here…",
            "Initialise Repository Here",
        ])
        self.assertEqual([item.icon for item in repo.menu], [
            "folder-open-symbolic", "window-new-symbolic", "go-down-symbolic",
            "object-select-symbolic", "go-up-symbolic", "list-add-symbolic",
            "document-open-recent-symbolic", "edit-copy-symbolic", "folder-new-symbolic",
        ])
        path = directory / "file"
        path.touch()
        file = local_item(str(path))
        for targets in ([file], [file, selected]):
            root, = provider.get_file_items(targets)
            add, = root.menu
            add.activate()
            gio.Subprocess.new.assert_called_with(
                [module.LAUNCHER, "add", *[item.get_location().get_path() for item in targets]],
                gio.SubprocessFlags.NONE)
        self.assertEqual(provider.get_file_items([file, local_item(str(home))]), [])
        with patch.object(module, "LIBRARY", home / "missing.so"):
            self.assertEqual(provider.get_file_items([selected]), [])
            self.assertEqual(provider.get_background_items(local_item(str(home))), [])
            self.assertEqual(provider.get_file_items([file]), [])
        with patch.object(module.ctypes, "CDLL", return_value=module.ctypes.CDLL(None)):
            self.assertEqual(provider.get_background_items(selected), [])
        module.LAUNCHER = "/missing/gitmun-shell-core"
        self.assertEqual(provider.get_file_items([selected]), [])
