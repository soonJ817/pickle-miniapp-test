"""피클 미니앱 ↔ 우리 서버 시험용 받는 서버(파이썬 표준 라이브러리만).

- 열쇠(RECEIVER_KEY 환경 변수)가 맞지 않으면 모든 요청에 404 — 주소를 우연히 안 사람이 못 쓰게.
- GET  /ping?k=열쇠      → {"ok": true, "from": "terra-receiver", "time": …, "note": RECEIVER_NOTE}
- POST /ingest?k=열쇠    → 받은 몸통(JSON이든 글이든)을 INBOX 폴더에 시각 이름 파일로 저장, {"ok": true, "bytes": n}
- GET  /inbox?k=열쇠     → 받은 파일 수와 마지막 시각
받은 내용은 이 맥의 INBOX 폴더에만 남는다.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

KEY = os.environ["RECEIVER_KEY"]
INBOX = os.environ.get("RECEIVER_INBOX") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "inbox")
NOTE = os.environ.get("RECEIVER_NOTE", "우리 서버에서 보낸 인사")
KST = timezone(timedelta(hours=9))
MAX_BODY = 2_000_000


def now():
    return datetime.now(KST).isoformat(timespec="seconds")


class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self):
        q = parse_qs(urlparse(self.path).query)
        return (q.get("k") or [""])[0] == KEY or self.headers.get("X-Key") == KEY

    def do_GET(self):
        if not self._authed():
            return self._send(404, {"ok": False})
        path = urlparse(self.path).path
        if path == "/ping":
            return self._send(200, {"ok": True, "from": "terra-receiver", "time": now(), "note": NOTE})
        if path == "/inbox":
            files = sorted(os.listdir(INBOX)) if os.path.isdir(INBOX) else []
            return self._send(200, {"ok": True, "count": len(files), "last": files[-1] if files else None})
        return self._send(404, {"ok": False})

    def do_POST(self):
        if not self._authed() or urlparse(self.path).path != "/ingest":
            return self._send(404, {"ok": False})
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send(413, {"ok": False, "detail": "too large"})
        data = self.rfile.read(n)
        os.makedirs(INBOX, exist_ok=True)
        name = datetime.now(KST).strftime("%Y%m%d-%H%M%S-%f") + ".txt"
        with open(os.path.join(INBOX, name), "wb") as f:
            f.write(data)
        print(f"{now()} 받음 {n}바이트 → {name}", flush=True)
        return self._send(200, {"ok": True, "bytes": n, "saved_at": now()})

    def log_message(self, fmt, *args):
        sys.stdout.write(f"{now()} {self.address_string()} {fmt % args}\n".replace(KEY, "<열쇠>"))
        sys.stdout.flush()


if __name__ == "__main__":
    port = int(os.environ.get("RECEIVER_PORT") or 8787)
    print(f"{now()} 듣기 127.0.0.1:{port}, 받은편 {INBOX}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
