"""开班回弹抽检场景：款号占比口径、班号唯一定批、并发幂等与批次冻结。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
from unittest import TestCase

from domain import shift
from runtime.dispatch import invoke
from runtime.errors import BusinessError
from runtime.storage import transaction


class ShiftScenarioCase(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "shift.sqlite3"
        # 功能测试使用“甲款复测攒到一百份”的小数据集（100+3 行），
        # 与题面第一段的陷阱规模一致；32768 行规模在 test_shift_perf 中覆盖。
        with transaction(self.db) as conn:
            self.build = shift.build_shift(conn, jia_samples=100)

    def call(self, command, body=None, role="operator", key=None):
        return invoke(command, body or {}, role, self.db, key)

    def rejected(self, status, command, body, role="operator", code=None):
        with self.assertRaises(BusinessError) as response:
            self.call(command, body, role)
        self.assertEqual(response.exception.status, status)
        if code is not None:
            self.assertEqual(response.exception.code, code)

    def test_four_styles_split_one_jia_vs_three_yi_by_distinct_style(self):
        response = self.call('shift-candidates', {'cap': 50}, 'viewer')
        self.assertEqual(response['total_styles'], 4)
        self.assertEqual(response['count'], 2)
        by_lot = {lot['lot']: lot for lot in response['lots']}

        jia = by_lot[shift.LOT_JIA]
        yi = by_lot[shift.LOT_YI]
        self.assertEqual(jia['style_count'], 1)
        self.assertEqual(jia['styles'], [shift.PAD_JIA])
        self.assertEqual(jia['share_text'], '1/4')
        self.assertAlmostEqual(jia['share'], 0.25)
        self.assertEqual(jia['percent'], 25.0)
        self.assertEqual(jia['sample_count'], 100)
        self.assertEqual(jia['retest_samples'], 99)
        self.assertEqual(jia['remaining'], 900)
        self.assertEqual(jia['pressures'], [40.0])

        self.assertEqual(yi['style_count'], 3)
        self.assertEqual(sorted(yi['styles']), sorted(shift.PADS_YI))
        self.assertEqual(yi['share_text'], '3/4')
        self.assertAlmostEqual(yi['share'], 0.75)
        self.assertEqual(yi['percent'], 75.0)
        self.assertEqual(yi['sample_count'], 3)
        self.assertEqual(yi['remaining'], 24)
        self.assertEqual(yi['pressures'], [45.0])

    def test_repeated_jia_tests_do_not_change_yi_three_quarters(self):
        # 即使把甲款复测放大到 32765 份（见性能库），占比仍由款号决定；
        # 这里再验证台账触发器在追加复测后实时增长且占比不变。
        with transaction(self.db) as conn:
            conn.executemany(
                "INSERT INTO measurements(measurement,pad,measured_width,measured_depth,"
                "press_force,operator) VALUES (?,?,24,8,40,'shift-line')",
                [(f'{shift.PAD_JIA}-extra-{i}', shift.PAD_JIA) for i in range(5000)],
            )
        response = self.call('shift-candidates', {'cap': 50}, 'viewer')
        by_lot = {lot['lot']: lot for lot in response['lots']}
        self.assertEqual(by_lot[shift.LOT_JIA]['style_count'], 1)
        self.assertEqual(by_lot[shift.LOT_JIA]['share_text'], '1/4')
        self.assertEqual(by_lot[shift.LOT_YI]['style_count'], 3)
        self.assertEqual(by_lot[shift.LOT_YI]['share_text'], '3/4')
        self.assertEqual(by_lot[shift.LOT_JIA]['sample_count'], 5100)

    def test_naive_sample_list_hides_yi_but_style_aggregate_does_not(self):
        # 既有 low-force-samples 按压力、留样号排序并 LIMIT 100：
        # 100 份甲款 40 读数恰好占满前 100 行，乙批三款（45）在朴素列表里不可见。
        naive = self.call('low-force-samples', {'cap': 50}, 'viewer')
        self.assertEqual(naive['count'], 100)
        self.assertTrue(naive['truncated'])
        self.assertTrue(all(row['pad'] == shift.PAD_JIA for row in naive['records']))

        candidates = self.call('inspection-candidates', {}, 'viewer')  # 别名 + 默认 cap
        visible = {row['lot'] for row in candidates['records']}
        self.assertEqual(visible, {shift.LOT_JIA, shift.LOT_YI})
        yi = next(row for row in candidates['records'] if row['lot'] == shift.LOT_YI)
        self.assertEqual(yi['style_count'], 3)
        self.assertEqual(yi['share_text'], '3/4')

    def test_proposed_batch_is_risk_first_jia(self):
        response = self.call('shift-candidates', {'cap': 50}, 'viewer')
        # 甲批 900 片待布展、返工风险最大：拟抽批号定为甲批；
        # 覆盖度领先者仍是乙批（3/4），两者在结果中同时可核对。
        self.assertEqual(response['proposed_lot'], shift.LOT_JIA)
        self.assertEqual(response['selected_lot'], shift.LOT_JIA)
        self.assertEqual(response['proposed_batch'], '甲批')
        self.assertEqual(response['coverage_leader'], shift.LOT_YI)
        self.assertEqual(response['decision']['rule'], shift.RULE_RISK_FIRST)
        self.assertEqual(response['decision']['ranking'], [shift.LOT_JIA, shift.LOT_YI])

    def test_submit_records_one_batch_per_shift_and_retry_never_changes_it(self):
        first = self.call('submit-shift-inspection',
                          {'shift_no': shift.SHIFT_NO, 'submitted_by': 'inspector-1'}, 'operator')
        self.assertEqual(first['selected_lot'], shift.LOT_JIA)
        self.assertTrue(first['submitted'])
        self.assertFalse(first['idempotent_replay'])
        share_by_lot = {s['lot']: s['share_text'] for s in first['shares']}
        self.assertEqual(share_by_lot[shift.LOT_YI], '3/4')
        self.assertEqual(share_by_lot[shift.LOT_JIA], '1/4')

        # 开班回执没收到：用同一班号重试，即使请求体里改报乙批，也回读首次的甲批。
        retry = self.call('submit-shift-inspection',
                          {'shift': shift.SHIFT_NO, 'lot': shift.LOT_YI}, 'operator')
        self.assertEqual(retry['selected_lot'], shift.LOT_JIA)
        self.assertTrue(retry['idempotent_replay'])

        record = self.call('shift-record', {'shift_number': shift.SHIFT_NO}, 'viewer')
        self.assertEqual(record['selected_lot'], shift.LOT_JIA)
        self.assertEqual(record['one_batch_per_shift'], True)

        with transaction(self.db, write=False) as conn:
            rows = conn.execute(
                'SELECT count(*) FROM shift_inspections WHERE shift_no=?', (shift.SHIFT_NO,),
            ).fetchone()[0]
        self.assertEqual(rows, 1)

    def test_two_inspectors_concurrent_submit_same_shift_yields_one_batch(self):
        outcomes = {}
        barrier = Barrier(2)

        def submit(name):
            barrier.wait()
            outcomes[name] = self.call(
                'submit-shift-sampling',
                {'ban_no': f'ban-concurrent-{name[-1]}', 'submitted_by': name},
                'operator',
            )

        threads = [Thread(target=submit, args=(f'inspector-{i}',), daemon=True) for i in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.assertEqual(len(outcomes), 2)
        self.assertEqual({view['selected_lot'] for view in outcomes.values()}, {shift.LOT_JIA})
        # 同一班号（两名检验员用同一个班号字段值）的真实并发：
        shift_no = 'shift-concurrent-same'
        shared = {}
        barrier2 = Barrier(2)

        def submit_same(name):
            barrier2.wait()
            shared[name] = self.call(
                'assign-shift-batch', {'shift_no': shift_no, 'submitted_by': name}, 'operator',
            )

        threads = [Thread(target=submit_same, args=(name,), daemon=True)
                   for name in ('a', 'b')]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.assertEqual(shared['a']['shift_no'], shift_no)
        self.assertEqual(shared['b']['shift_no'], shift_no)
        self.assertEqual(shared['a']['selected_lot'], shared['b']['selected_lot'])
        with transaction(self.db, write=False) as conn:
            self.assertEqual(
                conn.execute('SELECT count(*) FROM shift_inspections WHERE shift_no=?',
                             (shift_no,)).fetchone()[0], 1,
            )
        lookup = self.call('shift-by-number', {'shift_no': shift_no}, 'viewer')
        self.assertEqual(lookup['selected_lot'], shift.LOT_JIA)

    def test_held_batch_cannot_be_taken_even_with_valid_certificate(self):
        self.call('submit-shift-inspection', {'shift_no': 'shift-freeze-jia'}, 'operator')
        # 装配员持有的 fit-jia 配合凭证引用首批原留样 m0000，仍满足全部硬筛。
        trace_like = self.call('fit-record', {'pair': shift.PAIR_JIA}, 'viewer')
        self.assertEqual(trace_like['state'], 'verified')

        self.rejected(409, 'mount-spacer', {
            'fixing': 'slot-held-jia', 'pair': shift.PAIR_JIA,
            'case_room': 'west', 'pair_generation': 1,
        }, role='admin', code=shift.HOLD_CODE)
        self.rejected(409, 'issue-pads', {'pad': shift.PAD_JIA, 'qty': 1},
                      role='operator', code=shift.HOLD_CODE)
        self.rejected(409, 'requisition-pads', {'pair': shift.PAIR_JIA, 'qty': 1},
                      role='operator', code=shift.HOLD_CODE)
        remaining = self.call('pad-record', {'pad': shift.PAD_JIA}, 'viewer')['remaining']
        self.assertEqual(remaining, shift.JIA_REMAINING)

        holds = self.call('shift-holds', {}, 'viewer')
        self.assertEqual(holds['count'], 1)
        self.assertEqual(holds['records'][0]['lot'], shift.LOT_JIA)

    def test_other_batch_issues_normally_while_selected_batch_frozen(self):
        self.call('submit-shift-inspection', {'shift_no': 'shift-freeze-yi-selected-jia'}, 'operator')
        # 乙批凭证试装成功并扣一片：8 -> 7。
        mounted = self.call('mount-spacer', {
            'fixing': 'slot-yi-live', 'pair': shift.PAIRS_YI[0],
            'case_room': 'west', 'pair_generation': 1,
        }, role='admin')
        self.assertEqual(mounted['pair'], shift.PAIRS_YI[0])
        self.assertEqual(
            self.call('pad-record', {'pad': shift.PADS_YI[0]}, 'viewer')['remaining'], 7)
        # 凭乙批另一张有效凭证直接领用两片：8 -> 6。
        issued = self.call('issue-pads', {'pair': shift.PAIRS_YI[1], 'qty': 2}, 'operator')
        self.assertEqual(issued['pad'], shift.PADS_YI[1])
        self.assertEqual(issued['remaining'], 6)
        # 乙批第三款仍可按片领用。
        issued3 = self.call('withdraw-pads', {'pad': shift.PADS_YI[2], 'qty': 1}, 'operator')
        self.assertEqual(issued3['remaining'], 7)

    def test_explicit_other_batch_selection_moves_the_freeze(self):
        # 检验员也可显式定乙批；冻结必须跟随班号记录的 chosen lot。
        self.call('submit-shift-inspection',
                  {'shift_no': 'shift-pick-yi', 'lot': shift.LOT_YI}, 'operator')
        self.rejected(409, 'mount-spacer', {
            'fixing': 'slot-yi-blocked', 'pair': shift.PAIRS_YI[0],
            'case_room': 'west', 'pair_generation': 1,
        }, role='admin', code=shift.HOLD_CODE)
        # 甲批未被本班冻结，凭有效凭证照常试装。
        mounted = self.call('mount-spacer', {
            'fixing': 'slot-jia-live', 'pair': shift.PAIR_JIA,
            'case_room': 'west', 'pair_generation': 1,
        }, role='admin')
        self.assertEqual(mounted['pair'], shift.PAIR_JIA)
        self.assertEqual(
            self.call('pad-record', {'pad': shift.PAD_JIA}, 'viewer')['remaining'], 899)

    def test_shift_record_requires_existing_shift(self):
        self.rejected(404, 'shift-record', {'shift_no': 'never-opened'},
                      role='viewer', code='missing_record')

    def test_viewer_can_read_but_cannot_submit(self):
        self.assertEqual(
            self.call('shift-candidates', {}, 'viewer')['proposed_lot'], shift.LOT_JIA)
        self.rejected(403, 'submit-shift-inspection',
                      {'shift_no': 'shift-viewer-denied'}, role='viewer', code='forbidden')
        self.rejected(403, 'issue-pads', {'pad': shift.PAD_JIA}, role='viewer', code='forbidden')

    def test_submit_validates_explicit_lot(self):
        self.rejected(404, 'submit-shift-inspection',
                      {'shift_no': 'shift-bad-lot', 'lot': 'lot-does-not-exist'},
                      role='operator', code='missing_record')

    def test_issue_requires_stock_or_certificate(self):
        self.rejected(400, 'issue-pads', {}, role='operator', code='invalid_input')
        self.rejected(404, 'issue-pads', {'pair': 'fit-missing'},
                      role='operator', code='missing_record')
