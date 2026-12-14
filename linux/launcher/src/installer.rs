use rustix::fs::{Access, access};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    env,
    error::Error,
    ffi::OsString,
    fs,
    io::Write,
    os::unix::fs::PermissionsExt,
    path::{Path, PathBuf},
    process::Command,
};
use tempfile::NamedTempFile;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Manifest = BTreeMap<PathBuf, String>;

fn unchanged(path: &Path, previous: Option<&String>) -> Result<bool> {
    Ok(path.is_file() && !path.is_symlink() && previous == Some(&digest(&fs::read(path)?)))
}

fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn write(path: &Path, bytes: &[u8], mode: u32) -> Result<()> {
    let directory = path.parent().unwrap();
    fs::create_dir_all(directory)?;
    let mut file = NamedTempFile::new_in(directory)?;
    file.write_all(bytes)?;
    file.as_file()
        .set_permissions(fs::Permissions::from_mode(mode))?;
    file.persist(path)?;
    Ok(())
}

fn save_manifest(record: &Path, owned: &Manifest) -> Result<()> {
    if !owned.is_empty() {
        write(record, &serde_json::to_vec_pretty(owned)?, 0o600)?;
    } else if record.try_exists()? {
        fs::remove_file(record)?;
    }
    Ok(())
}

fn plugin(source: &Path, archive: bool) -> Result<Vec<u8>> {
    let temporary;
    let mut configure = Command::new("cmake");
    let build = if archive {
        temporary = tempfile::tempdir()?;
        configure.arg("-DCMAKE_BUILD_TYPE=Release");
        temporary.path().to_owned()
    } else {
        source.join("../target/kde")
    };
    if !configure
        .arg("-S")
        .arg(source.join("kde"))
        .arg("-B")
        .arg(&build)
        .status()?
        .success()
        || !Command::new("cmake")
            .arg("--build")
            .arg(&build)
            .args(["--target", "gitmunmenu"])
            .status()?
            .success()
    {
        return Err("Cannot build the Dolphin plugin".into());
    }
    Ok(fs::read(build.join("gitmunmenu.so"))?)
}

fn executable(path: &Path) -> bool {
    path.is_absolute() && path.is_file() && access(path, Access::EXEC_OK).is_ok()
}

fn configuration(gitmun: Option<OsString>) -> Result<Option<Vec<u8>>> {
    let mut contents = None;
    let target = if let Some(value) = gitmun {
        let path = std::path::absolute(value)?;
        let quoted = toml::Value::String(
            path.to_str()
                .ok_or("Expected a UTF-8 executable path")?
                .into(),
        );
        contents = Some(format!("[gitmun]\nexecutable = {quoted}\n").into_bytes());
        path
    } else {
        super::executable()?
    };
    let available = if target.is_absolute() {
        executable(&target)
    } else {
        env::split_paths(&env::var_os("PATH").unwrap_or_default())
            .any(|dir| executable(&dir.join(&target)))
    };
    if !available {
        return Err("Gitmun is unavailable. Supply --gitmun /path/to/executable.".into());
    }

    Ok(contents)
}

pub fn run(install: bool, args: &[OsString]) -> Result<()> {
    let (mut kde, mut gnome) = (false, false);
    let mut gitmun = env::var_os("GITMUN_EXE");
    let mut options = args.iter();
    while let Some(option) = options.next() {
        match option.to_str() {
            Some("--kde") => kde = true,
            Some("--gnome") => gnome = true,
            Some("--all") => (kde, gnome) = (true, true),
            Some("--gitmun") => {
                gitmun = Some(
                    options
                        .next()
                        .ok_or("Expected a Gitmun executable")?
                        .clone(),
                )
            }
            Some(value) if value.starts_with("--gitmun=") => gitmun = Some(value[9..].into()),
            Some("--help" | "-h") => {
                println!(
                    "Usage: gitmun-shell-core <install|uninstall> [--kde] [--gnome] [--all] [--gitmun EXECUTABLE]"
                );
                return Ok(());
            }
            _ => return Err(format!("Unknown option: {}", option.to_string_lossy()).into()),
        }
    }
    if !kde && !gnome {
        for desktop in env::var("XDG_CURRENT_DESKTOP")
            .unwrap_or_default()
            .split(':')
        {
            kde |= desktop.eq_ignore_ascii_case("kde");
            gnome |= desktop.eq_ignore_ascii_case("gnome");
        }
    }
    if !kde && !gnome {
        return Err("Select --kde, --gnome or --all.".into());
    }

    apply(install, kde, gnome, gitmun)
}

