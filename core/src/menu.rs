use crate::{Action, working_tree};
use std::path::{Path, PathBuf};

#[derive(Default)]
pub(crate) struct Menu {
    pub(crate) folder: Option<PathBuf>,
    same_tree: bool,
    folder_tree: bool,
}

impl Menu {
    pub(crate) fn for_paths<'a>(
        mut paths: impl ExactSizeIterator<Item = &'a Path> + Clone,
    ) -> Self {
        if !paths.clone().all(crate::repository::supported_path) {
            return Self::default();
        }
        let Some(first) = paths.next() else {
            return Self::default();
        };
        let single = paths.len() == 0;
        let same_tree = working_tree(first)
            .is_some_and(|root| paths.all(|path| working_tree(path).as_ref() == Some(&root)));
        let mut menu = Self {
            same_tree,
            ..Self::default()
        };
        if single && let Ok(metadata) = first.symlink_metadata() {
            if metadata.is_symlink() {
                menu.folder = first
                    .canonicalize()
                    .ok()
                    .filter(|path| crate::repository::supported_path(path) && path.is_dir());
                menu.folder_tree = menu.folder.as_deref().and_then(working_tree).is_some();
            } else if metadata.is_dir() {
                menu.folder = Some(first.to_owned());
                menu.folder_tree = same_tree;
            }
        }
        menu
    }

    pub(crate) fn actions(&self) -> impl Iterator<Item = Action> {
        Action::ALL.into_iter().filter(move |action| match action {
            Action::Open | Action::OpenNew | Action::CloneHere | Action::InitHere => {
                self.folder.is_some()
            }
            Action::Add => self.same_tree,
            Action::Update | Action::Commit | Action::Push | Action::Log => self.folder_tree,
        })
    }
}

pub fn action_visible(action: Option<Action>, paths: &[PathBuf]) -> bool {
    Menu::for_paths(paths.iter().map(PathBuf::as_path))
        .actions()
        .any(|item| action.is_none_or(|requested| requested == item))
}

