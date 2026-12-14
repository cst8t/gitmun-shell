use crate::Action;
use std::{
    io,
    path::{Path, PathBuf},
    process::Command,
};

impl Action {
    pub fn command_for_paths(self, executable: &Path, paths: &[PathBuf]) -> io::Result<Command> {
        let menu = crate::menu::Menu::for_paths(paths.iter().map(PathBuf::as_path));
        if !menu.actions().any(|action| action == self) {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        let args: &[&str] = match self {
            Self::Open => &["--reuse-window", "open"],
            Self::OpenNew => &["--new-window", "open"],
            Self::CloneHere => &["--reuse-window", "clone", "--parent"],
            Self::Update | Self::Commit | Self::Push | Self::Add | Self::Log => {
                &["--reuse-window", self.id()]
            }
            Self::InitHere => &["--reuse-window", "init"],
        };
        let mut command = Command::new(executable);
        command.args(args);
        if self == Self::Add {
            command.args(paths);
        } else {
            command.arg(menu.folder.unwrap());
        }
        Ok(command)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ffi::OsStr;

    #[test]
    fn each_action_passes_one_directory_argument() {
        let path = std::env::current_dir().unwrap();
        for (action, args) in [
            (Action::Open, &["--reuse-window", "open"][..]),
            (Action::OpenNew, &["--new-window", "open"][..]),
            (
                Action::CloneHere,
                &["--reuse-window", "clone", "--parent"][..],
            ),
            (Action::InitHere, &["--reuse-window", "init"][..]),
        ] {
            let cmd = action
                .command_for_paths(Path::new("gitmun"), std::slice::from_ref(&path))
                .unwrap();
            assert_eq!(cmd.get_program(), "gitmun");
            assert!(
                cmd.get_args()
                    .eq(args.iter().map(OsStr::new).chain([path.as_os_str()]))
            );
        }
    }

    #[test]
    fn refuses_relative_and_non_directory_targets() {
        let exe = std::env::current_exe().unwrap();
        for target in [Path::new("."), exe.as_path()] {
            assert!(
                Action::InitHere
                    .command_for_paths(&exe, &[target.to_owned()])
                    .is_err()
            );
        }
    }
}
