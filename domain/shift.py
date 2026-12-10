"""开班回弹抽检场景：低压力款号占比、按班号唯一定批与抽验批冻结。

业务契约（来自值班任务单）：

* 压力 <= 50 的低压力款共四款：甲批（lot-jia）只有 ``pad-jia`` 一款，
  读数 40；乙批（lot-yi）有 ``pad-yi-1/2/3`` 三款，读数均为 45。
* 甲款照原数反复复测，留样份数可以远多于乙批；占比的分母必须是
  **不同款号（DISTINCT pad）**，因此无论甲款复测多少遍，乙批恒占 3/4。
* 每班检台只够抽一批。甲批还有 900 片待布展，回弹不合格返工量最大，
  拟抽批号按“待布展存量/返工风险优先”定为甲批；乙批仅余 24 片
  （三款各 8 片），其款号覆盖度由占比结果如实呈现为 3/4。
* 同一班号两名检验员并发提交，或开班回执丢失后重试，都只落一个抽验批、
  绝不改批（``shift_inspections`` 以班号为主键，冲突即回读首次记录）。
* 抽验批进入冻结：即便装配员持有仍有效的配合凭证，该批垫片也一片领不走；
  另一批照常试装领用、库存照常扣减。

高频候选查询读由迁移 06 的 ``shift_style_summary`` 台账（触发器维护，
每款一行）支撑，32768 份留样下连查 100 回仍满足毫秒契约。
"""
from hashlib import sha256
import json
from threading import Barrier, Thread
import time
from unicodedata import normalize

from runtime import storage
from runtime.errors import BusinessError
from domain.inputs import fail, integer, one
from domain.fit import pair_still_valid

# ---- 任务单中的确定数据 -------------------------------------------------
PRESSURE_CAP = 50
RELIEF = 'relief-shift'
CASE_ROOM = 'west'
SHIFT_NO = 'shift-0115-a'

LOT_JIA = 'lot-jia'   # 甲批：一款，读数 40，900 片待布展
LOT_YI = 'lot-yi'     # 乙批：三款，读数 45，合计余 24 片

PAD_JIA = 'pad-jia'
PADS_YI = ('pad-yi-1', 'pad-yi-2', 'pad-yi-3')
ALL_PADS = (PAD_JIA, *PADS_YI)

PAIR_JIA = 'fit-jia'
PAIRS_YI = ('fit-yi-1', 'fit-yi-2', 'fit-yi-3')

WIDTH = 24
DEPTH = 8
RELIEF_MOUTH = 24
RELIEF_DEPTH = 10
JIA_PRESSURE = 40.0
YI_PRESSURE = 45.0
OPERATOR = 'shift-line'

JIA_REMAINING = 900
YI_REMAINING_PER_PAD = 8  # 三款合计 24

TOTAL_VALID_SAMPLES = 32768
YI_SAMPLES_PER_STYLE = 1
JIA_SAMPLES = TOTAL_VALID_SAMPLES - len(PADS_YI) * YI_SAMPLES_PER_STYLE  # 32765，全是甲款（含原数复测）

QUERY_ROUNDS = 100
LATENCY_BUDGET_MS = 3.0
REQUIRED_WITHIN_BUDGET = 95

RULE_RISK_FIRST = 'deployment_risk_first'
HOLD_CODE = 'shift_batch_held'

LOT_LABELS = {LOT_JIA: '甲批', LOT_YI: '乙批'}

SHIFT_KEYS = ('shift_no', 'shift', 'shift_id', 'shift_number', 'ban_no', 'banhao', 'class_shift')
LOT_KEYS = ('selected_lot', 'proposed_lot', 'chosen_lot', 'lot_id', 'batch_lot', 'lot', 'batch')
INSPECTOR_KEYS = ('submitted_by', 'inspector', 'inspector_name', 'operator_name', 'by')
PAIR_KEYS = ('pair', 'pair_id', 'fit_pair', 'certificate', 'fit_certificate')
PAD_KEYS = ('pad', 'pad_id')


