"""触摸展件接口。"""
from domain.inputs import fail, integer, number, one, rows, text


def register_relief(conn, body, role):
    relief = text(body, 'relief')
    case_room = text(body, 'case_room')
    mouth = number(body, 'mouth', 1,200)
    depth = number(body, 'depth', 1,80)
    limit_force = number(body, 'limit_force', 10,200)
    finish = text(body, 'finish')
    if finish not in ('cork','felt'):
        fail('Select an assembly surface type',400,'invalid_finish')

    row_id = conn.execute(
        'INSERT INTO reliefs (relief, case_room, mouth, depth, limit_force, finish) VALUES (?, ?, ?, ?, ?, ?)',
        (relief, case_room, mouth, depth, limit_force, finish,),
    ).lastrowid

    recorded = one(
        conn,
        'SELECT relief, case_room, mouth, depth, limit_force, finish FROM reliefs WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def relief_record(conn, body, role):
    relief = text(body, 'relief')
    item = one(
        conn,
        'SELECT * FROM reliefs WHERE relief=?',
        (relief,),
        'Unknown reliefs reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def case_reliefs(conn, body, role):
    case_room = text(body, 'case_room')

    data = rows(
        conn,
        'SELECT relief,mouth,depth FROM reliefs WHERE case_room=? ORDER BY relief  LIMIT 100',
        (case_room,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def finish_conflicts(conn, body, role):
    case_room = text(body, 'case_room')
    finish = text(body, 'finish')

    data = rows(
        conn,
        'SELECT relief,finish FROM reliefs WHERE case_room=? AND finish<>? ORDER BY relief  LIMIT 100',
        (case_room, finish,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def pressure_windows(conn, body, role):
    ceiling = number(body, 'ceiling', 10,200)

    data = rows(
        conn,
        'SELECT relief,limit_force FROM reliefs WHERE limit_force<=? ORDER BY limit_force,relief  LIMIT 100',
        (ceiling,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def closed_reliefs(conn, body, role):
    case_room = text(body, 'case_room')

    data = rows(
        conn,
        "SELECT relief,revision FROM reliefs WHERE state='closed' AND case_room=? ORDER BY relief  LIMIT 100",
        (case_room,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def throats(conn, body, role):
    low = number(body, 'low', 1,200)
    high = number(body, 'high', 1,200)

    data = rows(
        conn,
        'SELECT relief,depth FROM reliefs WHERE mouth BETWEEN ? AND ? ORDER BY mouth,relief  LIMIT 100',
        (low, high,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def retire_relief(conn, body, role):
    relief = text(body, 'relief')
    expected_revision = integer(body, 'revision', 1)
    previous = one(
        conn,
        'SELECT * FROM reliefs WHERE relief=?',
        (relief,),
    )
    if previous['state'] != 'mountable':
        fail('Current business state does not support this change', code='wrong_state')
    if previous['revision'] != expected_revision:
        fail('A newer business revision is already present', code='stale_revision')

    conn.execute(
        'UPDATE reliefs SET state=?, revision=revision+1 WHERE relief=?',
        ('closed', relief),
    )

    return dict(one(
        conn,
        'SELECT relief, state, revision FROM reliefs WHERE relief=?',
        (relief,),
    ))
