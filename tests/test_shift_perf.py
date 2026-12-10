"""开班抽检候选的在线延迟契约：32768 份有效留样，同机连查 100 回，
至少 95 回在 3 毫秒内拿到各批占比与拟抽批号。
"""
import gc
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from domain import shift
from runtime.dispatch import invoke
from runtime.storage import connect, transaction

BUDGET_MS = 3.0
ROUNDS = 100
REQUIRED_WITHIN_BUDGET = 95


class ShiftCandidateLatencyTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.db = Path(cls.temp.name) / "shift-latency.sqlite3"
        with transaction(cls.db) as conn:
            cls.build = shift.build_shift(conn)
        with connect(cls.db) as conn:
            cls.sample_count = conn.execute('SELECT count(*) FROM measurements').fetchone()[0]
            cls.ledger = conn.execute(
                'SELECT count(*) FROM shift_style_summary WHERE sample_count>0',
            ).fetchone()[0]
        # 预热连接池、迁移与查询计划，不把首轮成本计入 100 回。
        for _ in range(20):
            invoke('shift-candidates', {'cap': shift.PRESSURE_CAP}, 'viewer', cls.db)

    def setUp(self):
        # 计时窗口内禁用循环回收，避免无关 GC 抢占造成假抖动。
        gc.collect()
        gc.disable()
        self.addCleanup(gc.enable)

    def test_dataset_has_32768_valid_samples_across_four_styles(self):
        self.assertEqual(self.sample_count, shift.TOTAL_VALID_SAMPLES)
        self.assertEqual(self.ledger, 4)
        self.assertEqual(self.build['total_samples'], 32768)

    def test_at_least_95_of_100_candidate_queries_within_3ms(self):
        samples = []
        for _ in range(ROUNDS):
            start = time.perf_counter()
            response = invoke('shift-candidates', {'cap': shift.PRESSURE_CAP}, 'viewer', self.db)
            samples.append((time.perf_counter() - start) * 1000.0)

            # 每一回都必须同时拿到占比与拟抽批号，且口径不被甲款复测污染。
            self.assertEqual(response['total_styles'], 4)
            self.assertEqual(response['proposed_lot'], shift.LOT_JIA)
            shares = {lot['lot']: lot['share_text'] for lot in response['lots']}
            self.assertEqual(shares[shift.LOT_JIA], '1/4')
            self.assertEqual(shares[shift.LOT_YI], '3/4')

        within = sum(duration <= BUDGET_MS for duration in samples)
        ordered = sorted(samples)
        p95 = ordered[int(0.95 * ROUNDS) - 1]
        print(f"\nshift-candidates latency: within={within}/{ROUNDS} "
              f"p50={ordered[50]:.4f}ms p95={p95:.4f}ms max={ordered[-1]:.4f}ms")
        self.assertGreaterEqual(
            within, REQUIRED_WITHIN_BUDGET,
            f'only {within}/{ROUNDS} within {BUDGET_MS}ms; p95={p95:.3f}ms',
        )
        self.assertLessEqual(p95, BUDGET_MS)