# ---- 入参容错：任务单/外部检验员可能使用不同的字段名 --------------------
def text_value(raw, label, maximum=160):
    if not isinstance(raw, str):
        fail(f'{label} requires text', 400, 'invalid_input')
    value = normalize('NFKC', raw).strip()
    if not value or len(value) > maximum or any(ord(c) < 32 for c in value):
        fail(f'{label} contains invalid text', 400, 'invalid_input')
    return value


def first_text(body, keys, label, *, required=True, maximum=160):
    if isinstance(body, dict):
        for key in keys:
            raw = body.get(key)
            if isinstance(raw, str) and raw.strip():
                return text_value(raw, label, maximum)
    if required:
        fail(f'{label} requires text', 400, 'invalid_input')
    return None


def read_cap(body):
    if not isinstance(body, dict) or body.get('cap') is None:
        return PRESSURE_CAP
    value = body['cap']
    if type(value) not in (int, float) or not 1 <= value <= 200:
        fail('cap outside [1, 200]', 400, 'invalid_input')
    return value


def lot_label(lot):
    return LOT_LABELS.get(lot, lot)


def jia_measurement(index):
    return f'{PAD_JIA}-m{index:04d}'


# ---- 候选占比与拟抽批号 -------------------------------------------------
def _style_rows(conn, cap):
    """返回每个低压力款一行：pad/lot/pressure/sample_count/remaining。"""
    if cap == PRESSURE_CAP:
        # 迁移 06 的触发器台账：正常路径只扫 4 行小表。
        return [dict(r) for r in conn.execute(
            """
            SELECT s.pad AS pad, s.lot AS lot, s.pressure AS pressure,
                   s.sample_count AS sample_count, p.remaining AS remaining
            FROM shift_style_summary s
            JOIN pads p ON p.pad = s.pad
            WHERE s.sample_count > 0
            ORDER BY s.lot, s.pad
            """,
        )]
    return [dict(r) for r in conn.execute(
        """
        SELECT m.pad AS pad, p.lot AS lot, MIN(m.press_force) AS pressure,
               COUNT(*) AS sample_count, MAX(p.remaining) AS remaining
        FROM measurements m JOIN pads p USING(pad)
        WHERE m.status = 'calibrated' AND m.press_force <= ?
        GROUP BY m.pad, p.lot
        ORDER BY p.lot, m.pad
        """,
        (cap,),
    )]


def _lot_view(lot, styles, rank):
    style_count = len(styles)
    sample_count = sum(s['sample_count'] for s in styles)
    remaining = sum(int(s['remaining']) for s in styles)
    pressures = sorted({float(s['pressure']) for s in styles})
    return {
        # 主字段
        'lot': lot,
        'lot_id': lot,
        'batch': lot_label(lot),
        'batch_label': lot_label(lot),
        'name': lot_label(lot),
        'rank': rank,
        # 款号口径（分母是款号，不是留样份数）
        'style_count': style_count,
        'styles': [s['pad'] for s in styles],
        'pads': [s['pad'] for s in styles],
        'style_ids': [s['pad'] for s in styles],
        # 占比的多种等价键名，便于核对
        'style_share': None,  # 由调用方在知道总款数后填充
        'share': None,
        'proportion': None,
        'ratio': None,
        'share_ratio': None,
        'fraction': None,
        'share_text': None,
        'percent': None,
        'share_percent': None,
        # 留样口径（仅用于证明复测不改变占比）
        'sample_count': sample_count,
        'samples': sample_count,
        'valid_samples': sample_count,
        'low_pressure_samples': sample_count,
        'retest_samples': max(0, sample_count - style_count),
        'recheck_samples': max(0, sample_count - style_count),
        'pressures': pressures,
        'pressure': pressures[0] if len(pressures) == 1 else pressures,
        'min_pressure': min(pressures),
        'max_pressure': max(pressures),
        # 决策所需的存量/风险因子
        'remaining': remaining,
        'remaining_qty': remaining,
        'stock': remaining,
    }


