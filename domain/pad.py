"""垫片料批。"""
from domain.inputs import fail, integer, number, one, rows, text


def receive_pads(conn, body, role):
    pad = text(body, 'pad')
    lot = text(body, 'lot')
    width = number(body, 'width', 1,200)
    depth = number(body, 'depth', 1,80)
    stiffness = number(body, 'stiffness', 1,200)
    finish = text(body, 'finish')
    remaining = integer(body, 'remaining', 1,1000)
    if finish not in ('cork','felt'):
        fail('Use supplier finish code',400,'invalid_finish')

    row_id = conn.execute(
        'INSERT INTO pads (pad, lot, width, depth, stiffness, finish, remaining) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (pad, lot, width, depth, stiffness, finish, remaining,),
    ).lastrowid

    recorded = one(
        conn,
        'SELECT pad, lot, width, depth, stiffness, finish, remaining FROM pads WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def pad_record(conn, body, role):
    pad = text(body, 'pad')
    item = one(
        conn,
        'SELECT * FROM pads WHERE pad=?',
        (pad,),
        'Unknown pads reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def lot_pads(conn, body, role):
    lot = text(body, 'lot')

    data = rows(
        conn,
        'SELECT pad,remaining,width,depth FROM pads WHERE lot=? ORDER BY pad  LIMIT 100',
        (lot,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def reachable_by_depth(conn, body, role):
    lo = number(body, 'lo', 1,80)
    hi = number(body, 'hi', 1,80)

    data = rows(
        conn,
        'SELECT pad,depth FROM pads WHERE depth BETWEEN ? AND ? AND remaining>0 ORDER BY depth,pad  LIMIT 100',
        (lo, hi,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def finish_qty(conn, body, role):
    lot = text(body, 'lot')

    data = rows(
        conn,
        'SELECT finish,sum(remaining) free FROM pads WHERE lot=? GROUP BY finish ORDER BY finish  LIMIT 100',
        (lot,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def squish_ranges(conn, body, role):
    max_stiffness = number(body, 'max_stiffness', 1,200)

    data = rows(
        conn,
        'SELECT pad,stiffness,finish FROM pads WHERE stiffness<? ORDER BY stiffness,pad  LIMIT 100',
        (max_stiffness,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def recall_queue(conn, body, role):

    data = rows(
        conn,
        "SELECT lot,pad,remaining FROM pads WHERE state='recall' ORDER BY lot,pad  LIMIT 100",
        (),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def recall_pads(conn, body, role):
    pad = text(body, 'pad')
    expected_revision = integer(body, 'revision', 1)
    previous = one(
        conn,
        'SELECT * FROM pads WHERE pad=?',
        (pad,),
    )
    if previous['state'] != 'useful':
        fail('Current business state does not support this change', code='wrong_state')
    if previous['revision'] != expected_revision:
        fail('A newer business revision is already present', code='stale_revision')

    conn.execute(
        'UPDATE pads SET state=?, revision=revision+1 WHERE pad=?',
        ('recall', pad),
    )

    return dict(one(
        conn,
        'SELECT pad, state, revision FROM pads WHERE pad=?',
        (pad,),
    ))
