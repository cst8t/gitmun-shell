import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def git(directory, *args):
    subprocess.run(["git", "-C", directory, *args], check=True)


def version(directory):
    fields = {}
    for line in (directory / ".SRCINFO").read_text().splitlines():
        key, _, value = line.strip().partition(" = ")
        if key in {"pkgbase", "pkgname", "pkgver", "pkgrel", "epoch"}:
            if key in fields:
                raise ValueError(f"Duplicate {key} in {directory}")
            fields[key] = value
    if fields["pkgbase"] != directory.name or fields["pkgname"] != directory.name:
        raise ValueError(f"Unexpected package in {directory}")
    if "epoch" in fields or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", fields["pkgver"]):
        raise ValueError(f"Unexpected version in {directory}")
    return (*map(int, fields["pkgver"].split(".")), int(fields["pkgrel"]))


def publish(inputs, tag):
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Expected a release tag")
    pending = []
    with tempfile.TemporaryDirectory() as work:
        for component in ("core", "kde", "gnome"):
            name = f"gitmun-shell-{component}"
            source = inputs / name
            new = version(source)
            if new[:3] != tuple(map(int, tag[1:].split("."))) or new[3] < 1:
                raise ValueError(f"Unexpected release for {name}")
            repo = Path(work) / name
            git(work, "clone", f"ssh://aur@aur.archlinux.org/{name}.git", name)
            if (repo / ".SRCINFO").exists():
                old = version(repo)
                if all((repo / file).read_bytes() == (source / file).read_bytes()
                       for file in ("PKGBUILD", ".SRCINFO")):
                    print(f"{name} already published")
                    continue
                if old >= new:
                    raise ValueError(f"Refusing to overwrite an equal or newer {name} release")
            elif any(path.name != ".git" for path in repo.iterdir()):
                raise ValueError(f"Missing metadata in {name}")
            for file in ("PKGBUILD", ".SRCINFO"):
                target = repo / file
                if target.is_symlink():
                    raise ValueError(f"Unexpected symbolic link in {name}")
                target.write_bytes((source / file).read_bytes())
            git(repo, "add", "PKGBUILD", ".SRCINFO")
            git(repo, "commit", "-m", f"chore: update {name} to {tag}-{new[3]}")
            pending.append(repo)
        for repo in pending:
            git(repo, "push", "origin", "HEAD:refs/heads/master")


if __name__ == "__main__":
    if os.environ.get("AUR_PUBLISH_ENABLED") != "true":
        sys.exit("AUR publication is disabled")
    publish(Path(sys.argv[1]), sys.argv[2])