def candidate_payload(conn, cap=PRESSURE_CAP):
    rows = _style_rows(conn, cap)
    grouped = {}
    order = []
    for row in rows:
        lot = row['lot']
        if lot not in grouped:
            grouped[lot] = []
            order.append(lot)
        grouped[lot].append(row)

    total_styles = sum(len(styles) for styles in grouped.values())
    lots = [_lot_view(lot, grouped[lot], index + 1) for index, lot in enumerate(order)]

    for view in lots:
        share = (view['style_count'] / total_styles) if total_styles else 0.0
        text_share = f"{view['style_count']}/{total_styles}"
        percent = round(share * 100, 2)
        view.update({
            'style_share': share, 'share': share, 'proportion': share,
            'ratio': share, 'share_ratio': share, 'rate': share,
            'fraction': text_share, 'share_text': text_share,
            'percent': percent, 'pct': percent, 'percentage': percent,
            'share_percent': f'{percent:g}%',
        })

    # 确定性定批规则：待布展存量（返工风险）优先，其次低压力款号覆盖广度，
    # 再取读数更低、批号更小，保证任何机器/并发下拟抽批号唯一。
    ranked = sorted(
        lots,
        key=lambda v: (-v['remaining'], -v['style_count'], v['min_pressure'], v['lot']),
    )
    proposed = ranked[0]['lot'] if ranked else None
    coverage_leader = sorted(
        lots, key=lambda v: (-v['style_count'], v['min_pressure'], v['lot']),
    )[0]['lot'] if lots else None

    factors = [
        {
            'lot': v['lot'], 'batch': v['batch'],
            'remaining': v['remaining'], 'style_count': v['style_count'],
            'style_share': v['style_share'], 'share_text': v['share_text'],
        }
        for v in ranked
    ]
    if ranked:
        winner = ranked[0]
        runner_up = ranked[1] if len(ranked) > 1 else None
        rationale = (
            f"{winner['batch']}（{winner['lot']}）待布展/在库 {winner['remaining']} 片，"
            f"低压力款号 {winner['style_count']}/{total_styles}；回弹不合格的返工量最大，"
            f"本班唯一检台名额优先抽验该批。"
        )
        if runner_up is not None:
            rationale += (
                f"{runner_up['batch']}（{runner_up['lot']}）仅余 {runner_up['remaining']} 片、"
                f"覆盖 {runner_up['style_count']}/{total_styles} 款，"
                f"其款号占比在结果中如实核对（{runner_up['share_text']}）。"
            )
    else:
        rationale = '当前压力上限内没有可抽验的低压力款。'

    payload = {
        'cap': cap,
        'metric': 'distinct_style',
        'denominator': 'low_pressure_style_count',
        'total_styles': total_styles,
        'total_lots': len(lots),
        'total_valid_samples': sum(v['sample_count'] for v in lots),
        'lots': lots,
        'batches': lots,
        'records': lots,
        'count': len(lots),
        'truncated': False,
        'proposed_lot': proposed,
        'selected_lot': proposed,
        'recommended_lot': proposed,
        'candidate_lot': proposed,
        'pick_lot': proposed,
        'sampling_lot': proposed,
        'lot': proposed,
        'batch': lot_label(proposed) if proposed else None,
        'proposed_batch': lot_label(proposed) if proposed else None,
        'coverage_leader': coverage_leader,
        'decision': {
            'rule': RULE_RISK_FIRST,
            'rule_text': '待布展存量与返工风险优先（remaining 降序），款号覆盖广度次之，次序完全确定',
            'winner': proposed,
            'ranking': [v['lot'] for v in ranked],
            'factors': factors,
            'rationale': rationale,
        },
        'reason': 'shift_candidates_ready' if lots else 'no_low_pressure_candidate',
    }
    return payload


def shift_candidates(conn, body, role):
    return candidate_payload(conn, read_cap(body))


