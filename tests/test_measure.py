from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('measure-record', {'measurement': 'cal-7'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'read-caliper', {'measurement': None, 'pad': 'pad-4', 'measured_width': 25, 'measured_depth': 8, 'press_force': 52, 'operator': 'Nora'}, role='operator', code='invalid_input')

    def test_reject_missing_reference(self):
        self.rejected(404, 'measure-record', {'measurement': 'not-registered'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'read-caliper', {'measurement': 'cal-7', 'pad': 'pad-4', 'measured_width': 25, 'measured_depth': 8, 'press_force': 52, 'operator': 'Nora'}, role='operator', code='constraint')

    def test_sample_history(self):
        response = self.call('sample-history', {'pad': 'pad-4'}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_operator_gauges(self):
        response = self.call('operator-gauges', {'operator': 'Nora'}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_caliper_bounds(self):
        response = self.call('caliper-bounds', {'width': 25, 'depth': 8}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_low_force_samples(self):
        response = self.call('low-force-samples', {'cap': 95}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_discard_list(self):
        response = self.call('discard-list', {}, role='admin')
        self.assertEqual(response['count'], 0)

    def test_reject_impossible_dimensions(self):
        self.rejected(409, 'read-caliper', {'measurement': 'bad', 'pad': 'pad-4', 'measured_width': 30, 'measured_depth': 8, 'press_force': 52, 'operator': 'Nora'}, role='operator', code='misread_dimensions')
