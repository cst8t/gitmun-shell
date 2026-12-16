"""Gitmun directory actions for Nautilus 4."""

import ctypes
from gettext import gettext as _
import logging
import os
from pathlib import Path

from gi.repository import Gio, GLib, GObject, Nautilus

LAUNCHER = str(Path.home() / ".local/bin/gitmun-shell-core")
LIBRARY = Path.home() / ".local/lib/gitmun-shell/libgitmun_shell_core.so"
Visitor = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_bool)
ICONS = {
    "open": "folder-open-symbolic",
    "open-new": "window-new-symbolic",
    "update": "go-down-symbolic",
    "commit": "object-select-symbolic",
    "push": "go-up-symbolic",
    "add": "list-add-symbolic",
    "log": "document-open-recent-symbolic",
    "clone-here": "edit-copy-symbolic",
    "init-here": "folder-new-symbolic",
}


def menu_actions(paths):
    try:
        query = ctypes.CDLL(str(LIBRARY)).gitmun_menu_actions
    except (OSError, AttributeError):
        return []
    query.argtypes = (ctypes.POINTER(ctypes.c_char_p), ctypes.c_size_t, Visitor, ctypes.c_void_p)
    query.restype = None
    names = (ctypes.c_char_p * len(paths))(*map(os.fsencode, paths))
    actions = []

    @Visitor
    def collect(context, action, label, separator):
        actions.append((action.decode(), label.decode()))

    query(names, len(paths), collect, None)
    return actions


class GitmunMenu(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):
        return self.menu(files, "selection")

    def get_background_items(self, folder):
        return self.menu([folder], "background")

    def menu(self, files, context):
        if not files or not os.access(LAUNCHER, os.X_OK):
            return []
        if any(item.get_uri_scheme() != "file" for item in files):
            return []
        paths = [item.get_location().get_path() for item in files]
        if not all(paths):
            return []
        actions = menu_actions(paths)
        if not actions:
            return []

        root = Nautilus.MenuItem(name=f"Gitmun::{context}-menu", label="Gitmun", icon="gitmun-shell")
        menu = Nautilus.Menu()
        for action, label in actions:
            item = Nautilus.MenuItem(name=f"Gitmun::{context}-{action}", label=_(label),
                                     icon=ICONS.get(action))
            item.connect("activate", self.activate, action, paths)
            menu.append_item(item)
        root.set_submenu(menu)
        return [root]

    def activate(self, item, action, paths):
        try:
            Gio.Subprocess.new([LAUNCHER, action, *paths], Gio.SubprocessFlags.NONE)
        except GLib.Error as error:
            logging.warning("Gitmun: %s", error.message)
