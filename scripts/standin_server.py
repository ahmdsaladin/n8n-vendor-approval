"""Local stand-in for the two Google APIs the workflow calls.

Implements just enough of the Sheets append/read and Gmail send endpoints for the ten test cases,
records every call, and serves the recorded state at /_state so the evidence is inspectable.

Run: python3 standin_server.py 9999
"""
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

LOCK = threading.Lock()
SHEETS = {}     # spreadsheet_id -> { tab: [ [cells...], ... ] }
MAIL = []       # {to, subject, body, raw_len}
CALLS = []      # {method, path, query, body_bytes}
FAILS = set()   # "spreadsheet_id/tab" combos that should return 403, for the failure case


def tab_of(range_str):
    return range_str.split("!")[0]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/_state":
            with LOCK:
                return self._send(200, {"sheets": SHEETS, "mail": MAIL, "calls": CALLS})
        m = re.match(r"^/v4/spreadsheets/([^/]+)/values/(.+)$", u.path)
        if m:
            sid, rng = m.group(1), unquote(m.group(2))
            tab = tab_of(rng)
            with LOCK:
                CALLS.append({"method": "GET", "path": self.path, "sheet": sid, "tab": tab})
                rows = SHEETS.get(sid, {}).get(tab, [])
            return self._send(200, {"range": rng, "values": rows})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path)
        raw = self._body()
        if u.path == "/_reset":
            with LOCK:
                SHEETS.clear(); MAIL.clear(); CALLS.clear(); FAILS.clear()
            return self._send(200, {"ok": True})
        if u.path == "/_fail":
            spec = json.loads(raw or b"{}")
            with LOCK:
                FAILS.add(spec.get("key", ""))
            return self._send(200, {"ok": True})
        if u.path == "/gmail/v1/users/me/messages/send":
            try:
                payload = json.loads(raw or b"{}")
            except Exception:
                payload = {}
            msg = {"raw_len": len(payload.get("raw", ""))}
            rawmsg = payload.get("raw", "")
            try:
                import base64
                text = base64.urlsafe_b64decode(rawmsg + "===").decode("utf-8", "replace")
                for line in text.split("\r\n"):
                    if line.lower().startswith("to:"):
                        msg["to"] = line.split(":", 1)[1].strip()
                    if line.lower().startswith("subject:"):
                        msg["subject"] = line.split(":", 1)[1].strip()
                msg["body"] = text.split("\r\n\r\n", 1)[1] if "\r\n\r\n" in text else ""
            except Exception as e:
                msg["decode_error"] = str(e)
            with LOCK:
                MAIL.append(msg)
                CALLS.append({"method": "POST", "path": "/gmail send", "to": msg.get("to"), "subject": msg.get("subject")})
            return self._send(200, {"id": "msg-%d" % len(MAIL), "threadId": "t-%d" % len(MAIL)})
        m = re.match(r"^/v4/spreadsheets/([^/]+)/values/(.+):append$", u.path)
        if m:
            sid, rng = m.group(1), unquote(m.group(2))
            tab = tab_of(rng)
            key = sid + "/" + tab
            with LOCK:
                CALLS.append({"method": "POST", "path": self.path, "sheet": sid, "tab": tab})
                if key in FAILS:
                    return self._send(403, {"error": {"code": 403, "message": "The caller does not have permission", "status": "PERMISSION_DENIED"}})
                try:
                    payload = json.loads(raw or b"{}")
                except Exception:
                    payload = {}
                vals = payload.get("values") or []
                SHEETS.setdefault(sid, {}).setdefault(tab, []).extend(vals)
                n = len(SHEETS[sid][tab])
            return self._send(200, {"updates": {"updatedRange": "%s!A%d" % (tab, n), "updatedRows": len(vals)}})
        self._send(404, {"error": "not found"})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9999
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
