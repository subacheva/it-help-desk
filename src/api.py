"""Local HTTP adapter. Identity is supplied by the demo client, not authenticated."""
import argparse
import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import db
import tickets


def make_server(database_path, host='127.0.0.1', port=8000):
    db.initialize(database_path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send_json(self, status, body):
            data = json.dumps(body, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def read_json(self):
            if self.headers.get_content_type() != 'application/json':
                raise tickets.TicketError('Content-Type must be application/json', 415)
            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                raise tickets.TicketError('Invalid Content-Length', 400) from None
            if not 1 <= length <= 32768:
                raise tickets.TicketError('JSON body must contain 1-32768 bytes', 400)
            try:
                body = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeDecodeError):
                raise tickets.TicketError('Invalid JSON body', 400) from None
            if not isinstance(body, dict):
                raise tickets.TicketError('JSON body must be an object', 400)
            return body

        def handle_request(self):
            try:
                parts = [p for p in urlsplit(self.path).path.split('/') if p]
                with closing(db.connect(database_path)) as connection:
                    if self.command == 'GET' and parts == ['services']:
                        rows = connection.execute(
                            'SELECT s.id, s.name, s.accepting_tickets, c.name AS category'
                            ' FROM it_services s JOIN categories c ON c.id = s.category_id ORDER BY s.id')
                        self.send_json(200, [dict(id=r['id'], name=r['name'],
                            acceptingTickets=bool(r['accepting_tickets']), category=r['category'])
                            for r in rows])
                        return
                    if self.command == 'GET' and len(parts) == 2 and parts[0] == 'tickets':
                        self.send_json(200, tickets.get_ticket(connection, self.route_id(parts[1])))
                        return
                    if self.command == 'POST' and parts == ['tickets']:
                        body = self.read_json()
                        result = tickets.submit_ticket(connection, body.get('employeeId'),
                            body.get('serviceId'), body.get('subject'), body.get('description'))
                        self.send_json(201, result)
                        return
                    if (self.command == 'POST' and len(parts) == 3 and parts[0] == 'tickets'
                            and parts[2] in tickets.EVENTS):
                        body = self.read_json()
                        result = tickets.change_ticket(connection, self.route_id(parts[1]), parts[2],
                            body.get('actorId'), body.get('resolution'))
                        self.send_json(200, result)
                        return
                    raise tickets.TicketError('Route does not exist', 404)
            except tickets.TicketError as error:
                self.send_json(error.status, {'error': str(error)})
            except sqlite3.Error:
                self.send_json(503, {'error': 'Storage unavailable; operation was not saved'})

        @staticmethod
        def route_id(value):
            try:
                return int(value)
            except ValueError:
                raise tickets.TicketError('ticketId must be a positive integer', 400) from None

        do_GET = handle_request
        do_POST = handle_request

    return ThreadingHTTPServer((host, port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default='helpdesk.db')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    server = make_server(Path(args.db), port=args.port)
    print(f'IT Help Desk API: http://127.0.0.1:{server.server_port}; database: {args.db}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
