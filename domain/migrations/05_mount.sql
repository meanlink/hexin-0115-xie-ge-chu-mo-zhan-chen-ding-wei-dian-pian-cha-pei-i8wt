CREATE TABLE mountings (
    fixing TEXT PRIMARY KEY,
    pair TEXT NOT NULL UNIQUE REFERENCES fit_trials(pair),
    case_room TEXT NOT NULL,
    pair_generation INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'mounted' CHECK(status IN ('mounted','inspect')),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