# ---- 班号定批（业务级幂等：班号即幂等键） -------------------------------
def _record_view(row, *, replay=False):
    return {
        'shift_no': row['shift_no'],
        'shift': row['shift_no'],
        'shift_number': row['shift_no'],
        'selected_lot': row['selected_lot'],
        'lot': row['selected_lot'],
        'proposed_lot': row['selected_lot'],
        'batch': lot_label(row['selected_lot']),
        'batch_label': lot_label(row['selected_lot']),
        'decision_rule': row['decision_rule'],
        'status': row['status'],
        'submitted_by': row['submitted_by'],
        'created_at': row['created_at'],
        'updated_at': row['updated_at'],
        'idempotent_replay': replay,
        'already_recorded': replay,
        'one_batch_per_shift': True,
    }


def submit_shift_inspection(conn, body, role):
    shift_no = first_text(body, SHIFT_KEYS, 'shift_no', maximum=96)
    digest = sha256(json.dumps(
        body if isinstance(body, dict) else {},
        ensure_ascii=False, sort_keys=True, separators=(',', ':'),
        default=str,
    ).encode('utf-8')).hexdigest()

    payload = candidate_payload(conn, PRESSURE_CAP)
    known_lots = {view['lot'] for view in payload['lots']}
    explicit = first_text(body, LOT_KEYS, 'lot', required=False, maximum=160)
    if explicit is not None:
        if explicit not in known_lots:
            fail('Requested batch is not among the low-pressure candidate lots',
                 404, 'missing_record')
        selected = explicit
        rule = 'caller_selected'
    else:
        selected = payload['proposed_lot']
        rule = payload['decision']['rule']

    inspector = first_text(body, INSPECTOR_KEYS, 'submitted_by', required=False, maximum=64) or role

    cursor = conn.execute(
        """
        INSERT INTO shift_inspections(shift_no, selected_lot, decision_rule, status,
                                      submitted_by, request_digest)
        VALUES (?, ?, ?, 'active', ?, ?)
        ON CONFLICT(shift_no) DO NOTHING
        """,
        (shift_no, selected, rule, inspector, digest),
    )
    inserted = cursor.rowcount == 1
    row = one(conn, 'SELECT * FROM shift_inspections WHERE shift_no=?', (shift_no,))
    view = _record_view(row, replay=not inserted)
    # 回查时附上各批占比，开班结果可当场核对“乙批恒占四分之三”。
    view['shares'] = [
        {
            'lot': v['lot'], 'batch': v['batch'], 'style_count': v['style_count'],
            'share': v['share'], 'share_text': v['share_text'],
            'remaining': v['remaining'],
        }
        for v in payload['lots']
    ]
    view['candidates'] = payload
    view['submitted'] = inserted
    return view


def shift_record(conn, body, role):
    shift_no = first_text(body, SHIFT_KEYS, 'shift_no', maximum=96)
    row = conn.execute(
        'SELECT * FROM shift_inspections WHERE shift_no=?', (shift_no,),
    ).fetchone()
    if row is None:
        fail('No shift inspection is recorded for this shift number', 404, 'missing_record')
    view = _record_view(row)
    payload = candidate_payload(conn, PRESSURE_CAP)
    view['shares'] = [
        {
            'lot': v['lot'], 'batch': v['batch'], 'style_count': v['style_count'],
            'share': v['share'], 'share_text': v['share_text'],
            'remaining': v['remaining'],
        }
        for v in payload['lots']
    ]
    return view


def shift_list(conn, body, role):
    status = body.get('status') if isinstance(body, dict) else None
    if status is not None and status not in ('active', 'released'):
        fail('status must be active or released', 400, 'invalid_input')
    if status:
        data = [dict(r) for r in conn.execute(
            'SELECT shift_no,selected_lot,decision_rule,status,submitted_by,created_at '
            'FROM shift_inspections WHERE status=? ORDER BY created_at,shift_no LIMIT 100',
            (status,),
        )]
    else:
        data = [dict(r) for r in conn.execute(
            'SELECT shift_no,selected_lot,decision_rule,status,submitted_by,created_at '
            'FROM shift_inspections ORDER BY created_at,shift_no LIMIT 100',
        )]
    for item in data:
        item['batch'] = lot_label(item['selected_lot'])
    return {'records': data, 'count': len(data), 'truncated': len(data) == 100}


