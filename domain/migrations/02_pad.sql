CREATE TABLE pads (
    pad TEXT PRIMARY KEY,
    lot TEXT NOT NULL,
    width REAL NOT NULL CHECK(width>0),
    depth REAL NOT NULL CHECK(depth>0),
    stiffness REAL NOT NULL CHECK(stiffness>0),
    finish TEXT NOT NULL CHECK(finish IN ('felt','cork')),
    remaining INTEGER NOT NULL CHECK(remaining>=0),
    revision INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL DEFAULT 'useful' CHECK(state IN ('useful','recall'))
);
