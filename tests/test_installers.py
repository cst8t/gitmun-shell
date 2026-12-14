import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "windows"))
import prepare


class InstallerTest(unittest.TestCase):
    def test_classic_menu_uses_dynamic_handler(self):
        exe = r"C:\Program Files\Gitmun\gitmun.exe"
        dll = r"C:\Program Files\Gitmun\gitmun_explorer.dll"
        values = list(prepare.registry_values(exe, dll))
        for context in prepare.ROOTS:
            root = rf"Software\Classes\{context}\shell\Gitmun"
            self.assertIn((root, "ExplorerCommandHandler", prepare.CLASS_ID), values)
            self.assertIn((root, "Icon", f'"{exe}",0'), values)
        self.assertIn((prepare.CLASS_KEY + r"\InprocServer32", "", dll), values)
        self.assertIn((prepare.CLASS_KEY + r"\InprocServer32", "ThreadingModel", "Apartment"), values)
        self.assertFalse(any(name == "SubCommands" for _, name, _ in values))

    def test_nsis_removes_owned_keys_only_on_opt_out_and_uninstall(self):
        template = "!insertmacro MUI_PAGE_DIRECTORY\n  !insertmacro SetContext\n  !ifmacrodef NSIS_HOOK_POSTINSTALL\n  !ifmacrodef NSIS_HOOK_POSTUNINSTALL"
        with patch.object(prepare, "template", return_value=template):
            content = prepare.nsis(None)
        self.assertIn('ExplorerCommandHandler', content)
        self.assertIn('gitmun_explorer.dll', content)
        self.assertIn('GitmunOwner', content)
        enabled, cleanup = content.split('${If} $GitmunShell == 1', 1)[1].split('${Else}', 1)
        self.assertNotIn('DeleteRegKey', enabled)
        for section in cleanup.split('!ifmacrodef NSIS_HOOK_POSTINSTALL'):
            self.assertEqual(section.count('DeleteRegKey SHCTX'), len(prepare.ROOTS) + 1)

    def test_msi_registers_explorer_in_place(self):
        template = '<Product><ComponentRef Id="RegistryEntries"/></Product>'
        with patch.object(prepare, "template", return_value=template):
            content = prepare.wix(None)
        self.assertNotIn('RemoveRegistryKey', content)
        self.assertIn('ExplorerCommandHandler', content)
        self.assertIn('[INSTALLDIR]gitmun_explorer.dll', content)

    def test_manual_registry_scripts_use_literal_paths(self):
        scripts = prepare.SOURCE / "scripts"
        for name in ("register-context-menu.ps1", "unregister-context-menu.ps1"):
            content = (scripts / name).read_text(encoding="utf-8")
            for line in content.splitlines():
                for command in ("Test-Path ", "Get-Item ", "Remove-Item ", "Set-ItemProperty ", "Set-Item "):
                    if command in line:
                        self.assertIn(command + "-LiteralPath", line, line)
        self.assertNotIn("Remove-Item", (scripts / "register-context-menu.ps1").read_text())
        self.assertIn("CreateSubKey", (scripts / "register-context-menu.ps1").read_text())

    def test_installer_choice_and_feature_use_the_same_property(self):
        fragment = (prepare.SOURCE / "wix/integration.xml").read_text()
        xml = ElementTree.fromstring(f"<Product>{fragment}</Product>")
        self.assertEqual(xml.find("Feature").get("Id"), "GitmunExplorer")
        self.assertIn("GITMUN_SHELL", xml.findtext("Feature/Condition"))
        self.assertEqual({node.get("Value") for node in xml.findall(".//Publish[@Property='GITMUN_SHELL']")},
                         {"0", "1"})
