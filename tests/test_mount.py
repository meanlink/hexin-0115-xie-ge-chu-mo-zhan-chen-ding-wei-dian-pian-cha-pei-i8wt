from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_reject_nonconforming_field(self):
        self.rejected(400, 'mount-spacer', {'fixing': None, 'pair': 'fit-5', 'case_room': 'west', 'pair_generation': 1}, role='admin', code='invalid_input')

    def test_reject_writer_with_insufficient_role(self):
        self.rejected(403, 'mount-spacer', {'fixing': 'h-7', 'pair': 'fit-5', 'case_room': 'west', 'pair_generation': 1}, role='viewer', code='forbidden')

    def test_reject_missing_reference(self):
        self.rejected(404, 'mount-record', {'fixing': 'not-registered'}, role='viewer', code='missing_record')

    def test_case_mountings(self):
        response = self.call('case-mountings', {'case_room': 'west'}, role='viewer')
        self.assertEqual(response['count'], 0)

    def test_active_mountings(self):
        response = self.call('active-mountings', {'case_room': 'west'}, role='viewer')
        self.assertEqual(response['count'], 0)

    def test_inspect_mountings(self):
        response = self.call('inspect-mountings', {}, role='operator')
        self.assertEqual(response['count'], 0)

    def test_supplier_exposure(self):
        response = self.call('supplier-exposure', {'lot': 'CP'}, role='admin')
        self.assertEqual(response['count'], 0)

    def test_replacement_slots(self):
        response = self.call('replacement-slots', {'relief': 'relief-B'}, role='operator')
        self.assertEqual(response['count'], 0)

    def test_reject_missing_trim_fit(self):
        self.rejected(404, 'mount-spacer', {'fixing': 'h-7', 'pair': 'fit-5', 'case_room': 'west', 'pair_generation': 1}, role='admin', code='missing_record')

    def test_reconcile_gauge_discard_without_stock_refund(self):
        response = self.call('prove-fit', {'pair': 'fit-5', 'relief': 'relief-B', 'pad': 'pad-4', 'measurement': 'cal-7', 'expected_version': 1}, role='operator')

        response = self.call('mount-spacer', {'fixing': 'h-7', 'pair': 'fit-5', 'case_room': 'west', 'pair_generation': 1}, role='admin')
        self.assertEqual(response['pair'], 'fit-5')
        response = self.call('discard-gauge', {'measurement': 'cal-7', 'revision': 1}, role='admin')

        response = self.call('reinspect-mountings', {}, role='admin')
        self.assertEqual(response['inspection'], ['h-7'])
        response = self.call('pad-record', {'pad': 'pad-4'}, role='viewer')
        self.assertEqual(response['remaining'], 2)
        response = self.call('mount-footprint', {'case_room': 'west'}, role='operator')
        self.assertEqual(response['count'], 1)
        response = self.call('fit-margins', {'relief': 'relief-B'}, role='operator')
        self.assertEqual(response['count'], 1)