#[cfg(target_os = "linux")]
/// Visits each visible action in menu order. Strings are valid only during the callback.
///
/// # Safety
/// Supply a valid array of count live, nul-terminated paths. The callback must
/// accept context for the duration of this call and must not unwind.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn gitmun_menu_actions(
    paths: *const *const std::ffi::c_char,
    count: usize,
    visit: extern "C" fn(
        *mut std::ffi::c_void,
        *const std::ffi::c_char,
        *const std::ffi::c_char,
        bool,
    ),
    context: *mut std::ffi::c_void,
) {
    use std::{
        ffi::{CStr, CString, OsStr},
        os::unix::ffi::OsStrExt,
    };
    if count == 0 {
        return;
    }
    let paths = unsafe { std::slice::from_raw_parts(paths, count) };
    let paths = paths.iter().map(|path| {
        let bytes = unsafe { CStr::from_ptr(*path) }.to_bytes();
        Path::new(OsStr::from_bytes(bytes))
    });
    for action in Menu::for_paths(paths).actions() {
        let id = CString::new(action.id()).unwrap();
        let label = CString::new(action.label()).unwrap();
        let separator = matches!(action, Action::OpenNew | Action::Log);
        visit(context, id.as_ptr(), label.as_ptr(), separator);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Action::*;

    #[test]
    fn selection_controls_actions_and_order() {
        for (folder, same_tree, expected) in [
            (false, false, vec![]),
            (false, true, vec![Add]),
            (true, false, vec![Open, OpenNew, CloneHere, InitHere]),
            (
                true,
                true,
                vec![
                    Open, OpenNew, Update, Commit, Push, Add, Log, CloneHere, InitHere,
                ],
            ),
        ] {
            assert!(
                Menu {
                    folder: folder.then(PathBuf::new),
                    same_tree,
                    folder_tree: folder && same_tree
                }
                .actions()
                .eq(expected)
            );
        }
        assert!(!action_visible(None, &[]));
        assert!(!action_visible(None, &[PathBuf::from(".")]));
    }

    #[test]
    fn repository_actions_follow_the_selection() {
        let root = std::env::temp_dir().join(format!("gitmun-menu-{}", std::process::id()));
        std::fs::create_dir_all(&root).unwrap();
        let status = std::process::Command::new("git")
            .args(["init", "-q"])
            .arg(&root)
            .status()
            .unwrap();
        assert!(status.success());
        let first = root.join("first.txt");
        let second = root.join("second.txt");
        std::fs::write(&first, "first").unwrap();
        std::fs::write(&second, "second").unwrap();
        assert!(action_visible(
            Some(Action::Update),
            std::slice::from_ref(&root)
        ));
        assert!(!action_visible(
            Some(Action::Update),
            std::slice::from_ref(&first)
        ));
        assert!(action_visible(None, std::slice::from_ref(&first)));
        assert!(action_visible(
            Some(Action::Add),
            &[first.clone(), second.clone()]
        ));
        std::fs::remove_file(&second).unwrap();
        assert!(!action_visible(None, &[first, second]));
        assert!(!action_visible(Some(Action::Add), &[root.join(".git")]));
        std::fs::remove_dir_all(root).unwrap();
    }

    #[cfg(unix)]
    #[test]
    fn directory_links_use_the_target_for_folder_actions_and_the_link_for_add() {
        use std::os::unix::fs::symlink;
        let base = std::env::temp_dir().join(format!("gitmun-links-{}", std::process::id()));
        let source = base.join("source");
        let target = base.join("target");
        let outside = base.join("outside");
        std::fs::create_dir_all(&outside).unwrap();
        for repo in [&source, &target] {
            assert!(
                std::process::Command::new("git")
                    .args(["init", "--quiet"])
                    .arg(repo)
                    .status()
                    .unwrap()
                    .success()
            );
        }
        let link = source.join("link");
        symlink(&target, &link).unwrap();
        assert!(action_visible(Some(Update), std::slice::from_ref(&link)));
        assert!(action_visible(Some(Add), std::slice::from_ref(&link)));
        let command = Update
            .command_for_paths(Path::new("gitmun"), std::slice::from_ref(&link))
            .unwrap();
        assert_eq!(
            command.get_args().last().unwrap(),
            target.canonicalize().unwrap()
        );
        let command = Add
            .command_for_paths(Path::new("gitmun"), std::slice::from_ref(&link))
            .unwrap();
        assert_eq!(command.get_args().last().unwrap(), link);
        let external_link = outside.join("link");
        symlink(&target, &external_link).unwrap();
        assert!(action_visible(
            Some(Update),
            std::slice::from_ref(&external_link)
        ));
        assert!(!action_visible(
            Some(Add),
            std::slice::from_ref(&external_link)
        ));
        std::fs::remove_file(&link).unwrap();
        symlink(&source, &link).unwrap();
        assert!(action_visible(Some(Update), std::slice::from_ref(&link)));
        std::fs::remove_file(&link).unwrap();
        symlink(&outside, &link).unwrap();
        assert!(!action_visible(Some(Update), std::slice::from_ref(&link)));
        assert!(action_visible(Some(Add), std::slice::from_ref(&link)));
        let file = source.join("file");
        std::fs::write(&file, "content").unwrap();
        assert!(action_visible(Some(Add), &[link.clone(), file]));
        std::fs::remove_file(&link).unwrap();
        symlink(source.join("missing"), &link).unwrap();
        assert!(action_visible(Some(Add), std::slice::from_ref(&link)));
        assert!(!action_visible(Some(Open), std::slice::from_ref(&link)));
        std::fs::remove_file(&link).unwrap();
        symlink(&link, &link).unwrap();
        assert!(!action_visible(Some(Open), std::slice::from_ref(&link)));
        assert!(
            Open.command_for_paths(Path::new("gitmun"), std::slice::from_ref(&link))
                .is_err()
        );
        std::fs::remove_dir_all(base).unwrap();
    }

    #[cfg(windows)]
    #[test]
    fn rejects_network_paths_before_inspection() {
        for network in [r"\\server\share\folder", r"\\?\UNC\server\share\folder"] {
            let network = PathBuf::from(network);
            assert!(!crate::repository::supported_path(&network));
            for action in Action::ALL {
                assert!(
                    action
                        .command_for_paths(Path::new("gitmun"), std::slice::from_ref(&network))
                        .is_err()
                );
            }
            assert!(!action_visible(None, std::slice::from_ref(&network)));
            assert!(!action_visible(
                None,
                &[PathBuf::from(r"C:\local"), network]
            ));
        }
        assert!(crate::repository::supported_path(Path::new(r"C:\local")));
        assert!(crate::repository::supported_path(Path::new(
            r"\\?\C:\local"
        )));
    }
}
