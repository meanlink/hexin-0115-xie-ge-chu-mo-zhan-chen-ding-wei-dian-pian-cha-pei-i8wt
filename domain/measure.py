"""测压和尺寸留样。"""
from domain.inputs import fail, integer, number, one, rows, text


def read_caliper(conn, body, role):
    measurement = text(body, 'measurement')
    pad = text(body, 'pad')
    measured_width = number(body, 'measured_width', 1,200)
    measured_depth = number(body, 'measured_depth', 1,80)
    press_force = number(body, 'press_force', 1,200)
    operator = text(body, 'operator')
    baseline=one(conn,'SELECT * FROM pads WHERE pad=?',(pad,))
    if abs(measured_width-baseline['width'])>2 or abs(measured_depth-baseline['depth'])>2:
        fail('Hold this dimensional reading for recalibration',code='misread_dimensions')

    row_id = conn.execute(
        'INSERT INTO measurements (measurement, pad, measured_width, measured_depth, press_force, operator) VALUES (?, ?, ?, ?, ?, ?)',
        (measurement, pad, measured_width, measured_depth, press_force, operator,),
    ).lastrowid

    recorded = one(
        conn,
        'SELECT measurement, pad, measured_width, measured_depth, press_force, operator FROM measurements WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def measure_record(conn, body, role):
    measurement = text(body, 'measurement')
    item = one(
        conn,
        'SELECT * FROM measurements WHERE measurement=?',
        (measurement,),
        'Unknown measurements reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def sample_history(conn, body, role):
    pad = text(body, 'pad')

    data = rows(
        conn,
        'SELECT measurement,measured_width,measured_depth,press_force FROM measurements WHERE pad=? ORDER BY measurement  LIMIT 100',
        (pad,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def operator_gauges(conn, body, role):
    operator = text(body, 'operator')

    data = rows(
        conn,
        'SELECT measurement,pad,press_force FROM measurements WHERE operator=? ORDER BY measurement  LIMIT 100',
        (operator,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def caliper_bounds(conn, body, role):
    width = number(body, 'width', 1,200)
    depth = number(body, 'depth', 1,80)

    data = rows(
        conn,
        'SELECT pad,measurement FROM measurements WHERE measured_width<=? AND measured_depth<=? ORDER BY measurement  LIMIT 100',
        (width, depth,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def low_force_samples(conn, body, role):
    cap = number(body, 'cap', 1,200)

    data = rows(
        conn,
        "SELECT measurement,pad,press_force FROM measurements WHERE status='calibrated' AND press_force<=? ORDER BY press_force,measurement  LIMIT 100",
        (cap,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def discard_list(conn, body, role):

    data = rows(
        conn,
        "SELECT measurement,pad,version FROM measurements WHERE status='discarded' ORDER BY measurement  LIMIT 100",
        (),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def discard_gauge(conn, body, role):
    measurement = text(body, 'measurement')
    expected_revision = integer(body, 'revision', 1)
    previous = one(
        conn,
        'SELECT * FROM measurements WHERE measurement=?',
        (measurement,),
    )
    if previous['status'] != 'calibrated':
        fail('Current business state does not support this change', code='wrong_state')
    if previous['version'] != expected_revision:
        fail('A newer business revision is already present', code='stale_revision')

    conn.execute(
        'UPDATE measurements SET status=?, version=version+1 WHERE measurement=?',
        ('discarded', measurement),
    )

    return dict(one(
        conn,
        'SELECT measurement, status, version FROM measurements WHERE measurement=?',
        (measurement,),
    ))
