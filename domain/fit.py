"""留缝适配检索。"""
from domain.inputs import fail, integer, one, rows, text


def pair_still_valid(conn, relief, pad, measurement, expected_version, relief_revision):
    """按凭证引用的那份留样直接复核，不依赖是否又有更新的同值复测读数。

    原留样仍有效（未作废/封存、版次未变）且三个硬筛仍成立时，
    原配合凭证即可继续试装——即使同一垫款后来又照原数复测过很多遍。
    """
    item = conn.execute('SELECT * FROM reliefs WHERE relief=?', (relief,)).fetchone()
    gauge = conn.execute('SELECT * FROM measurements WHERE measurement=?', (measurement,)).fetchone()
    stock = conn.execute('SELECT * FROM pads WHERE pad=?', (pad,)).fetchone()
    if item is None or gauge is None or stock is None:
        return False
    if item['state'] != 'mountable' or item['revision'] != relief_revision:
        return False
    if gauge['status'] != 'calibrated' or gauge['version'] != expected_version:
        return False
    if gauge['pad'] != pad or stock['state'] != 'useful' or stock['remaining'] <= 0:
        return False
    if stock['finish'] != item['finish']:
        return False
    if gauge['press_force'] > item['limit_force']:
        return False
    if abs(gauge['measured_width'] - item['mouth']) > 1:
        return False
    if gauge['measured_depth'] > item['depth'] or item['depth'] - gauge['measured_depth'] > 5:
        return False
    return True


def prove_fit(conn, body, role):
    pair = text(body, 'pair')
    relief = text(body, 'relief')
    pad = text(body, 'pad')
    measurement = text(body, 'measurement')
    expected_version = integer(body, 'expected_version', 1)
    item = one(conn, 'SELECT * FROM reliefs WHERE relief=?', (relief,))
    gauge = one(
        conn,
        'SELECT * FROM measurements WHERE measurement=?',
        (measurement,),
        'Unknown measurements reference',
    )
    # 原留样仍有效即可凭原证试装；是否存在更新的复测读数不影响该凭证。
    if (
        gauge['pad'] != pad
        or gauge['status'] != 'calibrated'
        or gauge['version'] != expected_version
        or not pair_still_valid(
            conn, relief, pad, measurement, expected_version, item['revision'],
        )
    ):
        fail('No calibrated pairing under the current exhibit constraints', code='fit_invalid')

    row_id = conn.execute(
        'INSERT INTO fit_trials (pair, relief, pad, measurement, expected_version) VALUES (?, ?, ?, ?, ?)',
        (pair, relief, pad, measurement, expected_version,),
    ).lastrowid
    conn.execute('UPDATE fit_trials SET relief_revision=? WHERE pair=?', (item['revision'], pair))
    recorded = one(
        conn,
        'SELECT pair, relief, pad, measurement, expected_version FROM fit_trials WHERE rowid=?',
        (row_id,),
    )
    return {**dict(recorded), 'row_id': row_id}



def fit_record(conn, body, role):
    pair = text(body, 'pair')
    item = one(
        conn,
        'SELECT * FROM fit_trials WHERE pair=?',
        (pair,),
        'Unknown fit trials reference',
    )

    return {
        **dict(item),
        'found': True,
    }



def fit_by_case(conn, body, role):
    case_room = text(body, 'case_room')

    data = rows(
        conn,
        'SELECT f.pair,f.pad,f.state FROM fit_trials f JOIN reliefs r USING(relief) WHERE r.case_room=? ORDER BY f.pair  LIMIT 100',
        (case_room,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def fit_by_measurement(conn, body, role):
    measurement = text(body, 'measurement')

    data = rows(
        conn,
        'SELECT pair,pad,relief FROM fit_trials WHERE measurement=? ORDER BY pair  LIMIT 100',
        (measurement,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def superseded_fits(conn, body, role):

    data = rows(
        conn,
        "SELECT pair,measurement,generation FROM fit_trials WHERE state='superseded' ORDER BY pair  LIMIT 100",
        (),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }



def candidate_counts(conn, body, role):
    lot = text(body, 'lot')

    data = rows(
        conn,
        "SELECT p.finish,count(DISTINCT m.pad) samples FROM measurements m JOIN pads p USING(pad) WHERE m.status='calibrated' AND p.lot=? GROUP BY p.finish ORDER BY p.finish  LIMIT 100",
        (lot,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }




def compatible_pads(conn,body,role):
    item=one(conn,'SELECT * FROM reliefs WHERE relief=?',(text(body,'relief'),))
    if item['state']!='mountable':
        return {'count':0,'pairs':[],'reason':'closed_exhibit'}
    tools=rows(conn,
        "SELECT p.pad,p.revision,m.measurement,m.version,m.measured_width,m.measured_depth,m.press_force FROM pads p "
        "JOIN measurements m USING(pad) WHERE p.state='useful' AND p.remaining>0 AND p.finish=? "
        "AND m.status='calibrated' AND m.press_force<=? AND abs(m.measured_width-?)<=1 AND m.measured_depth<=? "
        "ORDER BY m.rowid DESC",(item['finish'],item['limit_force'],item['mouth'],item['depth']))
    best={}
    for m in tools:
        gap=item['depth']-m['measured_depth']
        if gap>5 or m['pad'] in best:
            continue
        penalty=3*abs(item['mouth']-m['measured_width'])+gap+4*m['press_force']/item['limit_force']
        best[m['pad']]={'pad':m['pad'],'measurement':m['measurement'],'version':m['version'],
                        'penalty':round(penalty,4),'relief_revision':item['revision']}
    pairs=sorted(best.values(),key=lambda m:(m['penalty'],m['pad']))[:20]
    return {'pairs':pairs,'count':len(pairs),'reason':'fit' if pairs else 'need_new_sample'}


def fit_margins(conn, body, role):
    relief = text(body, 'relief')
    one(
                                 conn,
                                 'SELECT 1 FROM reliefs WHERE relief=?',
                                 (relief,),
                              )

    data = rows(
        conn,
        'SELECT f.pair,r.mouth-g.measured_width lateral,r.depth-g.measured_depth slip,r.limit_force-g.press_force pressure FROM fit_trials f JOIN reliefs r USING(relief) JOIN measurements g USING(measurement) WHERE f.relief=? ORDER BY f.pair LIMIT 100',
        (relief,),
    )
    return {
        'records': data,
        'count': len(data),
        'truncated': len(data) == 100,
    }
