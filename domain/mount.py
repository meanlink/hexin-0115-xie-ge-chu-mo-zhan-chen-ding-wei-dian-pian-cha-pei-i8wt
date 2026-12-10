"""试装签单。"""
from domain.inputs import fail, integer, one, rows, text
from domain.fit import pair_still_valid


def mount_spacer(conn, body, role):
    fixing = text(body, 'fixing')
    pair = text(body, 'pair')
    case_room = text(body, 'case_room')
    pair_generation = integer(body, 'pair_generation', 1)
    proof=one(conn,'SELECT f.*,r.case_room FROM fit_trials f JOIN reliefs r USING(relief) WHERE f.pair=?',(pair,))
    if proof['case_room']!=case_room or proof['generation']!=pair_generation or proof['state']!='verified':
        fail('Confirm the current study fit and gallery room',code='stale_fit')
    # 直接复核凭证引用的那份留样：同值复测读数不会让原凭证失效。
    if not pair_still_valid(
        conn, proof['relief'], proof['pad'], proof['measurement'],
        proof['expected_version'], proof['relief_revision'],
    ):
        fail('Current measurements no longer support the fitting',code='fit_invalid')
    # 本班已定下的抽验批处于冻结：即便配合凭证仍有效，该批垫片也一片不得领用。
    from domain.shift import assert_pad_not_held
    assert_pad_not_held(conn, proof['pad'])

    row_id = conn.execute(
        'INSERT INTO mountings (fixing, pair, case_room, pair_generation) VALUES (?, ?, ?, ?)',
        (fixing, pair, case_room, pair_generation,),
    ).lastrowid
    conn.execute('UPDATE pads SET remaining=remaining-1,revision=revision+1 WHERE pad=?',(proof['pad'],))
    recorded = one(
        conn,
        'SELECT fixing, pair, case_room, pair_generation FROM mountings WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def mount_record(conn, body, role):
    fixing = text(body, 'fixing')
    item = one(
        conn,
        'SELECT * FROM mountings WHERE fixing=?',
        (fixing,),
        'Unknown mountings reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def case_mountings(conn, body, role):
    case_room = text(body, 'case_room')

    data = rows(
        conn,
        'SELECT fixing,pair,status FROM mountings WHERE case_room=? ORDER BY fixing  LIMIT 100',
        (case_room,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def active_mountings(conn, body, role):
    case_room = text(body, 'case_room')

    data = rows(
        conn,
        "SELECT fixing,pair FROM mountings WHERE case_room=? AND status='mounted' ORDER BY fixing  LIMIT 100",
        (case_room,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def inspect_mountings(conn, body, role):

    data = rows(
        conn,
        "SELECT fixing,pair,case_room FROM mountings WHERE status='inspect' ORDER BY fixing  LIMIT 100",
        (),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def supplier_exposure(conn, body, role):
    lot = text(body, 'lot')

    data = rows(
        conn,
        'SELECT f.pad,m.fixing,m.status FROM fit_trials f JOIN mountings m USING(pair) JOIN pads p USING(pad) WHERE p.lot=? ORDER BY m.fixing  LIMIT 100',
        (lot,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def replacement_slots(conn, body, role):
    relief = text(body, 'relief')

    data = rows(
        conn,
        "SELECT m.fixing,m.case_room,f.relief FROM mountings m JOIN fit_trials f USING(pair) WHERE status='inspect' AND f.relief=? ORDER BY m.fixing  LIMIT 100",
        (relief,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }


def reinspect_mountings(conn,body,role):
    return {'inspection':expire(conn)}


def expire(conn):
    stale=rows(conn,"""
        SELECT m.fixing,f.pair FROM mountings m JOIN fit_trials f USING(pair)
        JOIN measurements g USING(measurement) JOIN reliefs r USING(relief) JOIN pads p ON p.pad=f.pad
        WHERE m.status='mounted' AND (p.state='recall' OR r.state='closed' OR g.status='discarded'
        OR g.version!=f.expected_version OR r.revision!=f.relief_revision) ORDER BY m.fixing
    """)
    for row in stale:
        conn.execute("UPDATE mountings SET status='inspect' WHERE fixing=?",(row['fixing'],))
        conn.execute("UPDATE fit_trials SET state='superseded',generation=generation+1 WHERE pair=?",(row['pair'],))
    return [x['fixing'] for x in stale]


def mount_footprint(conn, body, role):
    case_room = text(body, 'case_room')

    data = rows(
        conn,
        'SELECT m.fixing,b.pad,b.remaining,b.lot,r.relief FROM mountings m JOIN fit_trials f USING(pair) JOIN pads b USING(pad) JOIN reliefs r USING(relief) WHERE m.case_room=? ORDER BY m.fixing LIMIT 100',
        (case_room,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
