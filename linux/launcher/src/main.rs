use gitmun_shell_core::Action;
use std::{
    env,
    error::Error,
    fs, io,
    path::PathBuf,
    process::{Command, ExitCode},
};

#[cfg(target_os = "linux")]
mod installer;

fn config_directory() -> Result<PathBuf, Box<dyn Error>> {
    env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute())
        .or_else(|| env::var_os("HOME").map(|home| PathBuf::from(home).join(".config")))
        .ok_or_else(|| "Cannot locate the configuration directory".into())
}

fn executable() -> Result<PathBuf, Box<dyn Error>> {
    let path = if let Some(path) = env::var_os("GITMUN_EXE") {
        PathBuf::from(path)
    } else {
        let config = config_directory()?.join("gitmun-shell/config.toml");
        let contents = match fs::read_to_string(&config) {
            Ok(contents) => contents,
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok("gitmun".into()),
            Err(error) => return Err(format!("{}: {error}", config.display()).into()),
        };
        let table = contents.parse::<toml::Table>()?;
        let value = table
            .get("gitmun")
            .and_then(|entry| entry.get("executable"))
            .and_then(toml::Value::as_str)
            .ok_or("Expected [gitmun] executable in config.toml")?;
        PathBuf::from(value)
    };
    if !path.is_absolute() || !path.is_file() {
        return Err(format!("Expected an existing absolute path to Gitmun: {}. Check GITMUN_EXE or [gitmun] executable in gitmun-shell/config.toml.", path.display()).into());
    }
    Ok(path)
}

#[cfg(unix)]
fn launch(mut command: Command) -> io::Error {
    use std::os::unix::process::CommandExt;
    command.exec()
}

#[cfg(windows)]
fn launch(mut command: Command) -> io::Error {
    match command.spawn() {
        Ok(_) => std::process::exit(0),
        Err(error) => error,
    }
}

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let usage = "Usage: gitmun-shell-core <action> <absolute path>...";
    let (id, targets) = args.split_first().ok_or(usage)?;
    #[cfg(target_os = "linux")]
    if id == "install" || id == "uninstall" {
        return installer::run(id == "install", targets);
    }
    let paths: Vec<_> = targets.iter().map(PathBuf::from).collect();
    let action = Action::ALL
        .into_iter()
        .find(|action| id == action.id())
        .ok_or(usage)?;
    let path = executable()?;
    let command = action.command_for_paths(&path, &paths)?;
    let error = launch(command);
    if path.is_relative() && error.kind() == io::ErrorKind::NotFound {
        return Err("Gitmun was not found. Install Gitmun or set [gitmun] executable in gitmun-shell/config.toml to an AppImage path.".into());
    }
    Err(format!("Cannot launch {}: {}", path.display(), error).into())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("Gitmun: {error}");
            if env::var_os("DBUS_SESSION_BUS_ADDRESS").is_some() {
                drop(
                    Command::new("notify-send")
                        .args(["--", "Gitmun", &error.to_string()])
                        .status(),
                );
            }
            ExitCode::FAILURE
        }
    }
}
