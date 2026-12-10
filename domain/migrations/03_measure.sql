CREATE TABLE measurements (
    measurement TEXT PRIMARY KEY,
    pad TEXT NOT NULL REFERENCES pads(pad),
    measured_width REAL NOT NULL,
    measured_depth REAL NOT NULL,
    press_force REAL NOT NULL CHECK(press_force>0),
    operator TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'calibrated' CHECK(status IN ('calibrated','discarded'))
);
