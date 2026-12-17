"""Start real API processes, exercise HTTP, restart and save observed evidence."""
import argparse
import json
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def run(root):
    with tempfile.TemporaryDirectory(prefix='helpdesk-smoke-') as directory:
        database = Path(directory) / 'smoke.db'
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            port = probe.getsockname()[1]
        base = f'http://127.0.0.1:{port}'

        def request(path, body=None):
            data = None if body is None else json.dumps(body).encode('utf-8')
            req = Request(base + path, data=data, headers={'Content-Type': 'application/json'})
            try:
                response = urlopen(req, timeout=3)
            except HTTPError as error:
                response = error
            with response:
                return {'status': response.status, 'body': json.loads(response.read())}

        def start():
            process = subprocess.Popen([sys.executable, 'src/api.py', '--db', str(database),
                                        '--port', str(port)], cwd=root,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError('API exited before readiness')
                try:
                    if request('/services')['status'] == 200:
                        return process
                except (URLError, TimeoutError):
                    time.sleep(0.1)
            process.terminate()
            process.wait(timeout=5)
            raise RuntimeError('API readiness timed out')

        def stop(process):
            process.terminate()
            process.wait(timeout=5)

        process = start()
        body = {'employeeId': 1, 'serviceId': 1, 'subject': 'VPN unavailable',
                'description': 'VPN connection fails from the office laptop.'}
        try:
            success = request('/tickets', body)
            assert success['status'] == 201, success
            refused_body = dict(body, serviceId=2)
            refused = request('/tickets', refused_body)
            assert refused['status'] == 409, refused
            invalid = request('/tickets', dict(body, subject=''))
            assert invalid['status'] == 400, invalid
        finally:
            stop(process)
        process = start()
        try:
            persisted = request('/tickets/1')
            assert persisted == dict(success, status=200), persisted
        finally:
            stop(process)
        connection = sqlite3.connect(database)
        try:
            counts = {name: connection.execute(f'SELECT count(*) FROM {name}').fetchone()[0]
                      for name in ('tickets', 'outbox')}
            assert counts == {'tickets': 1, 'outbox': 1}, counts
        finally:
            connection.close()
        return {'checkedAtUtc': datetime.now(timezone.utc).isoformat(),
                'python': sys.version.split()[0], 'request': body, 'success': success,
                'refusedRequest': refused_body, 'refused': refused, 'invalid': invalid,
                'afterProcessRestart': persisted, 'countsAfterRefusals': counts}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    evidence = run(root)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
