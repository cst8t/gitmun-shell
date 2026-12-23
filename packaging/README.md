# Linux package maintenance

The RPM and Debian recipes target x86-64. Local builds require no OBS
project or credentials. Both formats include the project licence.

## Build from a committed revision

Run from the repository root with Git, Cargo, GNU tar, xz, CMake and Docker.
Use a fresh output directory for each revision. HEAD uses the development
version. Supply a local tag such as `v1.2.3` instead for release versioning.
The scripts archive committed sources, including both Rust workspace members
used by Linux and the Explorer crate required for workspace resolution.

```sh
cargo fetch --locked
python3 -m unittest discover -s scripts/obs/tests -v
scripts/obs/build-offline-source-inputs.sh target/inputs HEAD
for distro in debian fedora; do
    scripts/obs/test-packages.sh "$distro" target/inputs "target/$distro"
    scripts/obs/test-installation.sh "$distro" "target/$distro"
done
```

To test an upgrade, pass an older binary directory as the third argument
to `test-installation.sh`. This installs GNOME first, checks Dolphin is absent,
installs KDE and upgrades all three packages together. The two-argument
test starts with KDE instead. Both verify the shared library through the
installed Nautilus bindings, remove each adapter and check user files survive.

Cargo vendoring uses the root lockfile. The manual source preparation step
supplies both archives, so the OBS service list is empty. Containers fetch
system dependencies, then Cargo compiles offline. Debian 13 uses backports
for Rust 1.89 or later. To check without a populated Cargo cache, unpack
the source archive, enter its root, and run the following with absolute
paths for the vendor archive and staging directory.

```sh
tar -xJf /path/to/vendor.tar.xz
cmake -S linux -B build -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib64
CARGO_NET_OFFLINE=true CARGO_HOME="$PWD/empty-cache" cmake --build build
DESTDIR="$PWD/stage" cmake --install build
```

Set `BUILD_CORE`, `BUILD_KDE` or `BUILD_GNOME` to OFF to omit a component.
Use the distribution library directory and, where necessary, override
`GITMUN_SHELL_KDE_PLUGIN_DIR` with the full KF6 file item action directory.
The Debian recipe uses the host multiarch tuple.

## Before enabling publication

1. Confirm the source and icon redistribution rights.
   Verify a compatible Gitmun release is available. Keep Gitmun suggested.
2. Use only `home:cst8t:gitmun/gitmun-shell`.
   Explicitly disable the AppImage repository in the package build flags.
   Keep unaudited targets disabled. Do not change the shared project metadata.
3. Check Rust, Qt 6, KF6, Dolphin and Nautilus Python bindings on Tumbleweed,
   Slowroll, Leap 16.0 and 15.6, Fedora 44 and Rawhide, Debian 13 and Testing,
   and Ubuntu 26.04. Leap 15.6 builds only core and GNOME because KF6 is unavailable.
   For one-adapter builds use RPM `--without kde` or
   `--without gnome`, or Debian build profile `pkg.gitmun-shell.nokde` or
   `pkg.gitmun-shell.nognome`. Record the retained adapter in
   `SINGLE_ADAPTER_TARGETS` in the readiness checker. Disable targets with neither.
4. Test clean installs and upgrades on native desktops. Verify both file managers
   with Gitmun closed and running, native and AppImage builds, local folders,
   backgrounds, symlinks, multi-selection and mixed repositories. Use disposable
   repositories for Add and Initialise. Check remote URLs are excluded, take
   menu screenshots and verify both removal orders and reinstallation.
5. Configure repository secrets `OBS_APIURL`, `OBS_USERNAME`, `OBS_PASSWORD`
   and set the repository variable `OBS_PUBLISH_ENABLED=true` only after
   validation. Keep a copy of the workflow's source inputs for recovery.

A release tag runs standalone and package builds independently. Publication
requires both builds and a published GitHub release. To retry, manually run
the workflow **on the original tag**. It checks the existing release, skips
unchanged OBS submissions and waits for the matching build history and
published binaries. Investigate blocked targets in OBS before retrying.
The default poll interval is 60 seconds and the timeout is six hours.
For recovery, disable publication and review the previous OBS source revision
and saved inputs before restoring the Shell package. Never roll back Gitmun
or the shared project as part of a Shell retry.

## Arch Linux and the AUR

Each directory in `packaging/aur` contains a standalone x86-64 PKGBUILD.
Build `gitmun-shell-core` first. Each adapter requires the same upstream
version of core and can have its own packaging revision. Gitmun is optional
so users can configure an AppImage. Neither adapter builds the other desktop.

With Docker running, use a fresh output directory for each run:

```sh
python3 -m unittest discover -s scripts/aur -v
scripts/aur/build.sh HEAD target/aur-development
```

Branch and pull request builds use a local archive of HEAD labelled 0.0.0
for testing only. To reproduce a release build, check out the release tag
and pass it instead of HEAD. The script verifies the GitHub source archive's
commit against HEAD and sets the version and SHA-256 checksum in each copy
of the recipe. Keep `pkgrel=1` for new upstream releases.

Each fresh Arch container installs the declared dependencies, builds as
an unprivileged user, installs the package and checks its files. The output
includes binary packages for local testing. Tag runs upload only the three
PKGBUILD and .SRCINFO pairs as the `aur-recipes` workflow artefact.

### AUR publication

Publication is disabled unless the repository variable `AUR_PUBLISH_ENABLED`
is `true`. The [Load secrets from 1Password](https://github.com/marketplace/actions/load-secrets-from-1password)
action supplies credentials only to the publishing step.

1. Create an SSH Key item in a dedicated 1Password vault. Register the
   public key with the AUR account that maintains all three packages.
   Use a key suitable for unattended publishing. Add two text fields,
   `username` and `email`, for the public Git commit identity.
2. Create a 1Password service account with read-only access to that vault
   alone. Store its token in the GitHub Actions secret `OP_SERVICE_ACCOUNT_TOKEN`.
3. Set the GitHub Actions secret `OP_AUR_ITEM` to `vault/item`. Vault and
   item IDs also work. Omit the `op://` prefix and field name. The action
   requests the private key in OpenSSH format.
4. Review the tag artefact and verify the host key in `scripts/aur/known_hosts`
   before enabling publication. Keep the switch in GitHub so disabled runs
   never request credentials from 1Password.

Publication requires successful standalone and Arch builds and a published
GitHub release. It runs independently of OBS. The publisher checks all
three repositories before pushing core, KDE and GNOME in order. A network
failure can leave some packages updated. Retry the workflow on the same
tag to skip identical recipes and finish the remaining pushes. A changed
recipe at the same version and revision, or a newer AUR version, stops
publication before any pushes. Investigate the remote history before retrying.
