from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('pad-record', {'pad': 'pad-4'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'receive-pads', {'pad': None, 'lot': 'CP', 'width': 25, 'depth': 8, 'stiffness': 28, 'finish': 'cork', 'remaining': 3}, role='operator', code='invalid_input')

    def test_reject_missing_reference(self):
        self.rejected(404, 'pad-record', {'pad': 'not-registered'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'receive-pads', {'pad': 'pad-4', 'lot': 'CP', 'width': 25, 'depth': 8, 'stiffness': 28, 'finish': 'cork', 'remaining': 3}, role='operator', code='constraint')

    def test_lot_pads(self):
        response = self.call('lot-pads', {'lot': 'CP'}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_reachable_by_depth(self):
        response = self.call('reachable-by-depth', {'lo': 6, 'hi': 10}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_finish_qty(self):
        response = self.call('finish-qty', {'lot': 'CP'}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_squish_ranges(self):
        response = self.call('squish-ranges', {'max_stiffness': 30}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_recall_queue(self):
        response = self.call('recall-queue', {}, role='admin')
        self.assertEqual(response['count'], 0)

    def test_reject_revision_for_lot_recall(self):
        self.rejected(409, 'recall-pads', {'pad': 'pad-4', 'revision': 2}, role='admin', code='stale_revision')