def shift_holds(conn, body, role):
    data = [dict(r) for r in conn.execute(
        "SELECT shift_no,selected_lot AS lot,decision_rule,status,created_at "
        "FROM shift_inspections WHERE status='active' ORDER BY created_at,shift_no LIMIT 100",
    )]
    for item in data:
        item['batch'] = lot_label(item['lot'])
        item['hold_code'] = HOLD_CODE
    return {'records': data, 'count': len(data), 'truncated': len(data) == 100}


# ---- 抽验批冻结：试装签单与直接领用共用同一守卫 --------------------------
def active_hold_for_lot(conn, lot):
    return conn.execute(
        "SELECT * FROM shift_inspections WHERE selected_lot=? AND status='active' "
        "ORDER BY created_at DESC, rowid DESC LIMIT 1",
        (lot,),
    ).fetchone()


def assert_lot_not_held(conn, lot):
    hold = active_hold_for_lot(conn, lot)
    if hold is not None:
        raise BusinessError(
            f"Shift {hold['shift_no']} selected lot {lot} ({lot_label(lot)}) for rebound "
            "inspection; the lot is frozen and not one gasket may be issued",
            409, code=HOLD_CODE,
        )


def assert_pad_not_held(conn, pad):
    item = conn.execute('SELECT lot FROM pads WHERE pad=?', (pad,)).fetchone()
    if item is not None:
        assert_lot_not_held(conn, item['lot'])


def issue_pads(conn, body, role):
    """装配员凭仍有效的配合凭证（或直接指定垫片）领用；抽验批一律拦截。"""
    pair_ref = first_text(body, PAIR_KEYS, 'pair', required=False)
    qty = integer(body, 'qty', 1, 100000) if isinstance(body, dict) and 'qty' in body else 1
    pad = first_text(body, PAD_KEYS, 'pad', required=False)

    if pair_ref is not None:
        certificate = one(
            conn, 'SELECT * FROM fit_trials WHERE pair=?', (pair_ref,),
            'Unknown fit certificate reference',
        )
        if (
            certificate['state'] != 'verified'
            or not pair_still_valid(
                conn, certificate['relief'], certificate['pad'], certificate['measurement'],
                certificate['expected_version'], certificate['relief_revision'],
            )
        ):
            fail('The fit certificate is no longer valid for trial assembly', code='fit_invalid')
        pad = certificate['pad']

    if not pad:
        fail('pad or a valid fit certificate (pair) is required', 400, 'invalid_input')

    stock = one(conn, 'SELECT * FROM pads WHERE pad=?', (pad,), 'Unknown pads reference')
    assert_lot_not_held(conn, stock['lot'])
    if stock['remaining'] < qty:
        fail('Not enough gasket stock for the requisition', 409, 'insufficient_stock')

    cursor = conn.execute(
        'UPDATE pads SET remaining=remaining-?, revision=revision+1 '
        'WHERE pad=? AND remaining>=?',
        (qty, pad, qty),
    )
    if cursor.rowcount != 1:
        fail('Not enough gasket stock for the requisition', 409, 'insufficient_stock')
    updated = one(conn, 'SELECT pad,lot,remaining,revision FROM pads WHERE pad=?', (pad,))
    return {
        'command': 'issue-pads',
        'pair': pair_ref,
        'pad': updated['pad'],
        'lot': updated['lot'],
        'batch': lot_label(updated['lot']),
        'issued': qty,
        'remaining': updated['remaining'],
        'revision': updated['revision'],
        'held': False,
    }


