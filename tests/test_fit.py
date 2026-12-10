from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_reject_nonconforming_field(self):
        self.rejected(400, 'prove-fit', {'pair': None, 'relief': 'relief-B', 'pad': 'pad-4', 'measurement': 'cal-7', 'expected_version': 1}, role='operator', code='invalid_input')

    def test_reject_missing_reference(self):
        self.rejected(404, 'fit-record', {'pair': 'not-registered'}, role='viewer', code='missing_record')

    def test_fit_by_case(self):
        response = self.call('fit-by-case', {'case_room': 'west'}, role='operator')
        self.assertEqual(response['count'], 0)

    def test_fit_by_measurement(self):
        response = self.call('fit-by-measurement', {'measurement': 'cal-7'}, role='operator')
        self.assertEqual(response['count'], 0)

    def test_superseded_fits(self):
        response = self.call('superseded-fits', {}, role='admin')
        self.assertEqual(response['count'], 0)

    def test_candidate_counts(self):
        response = self.call('candidate-counts', {'lot': 'CP'}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_reject_stale_caliper_version(self):
        self.rejected(409, 'prove-fit', {'pair': 'fit-5', 'relief': 'relief-B', 'pad': 'pad-4', 'measurement': 'cal-7', 'expected_version': 2}, role='operator', code='fit_invalid')
