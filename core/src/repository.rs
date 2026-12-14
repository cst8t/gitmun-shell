use std::{
    fs,
    path::{Path, PathBuf},
};

fn line(path: &Path) -> Option<String> {
    let metadata = path.symlink_metadata().ok()?;
    if !metadata.is_file() || metadata.len() > 8192 {
        return None;
    }
    let value = fs::read_to_string(path).ok()?;
    Some(value.trim_end_matches(['\r', '\n']).to_owned())
}

pub(crate) fn supported_path(path: &Path) -> bool {
    #[cfg(windows)]
    if matches!(path.components().next(), Some(std::path::Component::Prefix(prefix)) if matches!(prefix.kind(), std::path::Prefix::UNC(..) | std::path::Prefix::VerbatimUNC(..)))
    {
        return false;
    }
    path.is_absolute()
}

pub fn working_tree(path: &Path) -> Option<PathBuf> {
    if !supported_path(path) || path.components().any(|part| part.as_os_str() == ".git") {
        return None;
    }
    let metadata = path.symlink_metadata().ok()?;
    let directory = if metadata.is_dir() {
        path
    } else if metadata.is_file() || metadata.is_symlink() {
        path.parent()?
    } else {
        return None;
    };
    let directory = directory.canonicalize().ok()?;
    if !supported_path(&directory) {
        return None;
    }
    if directory
        .components()
        .any(|part| part.as_os_str() == ".git")
    {
        return None;
    }
    for root in directory.ancestors() {
        let marker = root.join(".git");
        let metadata = match marker.symlink_metadata() {
            Ok(metadata) => metadata,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                if root.join("HEAD").is_file()
                    && root.join("objects").is_dir()
                    && root.join("refs").is_dir()
                {
                    return None;
                }
                continue;
            }
            Err(_) => return None,
        };
        let git = if metadata.is_dir() {
            marker
        } else {
            root.join(line(&marker)?.strip_prefix("gitdir: ")?)
        };
        let head = line(&git.join("HEAD"))?;
        if !(head
            .strip_prefix("ref: refs/")
            .is_some_and(|name| !name.is_empty() && !name.contains(char::is_whitespace))
            || matches!(head.len(), 40 | 64) && head.bytes().all(|byte| byte.is_ascii_hexdigit()))
        {
            return None;
        }
        let common = git.join("commondir");
        let common = if common.try_exists().ok()? {
            git.join(line(&common)?)
        } else {
            git
        };
        return (common.join("objects").is_dir() && common.join("refs").is_dir())
            .then(|| root.to_owned());
    }
    None
}
