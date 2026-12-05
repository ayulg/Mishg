"""Tiny reference server that follows docs/TRIAGE_CONTRACT.md, so the contract tests can be
tried before the shared service exists:  python tests/mock_triage_server.py
then set TRIAGE_URL=http://127.0.0.1:8765/api/triage"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
from triage import triage  # noqa: E402

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
            if not isinstance(data, dict):
                raise ValueError
            code, body = 200, triage(data)  # raises ValueError on invalid values
        except Exception:
            code, body = 422, {'error': 'invalid input'}
        out = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    HTTPServer(('127.0.0.1', 8765), H).serve_forever()
