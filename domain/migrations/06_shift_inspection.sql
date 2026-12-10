-- 开班回弹抽检：低压力（压力<=50）款号台账与按班号唯一的抽验批记录。
-- 留样可对同一款反复复测达数万份，但占比分母是“款号”而不是留样行数；
-- 台账每款一行，由 measurements 上的触发器随留样写入/作废自动维护，
-- 使 100 次连查的占比与拟抽批号始终走小表，满足 3 毫秒延迟契约。

CREATE INDEX IF NOT EXISTS idx_measurements_pad ON measurements(pad);
CREATE INDEX IF NOT EXISTS idx_measurements_low_candidate
    ON measurements(status, press_force, pad);

-- 每一个在压力上限内仍有有效留样的款（pad）一行；sample_count 为其有效低压力留样份数。
CREATE TABLE IF NOT EXISTS shift_style_summary (
    pad TEXT PRIMARY KEY REFERENCES pads(pad),
    lot TEXT NOT NULL,
    pressure REAL NOT NULL,
    sample_count INTEGER NOT NULL DEFAULT 0 CHECK(sample_count >= 0)
);

-- 同一班号只能定下一个抽验批：UNIQUE 主键保证两名检验员并发提交也只落一行。
CREATE TABLE IF NOT EXISTS shift_inspections (
    shift_no TEXT PRIMARY KEY,
    selected_lot TEXT NOT NULL,
    decision_rule TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','released')),
    submitted_by TEXT,
    request_digest TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 迁移首次应用时回填既有留样（例如直接灌入的 32768 份历史留样）。
INSERT INTO shift_style_summary(pad, lot, pressure, sample_count)
SELECT m.pad, p.lot, MIN(m.press_force), COUNT(*)
FROM measurements m JOIN pads p USING(pad)
WHERE m.status = 'calibrated' AND m.press_force <= 50
GROUP BY m.pad, p.lot;

CREATE TRIGGER IF NOT EXISTS trg_shift_meas_ai AFTER INSERT ON measurements
FOR EACH ROW
WHEN NEW.status = 'calibrated' AND NEW.press_force <= 50
BEGIN
    INSERT INTO shift_style_summary(pad, lot, pressure, sample_count)
    SELECT NEW.pad, p.lot, NEW.press_force, 1
    FROM pads p WHERE p.pad = NEW.pad
    ON CONFLICT(pad) DO UPDATE SET sample_count = shift_style_summary.sample_count + 1;
END;

CREATE TRIGGER IF NOT EXISTS trg_shift_meas_ad AFTER DELETE ON measurements
FOR EACH ROW
WHEN OLD.status = 'calibrated' AND OLD.press_force <= 50
BEGIN
    UPDATE shift_style_summary SET sample_count = sample_count - 1 WHERE pad = OLD.pad;
END;

CREATE TRIGGER IF NOT EXISTS trg_shift_meas_au_dec AFTER UPDATE ON measurements
FOR EACH ROW
WHEN OLD.status = 'calibrated' AND OLD.press_force <= 50
 AND NOT (NEW.status = 'calibrated' AND NEW.press_force <= 50)
BEGIN
    UPDATE shift_style_summary SET sample_count = sample_count - 1 WHERE pad = OLD.pad;
END;

CREATE TRIGGER IF NOT EXISTS trg_shift_meas_au_inc AFTER UPDATE ON measurements
FOR EACH ROW
WHEN NOT (OLD.status = 'calibrated' AND OLD.press_force <= 50)
 AND NEW.status = 'calibrated' AND NEW.press_force <= 50
BEGIN
    INSERT INTO shift_style_summary(pad, lot, pressure, sample_count)
    SELECT NEW.pad, p.lot, NEW.press_force, 1
    FROM pads p WHERE p.pad = NEW.pad
    ON CONFLICT(pad) DO UPDATE SET sample_count = shift_style_summary.sample_count + 1;
END;
