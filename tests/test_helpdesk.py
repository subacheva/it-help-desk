"""Independent expectations from the use case and state-event table."""
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import api
import db
import tickets


class DatabaseCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'test.db'
        db.initialize(self.path)
        self.connection = db.connect(self.path)
        self.addCleanup(self.connection.close)

    def submit(self, **changes):
        args = dict(employee_id=1, service_id=1, subject='VPN unavailable',
                    description='VPN connection fails from the office laptop.')
        args.update(changes)
        return tickets.submit_ticket(self.connection, **args)

    def counts(self):
        return tuple(self.connection.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                     for table in ('tickets', 'outbox'))


class SubmissionTests(DatabaseCase):
    def test_TC1_success_stores_ticket_and_pending_notification(self):
        result = self.submit()
        self.assertEqual(result['status'], 'Submitted')
        self.assertIsNone(result['engineerId'])
        self.assertEqual(self.counts(), (1, 1))
        mail = self.connection.execute('SELECT * FROM outbox').fetchone()
        self.assertIn(f"#{result['id']}", mail['subject'])
        self.assertEqual(mail['recipient'], 'support@example.test')
        self.assertIsNone(mail['sent_at'])

    def test_TC2_invalid_text_does_not_write(self):
        for field, value in [('subject', ''), ('subject', '  '), ('subject', 'x' * 121),
                             ('description', ''), ('description', 'x' * 2001), ('subject', 7)]:
            with self.subTest(field=field, value=str(value)[:10]):
                with self.assertRaises(tickets.TicketError) as caught:
                    self.submit(**{field: value})
                self.assertEqual(caught.exception.status, 400)
                self.assertEqual(self.counts(), (0, 0))

    def test_text_boundaries_and_trimming(self):
        result = self.submit(subject=' ' + 'x' * 120 + ' ', description='x' * 2000)
        self.assertEqual(len(result['subject']), 120)
        self.assertEqual(len(result['description']), 2000)

    def test_TC3_unavailable_service_does_not_write(self):
        with self.assertRaisesRegex(tickets.TicketError, 'not accepting') as caught:
            self.submit(service_id=2)
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(self.counts(), (0, 0))

    def test_missing_employee_or_service_does_not_write(self):
        for args in ({'employee_id': 999}, {'service_id': 999}):
            with self.subTest(args=args):
                with self.assertRaises(tickets.TicketError) as caught:
                    self.submit(**args)
                self.assertEqual(caught.exception.status, 404)
                self.assertEqual(self.counts(), (0, 0))

    def test_invalid_identifiers_are_refused(self):
        for value in (True, 0, -1, 1.5, '1', None):
            with self.subTest(value=value):
                with self.assertRaises(tickets.TicketError):
                    self.submit(employee_id=value)
        self.assertEqual(self.counts(), (0, 0))

    def test_TC9_outbox_failure_rolls_back_ticket(self):
        self.connection.execute("CREATE TRIGGER fail_outbox BEFORE INSERT ON outbox"
                                " BEGIN SELECT RAISE(ABORT, 'simulated storage failure'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.submit()
        self.assertEqual(self.counts(), (0, 0))
        self.assertFalse(self.connection.in_transaction)

    def test_persistence_and_repeatable_initialization(self):
        result = self.submit()
        db.initialize(self.path)
        with closing(db.connect(self.path)) as reopened:
            self.assertEqual(tickets.get_ticket(reopened, result['id']), result)
            self.assertEqual(reopened.execute('SELECT count(*) FROM employees').fetchone()[0], 2)
            self.assertEqual(reopened.execute('SELECT count(*) FROM outbox').fetchone()[0], 1)

    def test_schema_constraints_and_foreign_keys(self):
        self.submit()
        self.assertEqual(self.connection.execute('PRAGMA foreign_keys').fetchone()[0], 1)
        invalid_updates = ["employee_id = 999", "service_id = 999", "engineer_id = 999",
                           "status = 'Unknown'", "status = 'InProgress'", "subject = ''",
                           "status = 'Resolved', engineer_id = 1, resolution = NULL"]
        for update in invalid_updates:
            with self.subTest(update=update):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.connection.execute(f'UPDATE tickets SET {update} WHERE id = 1')
        self.assertEqual(tickets.get_ticket(self.connection, 1)['status'], 'Submitted')


class StateMachineTests(unittest.TestCase):
    def test_every_allowed_transition(self):
        expected = [('Submitted', 'assign', 'InProgress'), ('InProgress', 'resolve', 'Resolved'),
                    ('Resolved', 'confirm', 'Closed'), ('Submitted', 'cancel', 'Cancelled'),
                    ('InProgress', 'cancel', 'Cancelled')]
        for source, event, target in expected:
            with self.subTest(source=source, event=event):
                self.assertEqual(tickets.next_state(source, event, engineer_exists=True,
                    assigned_engineer=True, requester=True, resolution='Fixed'), target)

    def test_all_fifteen_forbidden_state_event_pairs(self):
        expected_allowed = {('Submitted', 'assign'), ('InProgress', 'resolve'),
                            ('Resolved', 'confirm'), ('Submitted', 'cancel'), ('InProgress', 'cancel')}
        checked = 0
        for state in ('Submitted', 'InProgress', 'Resolved', 'Closed', 'Cancelled'):
            for event in ('assign', 'resolve', 'confirm', 'cancel'):
                if (state, event) not in expected_allowed:
                    with self.subTest(state=state, event=event):
                        with self.assertRaises(tickets.TicketError):
                            tickets.next_state(state, event, engineer_exists=True,
                                assigned_engineer=True, requester=True, resolution='Fixed')
                    checked += 1
        self.assertEqual(checked, 15)

    def test_guards_reject_missing_engineer_wrong_actor_or_empty_resolution(self):
        cases = [('Submitted', 'assign', {}), ('InProgress', 'resolve', {'resolution': 'Fixed'}),
                 ('InProgress', 'resolve', {'assigned_engineer': True, 'resolution': ' '}),
                 ('Resolved', 'confirm', {}), ('Submitted', 'cancel', {})]
        for state, event, guards in cases:
            with self.subTest(state=state, event=event, guards=guards):
                with self.assertRaises(tickets.TicketError):
                    tickets.next_state(state, event, **guards)


class LifecycleTests(DatabaseCase):
    def change(self, event, actor=1, **kwargs):
        return tickets.change_ticket(self.connection, 1, event, actor, **kwargs)

    def test_TC4_full_lifecycle_and_effects(self):
        self.submit()
        result = self.change('assign')
        self.assertEqual((result['status'], result['engineerId']), ('InProgress', 1))
        result = self.change('resolve', resolution=' Reset VPN configuration. ')
        self.assertEqual((result['status'], result['resolution']), ('Resolved', 'Reset VPN configuration.'))
        self.assertEqual(self.change('confirm')['status'], 'Closed')

    def test_TC5_cancel_then_stale_resolution_is_rejected(self):
        self.submit()
        self.change('assign')
        before = self.change('cancel')
        with self.assertRaises(tickets.TicketError):
            self.change('resolve', resolution='Fixed')
        self.assertEqual(tickets.get_ticket(self.connection, 1), before)
        self.assertEqual(self.counts(), (1, 1))

    def test_cancel_submitted(self):
        self.submit()
        self.assertEqual(self.change('cancel')['status'], 'Cancelled')

    def test_TC6_empty_resolution_is_rejected_without_change(self):
        self.submit()
        before = self.change('assign')
        with self.assertRaises(tickets.TicketError):
            self.change('resolve', resolution='  ')
        self.assertEqual(tickets.get_ticket(self.connection, 1), before)

    def test_TC7_only_requester_can_confirm(self):
        self.submit()
        self.change('assign')
        before = self.change('resolve', resolution='Fixed')
        with self.assertRaises(tickets.TicketError) as caught:
            self.change('confirm', actor=2)
        self.assertEqual(caught.exception.status, 403)
        self.assertEqual(tickets.get_ticket(self.connection, 1), before)

    def test_only_requester_can_cancel(self):
        before = self.submit()
        with self.assertRaises(tickets.TicketError) as caught:
            self.change('cancel', actor=2)
        self.assertEqual(caught.exception.status, 403)
        self.assertEqual(tickets.get_ticket(self.connection, 1), before)

    def test_only_assigned_engineer_can_resolve(self):
        self.submit()
        before = self.change('assign')
        with self.assertRaises(tickets.TicketError) as caught:
            self.change('resolve', actor=2, resolution='Fixed')
        self.assertEqual(caught.exception.status, 403)
        self.assertEqual(tickets.get_ticket(self.connection, 1), before)

    def test_unknown_engineer_assignment_keeps_submitted(self):
        before = self.submit()
        with self.assertRaises(tickets.TicketError) as caught:
            self.change('assign', actor=999)
        self.assertEqual(caught.exception.status, 404)
        self.assertEqual(tickets.get_ticket(self.connection, 1), before)

    def test_two_connections_cannot_assign_same_ticket_twice(self):
        self.submit()
        with closing(db.connect(self.path)) as other:
            self.change('assign')
            with self.assertRaises(tickets.TicketError):
                tickets.change_ticket(other, 1, 'assign', 2)
        self.assertEqual(tickets.get_ticket(self.connection, 1)['engineerId'], 1)


class ApiTests(DatabaseCase):
    def start_server(self):
        server = api.make_server(self.path, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, thread

    @staticmethod
    def stop_server(server, thread):
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    def request(self, server, path, body=None, raw=None, content_type='application/json'):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        request = Request(f'http://127.0.0.1:{server.server_port}{path}', data=data,
                          headers={'Content-Type': content_type})
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def test_http_success_and_all_submission_extensions(self):
        server, thread = self.start_server()
        try:
            catalog_status, catalog = self.request(server, '/services')
            self.assertEqual(catalog_status, 200)
            self.assertEqual(catalog[0], {'id': 1, 'name': 'Company VPN',
                'acceptingTickets': True, 'category': 'Infrastructure'})
            body = dict(employeeId=1, serviceId=1, subject='VPN unavailable', description='Cannot connect.')
            status, result = self.request(server, '/tickets', body)
            self.assertEqual((status, result['status']), (201, 'Submitted'))
            cases = [(dict(body, subject=''), 400), (dict(body, serviceId=2), 409),
                     (dict(body, serviceId=999), 404), (dict(body, employeeId=999), 404)]
            for request_body, expected in cases:
                with self.subTest(expected=expected, body=request_body):
                    code, error = self.request(server, '/tickets', request_body)
                    self.assertEqual(code, expected)
                    self.assertIn('error', error)
                    self.assertEqual(self.counts(), (1, 1))
        finally:
            self.stop_server(server, thread)

    def test_http_storage_failure_returns_503_and_rolls_back(self):
        self.connection.execute("CREATE TRIGGER fail_outbox BEFORE INSERT ON outbox"
                                " BEGIN SELECT RAISE(ABORT, 'storage failure'); END")
        server, thread = self.start_server()
        try:
            status, error = self.request(server, '/tickets', dict(employeeId=1, serviceId=1,
                                        subject='VPN', description='Failure'))
            self.assertEqual(status, 503)
            self.assertIn('not saved', error['error'])
            self.assertEqual(self.counts(), (0, 0))
        finally:
            self.stop_server(server, thread)

    def test_TC8_server_restart_preserves_ticket(self):
        server, thread = self.start_server()
        try:
            _, result = self.request(server, '/tickets', dict(employeeId=1, serviceId=1,
                                        subject='VPN', description='Failure'))
        finally:
            self.stop_server(server, thread)
        server, thread = self.start_server()
        try:
            status, stored = self.request(server, f"/tickets/{result['id']}")
            self.assertEqual(status, 200)
            self.assertEqual(stored, result)
        finally:
            self.stop_server(server, thread)

    def test_http_malformed_requests_and_routes(self):
        server, thread = self.start_server()
        try:
            for raw in (b'{', b'[]', b'null', b''):
                with self.subTest(raw=raw):
                    self.assertEqual(self.request(server, '/tickets', raw=raw)[0], 400)
            self.assertEqual(self.request(server, '/tickets', raw=b'{}', content_type='text/plain')[0], 415)
            self.assertEqual(self.request(server, '/unknown')[0], 404)
            self.assertEqual(self.request(server, '/tickets/abc')[0], 400)
            self.assertEqual(self.request(server, '/tickets/999')[0], 404)
            self.assertEqual(self.counts(), (0, 0))
        finally:
            self.stop_server(server, thread)

    def test_http_lifecycle_guards(self):
        self.submit()
        server, thread = self.start_server()
        try:
            self.assertEqual(self.request(server, '/tickets/1/assign', {'actorId': 1})[0], 200)
            self.assertEqual(self.request(server, '/tickets/1/resolve', {'actorId': 2, 'resolution': 'Fixed'})[0], 403)
            self.assertEqual(self.request(server, '/tickets/1/resolve', {'actorId': 1, 'resolution': 'Fixed'})[0], 200)
            self.assertEqual(self.request(server, '/tickets/1/confirm', {'actorId': 1})[0], 200)
            self.assertEqual(self.request(server, '/tickets/1/cancel', {'actorId': 1})[0], 409)
        finally:
            self.stop_server(server, thread)


if __name__ == '__main__':
    unittest.main()
