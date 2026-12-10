CREATE TABLE fit_trials (
    pair TEXT PRIMARY KEY,
    relief TEXT NOT NULL REFERENCES reliefs(relief),
    pad TEXT NOT NULL REFERENCES pads(pad),
    measurement TEXT NOT NULL REFERENCES measurements(measurement),
    expected_version INTEGER NOT NULL,
    generation INTEGER NOT NULL DEFAULT 1,
    relief_revision INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL DEFAULT 'verified' CHECK(state IN ('verified','superseded')),
    UNIQUE(relief,pad,measurement)
);
