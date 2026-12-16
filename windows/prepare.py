"""Extend the pinned Tauri templates without maintaining two full installer forks."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from xml.sax.saxutils import quoteattr

SOURCE = Path(__file__).resolve().parent
VERSION = "2.12.4"
UPSTREAM = f"https://raw.githubusercontent.com/tauri-apps/tauri/tauri-cli-v{VERSION}/crates/tauri-bundler/src/bundle/windows"
CLASS_ID = "{47055FE4-2703-4523-ACB6-E12425571B22}"
ROOTS = (r"Directory", r"Directory\Background", "*")
CLASS_KEY = rf"Software\Classes\CLSID\{CLASS_ID}"


def template(local, name, checksum):
    if local:
        content = (local / Path(name).name).read_bytes()
    else:
        with urlopen(f"{UPSTREAM}/{name}", timeout=30) as response:
            content = response.read()
    if hashlib.sha256(content).hexdigest() != checksum:
        raise SystemExit(f"Unexpected Tauri template contents: {name}")
    return content.decode()


def registry_values(executable, dll):
    for location in ROOTS:
        root = rf"Software\Classes\{location}\shell\Gitmun"
        yield root, "MUIVerb", "Gitmun"
        yield root, "Icon", f'"{executable}",0'
        yield root, "ExplorerCommandHandler", CLASS_ID
    yield CLASS_KEY + r"\InprocServer32", "", dll
    yield CLASS_KEY + r"\InprocServer32", "ThreadingModel", "Apartment"


def nsis(local):
    content = template(local, "nsis/installer.nsi", "d00089d3b1a2c4a30d7b6e098079100cb8f25e980f84d4515aca4597b95e967d")
    page = (SOURCE / "nsis/page.nsh").read_text()
    choice = (SOURCE / "nsis/choice.nsh").read_text()
    content = content.replace("!insertmacro MUI_PAGE_DIRECTORY", "!insertmacro MUI_PAGE_DIRECTORY\n" + page)
    content = content.replace("  !insertmacro SetContext", "  !insertmacro SetContext\n" + choice, 1)
    exe = r"$INSTDIR\${MAINBINARYNAME}.exe"
    remove = []
    for location in ROOTS:
        key = rf"Software\Classes\{location}\shell\Gitmun"
        remove.extend([f'ReadRegStr $0 SHCTX "{key}" "GitmunOwner"',
                       f'${{If}} $0 == "{exe}"', f'  DeleteRegKey SHCTX "{key}"', '${EndIf}'])
    remove.extend([f'ReadRegStr $0 SHCTX "{CLASS_KEY}" "GitmunOwner"',
                   f'${{If}} $0 == "{exe}"', f'  DeleteRegKey SHCTX "{CLASS_KEY}"', '${EndIf}'])
    install = ['WriteRegStr SHCTX "${UNINSTKEY}" "GitmunShell" "$GitmunShell"', '${If} $GitmunShell == 1']
    install.append(f'  WriteRegStr SHCTX "{CLASS_KEY}" "GitmunOwner" "{exe}"')
    for key, name, value in registry_values(exe, r"$INSTDIR\gitmun_explorer.dll"):
        if name == "ExplorerCommandHandler":
            install.append(f'  WriteRegStr SHCTX "{key}" "GitmunOwner" "{exe}"')
        kind = "DWORD" if isinstance(value, int) else "Str"
        install.append(f"""  WriteReg{kind} SHCTX "{key}" "{name}" '{value}'""")
    install.extend(['${Else}', *remove, '${EndIf}'])
    for hook, lines in [('POSTINSTALL', install), ('POSTUNINSTALL', remove)]:
        marker = f"  !ifmacrodef NSIS_HOOK_{hook}"
        content = content.replace(marker, "\n".join(lines) + "\n" + marker)
    return content


def wix(local):
    content = template(local, "msi/main.wxs", "e371a01628a06730828f9bd24111feacb8bec53c250ccec4b46df756fe0a0198")
    values = []
    for key, name, value in registry_values("[INSTALLDIR]gitmun.exe", r"[INSTALLDIR]gitmun_explorer.dll"):
        kind = "integer" if isinstance(value, int) else "string"
        attributes = f' Name="{name}"' if name else ""
        if not values:
            attributes += ' KeyPath="yes"'
        values.append(f'<RegistryValue Root="HKLM" Key="{key}" Type="{kind}"{attributes} Value={quoteattr(str(value))} />')
    fragment = (SOURCE / "wix/integration.xml").read_text().replace("@REGISTRY@", "\n    ".join(values))
    content = content.replace("</Product>", fragment + "\n    </Product>")
    return content.replace('<ComponentRef Id="RegistryEntries"/>',
                           '<ComponentRef Id="RegistryEntries"/>\n            <ComponentRef Id="GitmunShellChoice"/>')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--templates", type=Path)
    parser.add_argument("--dll", required=True, type=Path)
    options = parser.parse_args()
    out = options.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "installer.nsi").write_text(nsis(options.templates), encoding="utf-8")
    (out / "main.wxs").write_text(wix(options.templates), encoding="utf-8")
    if not options.dll.is_file():
        raise SystemExit("Explorer DLL was not found")
    windows = {"nsis": {"template": str(out / "installer.nsi")}, "wix": {"template": str(out / "main.wxs")}}
    (out / "shell.json").write_text(json.dumps({"bundle": {"windows": windows, "resources": {str(options.dll.resolve()): "gitmun_explorer.dll"}}}))
