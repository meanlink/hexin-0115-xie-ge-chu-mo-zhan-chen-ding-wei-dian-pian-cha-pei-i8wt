CREATE TABLE IF NOT EXISTS demo_manifest (
    fixture TEXT PRIMARY KEY,
    installed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE reliefs (
    relief TEXT PRIMARY KEY,
    case_room TEXT NOT NULL,
    mouth REAL NOT NULL CHECK(mouth>0),
    depth REAL NOT NULL CHECK(depth>0),
    limit_force REAL NOT NULL CHECK(limit_force>0),
    finish TEXT NOT NULL CHECK(finish IN ('cork','felt')),
    revision INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL DEFAULT 'mountable' CHECK(state IN ('mountable','closed'))
);
