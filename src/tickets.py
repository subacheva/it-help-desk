"""UC1 Submit Ticket and the centralized Ticket lifecycle from Lab 3."""
from contextlib import contextmanager
from datetime import datetime, timezone


class TicketError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


STATES = ('Submitted', 'InProgress', 'Resolved', 'Closed', 'Cancelled')
EVENTS = ('assign', 'resolve', 'confirm', 'cancel')
TRANSITIONS = {
    ('Submitted', 'assign'): 'InProgress',
    ('InProgress', 'resolve'): 'Resolved',
    ('Resolved', 'confirm'): 'Closed',
    ('Submitted', 'cancel'): 'Cancelled',
    ('InProgress', 'cancel'): 'Cancelled',
}


def next_state(state, event, *, engineer_exists=False, assigned_engineer=False,
               requester=False, resolution=''):
    """The only decision point for transitions, including guards."""
    target = TRANSITIONS.get((state, event))
    if target is None:
        raise TicketError(f"'{event}' is not allowed when Ticket is {state}")
    if event == 'assign' and not engineer_exists:
        raise TicketError('SupportEngineer does not exist', 404)
    if event == 'resolve':
        if not assigned_engineer:
            raise TicketError('Only the assigned SupportEngineer may resolve Ticket', 403)
        if not isinstance(resolution, str) or not resolution.strip():
            raise TicketError('Resolution must not be empty', 400)
    if event in ('confirm', 'cancel') and not requester:
        raise TicketError('Only the requesting Employee may perform this event', 403)
    return target


@contextmanager
def transaction(db):
    # Serialize the read-check-write operation; a stale client cannot skip the current state.
    db.execute('BEGIN IMMEDIATE')
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def positive_id(value, name):
    if type(value) is not int or value < 1:
        raise TicketError(f'{name} must be a positive integer', 400)
    return value


def clean_text(value, name, maximum):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
        raise TicketError(f'{name} must contain 1-{maximum} characters after trimming', 400)
    return value.strip()


def serialize(row):
    return {target: row[source] for source, target in (
        ('id', 'id'), ('employee_id', 'employeeId'), ('service_id', 'serviceId'),
        ('engineer_id', 'engineerId'), ('subject', 'subject'), ('description', 'description'),
        ('submitted_at', 'submittedAt'), ('status', 'status'), ('resolution', 'resolution'))}


def get_ticket(db, ticket_id):
    positive_id(ticket_id, 'ticketId')
    row = db.execute('SELECT * FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
    if row is None:
        raise TicketError('Ticket does not exist', 404)
    return serialize(row)


def submit_ticket(db, employee_id, service_id, subject, description):
    """Steps 2-5; BR-1, BR-5, BR-7. Outbox simulates Email Service."""
    positive_id(employee_id, 'employeeId')
    positive_id(service_id, 'serviceId')
    subject = clean_text(subject, 'Subject', 120)
    description = clean_text(description, 'Description', 2000)
    with transaction(db):
        employee = db.execute('SELECT id FROM employees WHERE id = ?', (employee_id,)).fetchone()
        service = db.execute('SELECT * FROM it_services WHERE id = ?', (service_id,)).fetchone()
        if employee is None or service is None:  # UC1 extension 2c
            raise TicketError('Employee or ITService does not exist', 404)
        if not service['accepting_tickets']:  # UC1 extension 2b
            raise TicketError('ITService is not accepting tickets', 409)
        now = datetime.now(timezone.utc).isoformat()
        cursor = db.execute(
            'INSERT INTO tickets (employee_id, service_id, subject, description, submitted_at, status)'
            ' VALUES (?, ?, ?, ?, ?, ?)',
            (employee_id, service_id, subject, description, now, 'Submitted'))
        ticket_id = cursor.lastrowid
        db.execute('INSERT INTO outbox (recipient, subject, created_at) VALUES (?, ?, ?)',
                   ('support@example.test', f'Ticket #{ticket_id}: {subject}', now))
        # Read before commit to make the returned result part of this transaction.
        result = get_ticket(db, ticket_id)
    return result


def change_ticket(db, ticket_id, event, actor_id, resolution=None):
    positive_id(ticket_id, 'ticketId')
    positive_id(actor_id, 'actorId')
    with transaction(db):
        ticket = get_ticket(db, ticket_id)
        engineer = db.execute('SELECT id FROM support_engineers WHERE id = ?', (actor_id,)).fetchone()
        target = next_state(
            ticket['status'], event, engineer_exists=engineer is not None,
            assigned_engineer=ticket['engineerId'] == actor_id,
            requester=ticket['employeeId'] == actor_id, resolution=resolution)
        engineer_id = actor_id if event == 'assign' else ticket['engineerId']
        stored_resolution = resolution.strip() if event == 'resolve' else ticket['resolution']
        db.execute('UPDATE tickets SET status = ?, engineer_id = ?, resolution = ? WHERE id = ?',
                   (target, engineer_id, stored_resolution, ticket_id))
        result = get_ticket(db, ticket_id)
    return result