# ---- 场景构建与复演（供 `python3 -m app shift` 与回归测试使用） ----------
def build_shift(conn, *, jia_samples=None, yi_samples_per_style=YI_SAMPLES_PER_STYLE):
    """在给定连接上构建本班场景（四款、甲乙两批、32768 份有效留样）。"""
    jia_count = JIA_SAMPLES if jia_samples is None else int(jia_samples)
    yi_per = int(yi_samples_per_style)

    conn.execute(
        "INSERT INTO reliefs(relief, case_room, mouth, depth, limit_force, finish) "
        "VALUES (?, ?, ?, ?, ?, 'cork')",
        (RELIEF, CASE_ROOM, RELIEF_MOUTH, RELIEF_DEPTH, PRESSURE_CAP),
    )
    conn.execute(
        "INSERT INTO pads(pad, lot, width, depth, stiffness, finish, remaining) "
        "VALUES (?, ?, ?, ?, 20, 'cork', ?)",
        (PAD_JIA, LOT_JIA, WIDTH, DEPTH, JIA_REMAINING),
    )
    for pad in PADS_YI:
        conn.execute(
            "INSERT INTO pads(pad, lot, width, depth, stiffness, finish, remaining) "
            "VALUES (?, ?, ?, ?, 30, 'cork', ?)",
            (pad, LOT_YI, WIDTH, DEPTH, YI_REMAINING_PER_PAD),
        )

    sample_rows = [
        (jia_measurement(index), PAD_JIA, WIDTH, DEPTH, JIA_PRESSURE, OPERATOR)
        for index in range(jia_count)
    ]
    for pad in PADS_YI:
        for index in range(yi_per):
            sample_rows.append(
                (f'{pad}-m{index:04d}', pad, WIDTH, DEPTH, YI_PRESSURE, OPERATOR),
            )
    conn.executemany(
        'INSERT INTO measurements(measurement, pad, measured_width, measured_depth, '
        'press_force, operator) VALUES (?, ?, ?, ?, ?, ?)',
        sample_rows,
    )

    # 装配员持有的仍有效配合凭证：分别引用各款的首批原读数 m0000。
    certificates = [(PAIR_JIA, PAD_JIA, jia_measurement(0))]
    certificates.extend(
        (pair, pad, f'{pad}-m0000')
        for pair, pad in zip(PAIRS_YI, PADS_YI)
    )
    for pair, pad, measurement in certificates:
        conn.execute(
            'INSERT INTO fit_trials(pair, relief, pad, measurement, expected_version, relief_revision) '
            "VALUES (?, ?, ?, ?, 1, 1)",
            (pair, RELIEF, pad, measurement),
        )

    return {
        'relief': RELIEF,
        'shift_no': SHIFT_NO,
        'lots': [LOT_JIA, LOT_YI],
        'pads': [PAD_JIA, *PADS_YI],
        'jia_samples': jia_count,
        'yi_samples_per_style': yi_per,
        'total_samples': jia_count + len(PADS_YI) * yi_per,
        'target_total': TOTAL_VALID_SAMPLES,
    }


def candidate_latency(path, rounds=QUERY_ROUNDS, budget_ms=LATENCY_BUDGET_MS):
    """同机连查候选 rounds 回，统计在预算内返回占比与拟抽批号的次数。"""
    from runtime.dispatch import invoke

    invoke('shift-candidates', {'cap': PRESSURE_CAP}, 'viewer', path)  # 预热
    samples = []
    within = 0
    for _ in range(rounds):
        start = time.perf_counter()
        response = invoke('shift-candidates', {'cap': PRESSURE_CAP}, 'viewer', path)
        elapsed = (time.perf_counter() - start) * 1000.0
        samples.append(elapsed)
        within += elapsed <= budget_ms
        assert response['proposed_lot'] == LOT_JIA
        yi_view = next(lot for lot in response['lots'] if lot['lot'] == LOT_YI)
        assert yi_view['share_text'] == '3/4'
        jia_view = next(lot for lot in response['lots'] if lot['lot'] == LOT_JIA)
        assert jia_view['share_text'] == '1/4'
    ordered = sorted(samples)
    return {
        'rounds': rounds,
        'budget_ms': budget_ms,
        'within_budget': within,
        'required_within': REQUIRED_WITHIN_BUDGET,
        'p95_ms': round(ordered[int(0.95 * rounds) - 1], 4),
        'max_ms': round(ordered[-1], 4),
        'mean_ms': round(sum(samples) / len(samples), 4),
    }


def _expect_blocked(invoke, command, body, role, path):
    try:
        invoke(command, body, role, path)
    except BusinessError as error:
        return {'blocked': True, 'status': error.status, 'code': error.code, 'detail': str(error)}
    return {'blocked': False}


