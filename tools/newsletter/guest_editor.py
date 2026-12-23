#!/usr/bin/env python3
"""Local page to choose who gets the newsletter, and in which language.
Reads and writes guests.csv (private, gitignored). Only reachable from this
computer:  python3 tools/newsletter/guest_editor.py  ->  http://localhost:8002
"""

import csv
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUESTS = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "guests.csv"
PORT = int(os.environ.get("PORT", 8002))
FIELDS = ["send", "lang", "name", "email", "group", "note", "unsubscribed"]
HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}


def load() -> list:
    if not GUESTS.exists():
        return []
    with GUESTS.open(newline="", encoding="utf-8-sig") as handle:
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(handle)]
    return [{field: row.get(field, "") for field in FIELDS} for row in rows]


def check(rows) -> list:
    clean, seen = [], set()
    for row in rows:
        row = {field: str(row.get(field, "")).strip() for field in FIELDS}
        if row["lang"] not in ("en", "fr") or row["send"] not in ("yes", "no"):
            raise ValueError(f"{row['name']}: bad language or send value")
        if row["send"] == "yes":
            email = row["email"].lower()
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                raise ValueError(f"{row['name']}: needs a valid email to be sent to")
            if email in seen:
                raise ValueError(f"{row['name']}: {email} is on the list twice")
            seen.add(email)
        clean.append(row)
    if not clean:
        raise ValueError("empty list, nothing saved")
    return clean


def save(rows: list) -> None:
    (HERE / "out").mkdir(exist_ok=True)
    temp = HERE / "out" / "guests-saving.csv"
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temp, GUESTS)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status: int, body: str, kind: str = "application/json") -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self) -> bool:
        # other websites open in the browser must not be able to read or change the list
        origin = self.headers.get("Origin")
        ok = self.headers.get("Host") in HOSTS and (not origin or origin.removeprefix("http://") in HOSTS)
        if not ok:
            self.reply(403, '{"error": "local use only"}')
        return ok

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == "/":
            self.reply(200, (HERE / "guest_editor.html").read_text(encoding="utf-8"), "text/html")
        elif self.path == "/guests":
            self.reply(200, json.dumps(load()))
        else:
            self.reply(404, "{}")

    def do_POST(self):
        if not self.allowed():
            return
        if self.path != "/guests" or self.headers.get("Content-Type") != "application/json":
            return self.reply(400, '{"error": "bad request"}')
        try:
            rows = check(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)))))
            save(rows)
        except (ValueError, AttributeError, TypeError) as err:
            return self.reply(400, json.dumps({"error": str(err)}))
        self.reply(200, json.dumps({"saved": len(rows)}))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Guest list: http://localhost:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
