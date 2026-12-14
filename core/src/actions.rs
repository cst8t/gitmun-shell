#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Open,
    OpenNew,
    Update,
    Commit,
    Push,
    Add,
    Log,
    CloneHere,
    InitHere,
}

impl Action {
    pub const ALL: [Self; 9] = [
        Self::Open,
        Self::OpenNew,
        Self::Update,
        Self::Commit,
        Self::Push,
        Self::Add,
        Self::Log,
        Self::CloneHere,
        Self::InitHere,
    ];

    pub fn id(self) -> &'static str {
        match self {
            Self::Open => "open",
            Self::OpenNew => "open-new",
            Self::Update => "update",
            Self::Commit => "commit",
            Self::Push => "push",
            Self::Add => "add",
            Self::Log => "log",
            Self::CloneHere => "clone-here",
            Self::InitHere => "init-here",
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            Self::Open => "Open Repository in Gitmun",
            Self::OpenNew => "Open Repository in New Window",
            Self::Update => "Update…",
            Self::Commit => "Commit…",
            Self::Push => "Push…",
            Self::Add => "Add",
            Self::Log => "Show Commit Log",
            Self::CloneHere => "Clone Repository Here…",
            Self::InitHere => "Initialise Repository Here",
        }
    }
}