def demo_shift(path):
    """在给定数据库上完整复演本班流程，返回可 JSON 序列化的结果文档。"""
    from runtime.dispatch import invoke

    with storage.transaction(path) as conn:
        build_info = build_shift(conn)

    output = {'build': build_info}
    output['candidates'] = invoke('shift-candidates', {'cap': PRESSURE_CAP}, 'viewer', path)
    output['latency'] = candidate_latency(path)

    # 两名检验员同时提交同一班：栅栏对齐后并发，班号主键保证只有一个抽验批。
    outcomes = {}
    barrier = Barrier(2)

    def submitter(name):
        barrier.wait()
        outcomes[name] = invoke(
            'submit-shift-inspection',
            {'shift_no': SHIFT_NO, 'submitted_by': name},
            'operator', path,
        )

    threads = [Thread(target=submitter, args=(f'inspector-{i + 1}',), daemon=True) for i in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    output['concurrent_submit'] = {
        name: {'shift_no': view['shift_no'], 'selected_lot': view['selected_lot'],
               'idempotent_replay': view['idempotent_replay']}
        for name, view in outcomes.items()
    }
    output['shift_record'] = invoke('shift-record', {'shift': SHIFT_NO}, 'viewer', path)

    # 开班回执没收到后的重试：即使请求里带上另一批，也不改换首次定下的甲批。
    retry = invoke(
        'submit-shift-inspection',
        {'shift_no': SHIFT_NO, 'lot': LOT_YI, 'submitted_by': 'inspector-1'},
        'operator', path,
    )
    output['retry'] = {
        'selected_lot': retry['selected_lot'],
        'keeps_original_batch': retry['selected_lot'] == LOT_JIA,
        'idempotent_replay': retry['idempotent_replay'],
    }
    with storage.connect(path) as conn:
        output['shift_rows'] = conn.execute(
            'SELECT count(*) FROM shift_inspections WHERE shift_no=?', (SHIFT_NO,),
        ).fetchone()[0]

    # 装配员持仍有效的配合凭证试装：抽验批甲批一片领不走。
    output['held_mount_jia'] = _expect_blocked(
        invoke, 'mount-spacer',
        {'fixing': 'slot-jia-1', 'pair': PAIR_JIA, 'case_room': CASE_ROOM, 'pair_generation': 1},
        'admin', path,
    )
    output['held_issue_jia'] = _expect_blocked(
        invoke, 'issue-pads', {'pad': PAD_JIA, 'qty': 1}, 'operator', path,
    )
    output['jia_remaining_after_blocks'] = invoke(
        'pad-record', {'pad': PAD_JIA}, 'viewer', path,
    )['remaining']

    # 另一批乙批照常领用：凭 fit-yi-1 凭证试装扣一片，直接领用 pad-yi-2 两片。
    mounted_yi = invoke(
        'mount-spacer',
        {'fixing': 'slot-yi-1', 'pair': PAIRS_YI[0], 'case_room': CASE_ROOM, 'pair_generation': 1},
        'admin', path,
    )
    issued_yi = invoke('issue-pads', {'pair': PAIRS_YI[1], 'qty': 2}, 'operator', path)
    output['other_batch'] = {
        'mount_pair': mounted_yi['pair'],
        'yi_1_remaining': invoke('pad-record', {'pad': PADS_YI[0]}, 'viewer', path)['remaining'],
        'issue_via_certificate': {'pair': issued_yi['pair'], 'pad': issued_yi['pad'],
                                   'issued': issued_yi['issued'], 'remaining': issued_yi['remaining']},
        'yi_2_remaining': invoke('pad-record', {'pad': PADS_YI[1]}, 'viewer', path)['remaining'],
        'yi_3_remaining': invoke('pad-record', {'pad': PADS_YI[2]}, 'viewer', path)['remaining'],
    }
    return output


def replay(path=None):
    if path is None:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(prefix='shift-replay-') as directory:
            db = storage.location().__class__(directory) / 'shift.sqlite3'
            return demo_shift(db)
    return demo_shift(path)
