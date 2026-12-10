from tests.base import ScenarioCase


class BusinessTests(ScenarioCase):
    def test_read_installed_business_record(self):
        response = self.call('relief-record', {'relief': 'relief-B'}, role='viewer')
        self.assertEqual(response['found'], True)

    def test_reject_nonconforming_field(self):
        self.rejected(400, 'register-relief', {'relief': None, 'case_room': 'west', 'mouth': 25, 'depth': 10, 'limit_force': 120, 'finish': 'cork'}, role='admin', code='invalid_input')

    def test_reject_writer_with_insufficient_role(self):
        self.rejected(403, 'register-relief', {'relief': 'relief-B', 'case_room': 'west', 'mouth': 25, 'depth': 10, 'limit_force': 120, 'finish': 'cork'}, role='viewer', code='forbidden')

    def test_reject_missing_reference(self):
        self.rejected(404, 'relief-record', {'relief': 'not-registered'}, role='viewer', code='missing_record')

    def test_reject_duplicate_business_key(self):
        self.rejected(409, 'register-relief', {'relief': 'relief-B', 'case_room': 'west', 'mouth': 25, 'depth': 10, 'limit_force': 120, 'finish': 'cork'}, role='admin', code='constraint')

    def test_case_reliefs(self):
        response = self.call('case-reliefs', {'case_room': 'west'}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_finish_conflicts(self):
        response = self.call('finish-conflicts', {'case_room': 'west', 'finish': 'felt'}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_pressure_windows(self):
        response = self.call('pressure-windows', {'ceiling': 130}, role='operator')
        self.assertEqual(response['count'], 1)

    def test_closed_reliefs(self):
        response = self.call('closed-reliefs', {'case_room': 'west'}, role='admin')
        self.assertEqual(response['count'], 0)

    def test_throats(self):
        response = self.call('throats', {'low': 23, 'high': 26}, role='viewer')
        self.assertEqual(response['count'], 1)

    def test_reject_nonconforming_surface(self):
        self.rejected(400, 'register-relief', {'relief': 'relief-B', 'case_room': 'west', 'mouth': 25, 'depth': 10, 'limit_force': 120, 'finish': 'lead'}, role='admin', code='invalid_finish')