fn apply(install: bool, kde: bool, gnome: bool, gitmun: Option<OsString>) -> Result<()> {
    let home = PathBuf::from(env::var_os("HOME").ok_or("Cannot locate home directory")?);
    if !home.is_absolute() {
        return Err("Expected an absolute home directory".into());
    }
    let data = env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .unwrap_or_else(|| home.join(".local/share"));
    let config_directory = super::config_directory()?;
    let config = config_directory.join("gitmun-shell/config.toml");
    let state = data.join("gitmun-shell");
    let record = state.join("installed.json");
    let journal = state.join("pending.json");
    let launcher = home.join(".local/bin/gitmun-shell-core");
    let icon = data.join("icons/hicolor/32x32/apps/gitmun-shell.png");
    let lib = home.join(".local/lib/gitmun-shell");
    let library = lib.join("libgitmun_shell_core.so");
    let dolphin = lib.join("plugins/kf6/kfileitemaction/gitmunmenu.so");
    let plasma = config_directory.join("plasma-workspace/env/gitmun-shell.sh");
    let nautilus = data.join("nautilus-python/extensions/gitmun.py");
    fs::create_dir_all(&state)?;
    let lock = fs::File::open(&state)?;
    match lock.try_lock() {
        Ok(()) => {}
        Err(fs::TryLockError::WouldBlock) => {
            return Err("Another Gitmun Shell installation or removal is running.".into());
        }
        Err(fs::TryLockError::Error(error)) => return Err(error.into()),
    }
    for path in [&record, &journal] {
        if path.is_symlink() || (path.try_exists()? && !path.is_file()) {
            return Err(format!("Expected a regular file: {}", path.display()).into());
        }
    }
    let mut owned: Manifest = if journal.try_exists()? {
        let (mut previous, intended): (Manifest, Manifest) =
            serde_json::from_slice(&fs::read(&journal)?)?;
        // A stopped upgrade can leave a mixture of old and new files.
        for (path, checksum) in intended {
            if unchanged(&path, Some(&checksum))? {
                previous.insert(path, checksum);
            } else if !unchanged(&path, previous.get(&path))? {
                previous.remove(&path);
            }
        }
        save_manifest(&record, &previous)?;
        fs::remove_file(&journal)?;
        previous
    } else if record.try_exists()? {
        serde_json::from_slice(&fs::read(&record)?)?
    } else {
        Manifest::new()
    };

    if install {
        let mut files = Vec::new();
        if let Some(contents) = configuration(gitmun)? {
            files.push((&config, contents, 0o600));
        }
        let binary = env::current_exe()?;
        let directory = binary.parent().unwrap();
        let archive = directory.join("gitmun-shell.png").is_file();
        let (source, detector) = if archive {
            (
                directory.to_owned(),
                directory.join("libgitmun_shell_core.so"),
            )
        } else {
            (
                directory.join("../../linux"),
                directory.join("deps/libgitmun_shell_core.so"),
            )
        };
        files.push((&launcher, fs::read(&binary)?, 0o755));
        files.push((&icon, fs::read(source.join("gitmun-shell.png"))?, 0o644));
        files.push((&library, fs::read(detector)?, 0o644));
        if kde {
            files.push((&dolphin, plugin(&source, archive)?, 0o755));
            files.push((&plasma, b"export QT_PLUGIN_PATH=\"$HOME/.local/lib/gitmun-shell/plugins${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}\"\n".to_vec(), 0o644));
        }
        if gnome {
            files.push((&nautilus, fs::read(source.join("gnome/gitmun.py"))?, 0o644));
        }
        let mut intended = Manifest::new();
        for (path, bytes, _) in &files {
            if (path.is_symlink() || path.try_exists()?) && !unchanged(path, owned.get(*path))? {
                return Err(format!(
                    "Refusing to overwrite an unmanaged or modified file: {}",
                    path.display()
                )
                .into());
            }
            fs::create_dir_all(path.parent().unwrap())?;
            intended.insert((*path).clone(), digest(bytes));
        }
        write(&journal, &serde_json::to_vec(&(&owned, &intended))?, 0o600)?;
        for (path, bytes, mode) in files {
            write(path, &bytes, mode)?;
            println!("Installed {}", path.display());
        }
        owned.extend(intended);
        save_manifest(&record, &owned)?;
        fs::remove_file(&journal)?;
        if kde {
            println!("Sign out and back in to load the Dolphin plugin.");
        }
    } else {
        let mut paths = Vec::new();
        if kde {
            paths.extend([&dolphin, &plasma]);
        }
        if gnome {
            paths.push(&nautilus);
        }
        if (kde || !owned.contains_key(&dolphin)) && (gnome || !owned.contains_key(&nautilus)) {
            paths.extend([&launcher, &config, &icon, &library]);
        }
        for path in paths {
            let Some(previous) = owned.remove(path) else {
                continue;
            };
            if !path.is_symlink() && !path.try_exists()? {
                continue;
            }
            if !unchanged(path, Some(&previous))? {
                println!("Preserved modified file {}", path.display());
            } else {
                fs::remove_file(path)?;
                println!("Removed {}", path.display());
            }
        }
        save_manifest(&record, &owned)?;
    }
    if gnome {
        println!("Restart Nautilus to load the change. The nautilus-python extension is required.");
    }
    Ok(())
}
