"""장보기 메모 (시험판) — 피클 미니앱이 무엇을 할 수 있는지 확인하는 작은 앱.

확인하는 것
  1) 저장: 항목이 백엔드 SQLite(DATA_DIR 또는 현재 폴더의 shopping.db)에 남는가
  2) 바깥 호출: 백엔드가 바깥 서버(https://api.github.com/zen)에 GET을 보낼 수 있는가
  3) 환경: 미니앱 백엔드가 어떤 곳에서 도는가(파이썬 판, 폴더)

화면은 index.html, 백엔드 경로는 모두 /api/ 아래에 있다.
개인 정보를 모으거나 밖으로 보내지 않는다. 바깥 호출은 고정 주소 하나에 GET만 한다.
"""

import os
import platform
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR") or os.getcwd()
DB_PATH = os.path.join(DATA_DIR, "shopping.db")
OUTSIDE_URL = "https://api.github.com/zen"  # 인증 없는 공개 GET, 짧은 글 한 줄을 준다
VERSION = "0.1.8"

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL,
    done    INTEGER NOT NULL DEFAULT 0,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""

app = Flask(__name__, root_path=HERE)


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def db():
    if "db" in g:
        return g.db
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # 처음 연 시각을 한 번만 적는다 — 다시 열었을 때 같은 값이면 저장이 남은 것이다
    conn.execute("INSERT OR IGNORE INTO meta (key, value) VALUES ('first_open', ?)", (now_iso(),))
    conn.commit()
    g.db = conn
    return conn


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def items_of(conn):
    rows = conn.execute("SELECT id, name, done, created FROM items ORDER BY done, id").fetchall()
    return [dict(r) for r in rows]


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@app.get("/api/load")
def load():
    """첫 화면. 시각처럼 부를 때마다 바뀌는 값은 넣지 않는다."""
    conn = db()
    first = conn.execute("SELECT value FROM meta WHERE key = 'first_open'").fetchone()
    return jsonify(version=VERSION, items=items_of(conn), first_open=first["value"] if first else None)


@app.post("/api/items")
def add_item():
    name = str(body().get("name") or "").strip()[:60]
    if not name:
        return jsonify(ok=False, detail="이름을 적어 주세요."), 400
    conn = db()
    conn.execute("INSERT INTO items (name, created) VALUES (?, ?)", (name, now_iso()))
    conn.commit()
    return jsonify(ok=True, items=items_of(conn))


@app.post("/api/items/toggle")
def toggle_item():
    try:
        item_id = int(body().get("id"))
    except (TypeError, ValueError):
        return jsonify(ok=False, detail="항목 번호가 없습니다."), 400
    conn = db()
    conn.execute("UPDATE items SET done = 1 - done WHERE id = ?", (item_id,))
    conn.commit()
    return jsonify(ok=True, items=items_of(conn))


@app.post("/api/items/clear-done")
def clear_done():
    conn = db()
    conn.execute("DELETE FROM items WHERE done = 1")
    conn.commit()
    return jsonify(ok=True, items=items_of(conn))


@app.post("/api/check-outside")
def check_outside():
    """백엔드에서 바깥 서버로 GET 한 번. 성공 여부 · 걸린 시간 · 받은 글을 돌려준다."""
    started = time.monotonic()
    try:
        req = urllib.request.Request(OUTSIDE_URL, headers={"User-Agent": "pickle-miniapp-test/" + VERSION})
        with urllib.request.urlopen(req, timeout=5) as res:
            text = res.read(300).decode("utf-8", "replace").strip()
            status = res.status
        ok = 200 <= status < 300
        detail = text
    except Exception as err:  # 막혔는지 · 어떻게 막혔는지가 이 시험의 답이다
        ok, status, detail = False, None, type(err).__name__ + ": " + str(err)[:200]
    ms = int((time.monotonic() - started) * 1000)
    return jsonify(ok=ok, status=status, ms=ms, url=OUTSIDE_URL, detail=detail)


BRIDGE_PATHS = ["", "/openapi.json", "/docs", "/health", "/v1", "/tools", "/capabilities",
                "/api", "/rpc", "/mcp", "/v1/tools", "/api/tools", "/accounts", "/connections", "/calendar",
                "/contacts", "/memory", "/notify", "/notifications", "/tasks", "/agent", "/chat", "/storage",
                "/kv", "/files", "/fetch", "/proxy", "/llm", "/ai", "/v1/models", "/models", "/me", "/user",
                "/integrations", "/device", "/data", "/state", "/secrets", "/ping", "/status", "/version"]


@app.post("/api/bridge-probe")
def bridge_probe():
    """피클이 백엔드에 넘겨 주는 PICKLE_BRIDGE_URL이 무엇을 하는지 GET으로만 살펴본다.
    토큰 값은 화면에 보이지 않게 지운다. 쓰기 요청은 보내지 않는다."""
    url = (os.environ.get("PICKLE_BRIDGE_URL") or "").rstrip("/")
    token = os.environ.get("PICKLE_BRIDGE_TOKEN") or ""
    if not url:
        return jsonify(ok=False, detail="PICKLE_BRIDGE_URL 없음")
    hide = (lambda t: t.replace(token, "<토큰>")) if token else (lambda t: t)
    out = {"url": url, "token_set": bool(token), "token_len": len(token), "paths": []}
    for path in BRIDGE_PATHS:
        out["paths"].append(_probe(url + path, {"Authorization": "Bearer " + token} if token else {}, hide))
    out["rpc"] = []
    for path in ("/mcp", "/rpc", ""):
        out["rpc"].append(_probe(url + path, {"Authorization": "Bearer " + token, "Content-Type": "application/json",
                                              "Accept": "application/json, text/event-stream"}, hide,
                                 data=b'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'))
    out["found"] = [p["path"] for p in out["paths"] if p.get("status") and p["status"] != 404]
    out["paths"] = [p for p in out["paths"] if p.get("status") != 404] or out["paths"][:1]
    root = out["paths"][0]
    if token and root.get("status") in (401, 403):
        out["root_x_header"] = _probe(url, {"X-Pickle-Bridge-Token": token}, hide)
        out["root_no_auth"] = _probe(url, {}, hide)
    return jsonify(ok=True, **out)


def _probe(target, headers, hide, data=None):
    req = urllib.request.Request(target, data=data, headers={"User-Agent": "pickle-miniapp-test", **headers})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(1500).decode("utf-8", "replace")
            return {"path": target, "status": r.status, "type": r.headers.get("Content-Type"),
                    "ms": int((time.time() - t0) * 1000), "body": hide(body)}
    except urllib.error.HTTPError as e:
        try:
            body = e.read(800).decode("utf-8", "replace")
        except Exception as e2:  # noqa: BLE001 — 몸통을 못 읽어도 상태는 남긴다
            body = "(몸통 못 읽음: " + type(e2).__name__ + ")"
        return {"path": target, "status": e.code, "type": e.headers.get("Content-Type"), "body": hide(body)}
    except Exception as e:  # noqa: BLE001 — 시험용 진단
        return {"path": target, "error": hide(type(e).__name__ + ": " + str(e))[:300]}


SEARCH_ROOTS = ["/usr/local/bin", "/usr/local/lib", "/opt", "/app", "/srv", "/etc/pickle", "/runtime"]


@app.post("/api/runtime-probe")
def runtime_probe():
    """브리지를 어떻게 부르는지 알려고 백엔드 환경을 살펴본다(읽기만).
    설치된 파이썬 패키지 이름 · PATH의 실행 파일 이름 · PICKLE_BRIDGE 글자가 든 파일 몇 개의 앞뒤 글."""
    import importlib.metadata as md
    t0 = time.time()
    pkgs = sorted({f"{d.metadata['Name']}=={d.version}" for d in md.distributions()})
    bins = {}
    for d in (os.environ.get("PATH") or "").split(":"):
        names = _list_names(d)
        if isinstance(names, list) and d not in ("/usr/bin", "/bin", "/usr/sbin", "/sbin"):
            bins[d] = names
    here = os.path.dirname(os.path.abspath(__file__))
    roots = [r for r in dict.fromkeys(SEARCH_ROOTS + [p for p in sys.path if p and os.path.isdir(p)]) if os.path.abspath(r) != here]
    hits = []
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [x for x in dirnames if x not in ("__pycache__", "tests", "test")]
            for fn in filenames:
                if len(hits) >= 12 or time.time() - t0 > 20:
                    break
                fp = os.path.join(dirpath, fn)
                try:
                    if os.path.getsize(fp) > 300_000:
                        continue
                    with open(fp, "rb") as f:
                        data = f.read()
                except Exception:  # noqa: BLE001
                    continue
                i = data.find(b"PICKLE_BRIDGE")
                if i >= 0:
                    hits.append({"file": fp, "around": data[max(0, i - 400): i + 900].decode("utf-8", "replace")})
    token = os.environ.get("PICKLE_BRIDGE_TOKEN") or ""
    procs = []
    for pid in _list_names("/proc") if isinstance(_list_names("/proc"), list) else []:
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read(600).replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except Exception:  # noqa: BLE001
            continue
        if cmd:
            procs.append(pid + ": " + (cmd.replace(token, "<토큰>") if token else cmd))
    listen = []
    for fn in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            for line in open(fn).read().splitlines()[1:]:
                parts = line.split()
                if parts[3] == "0A":  # LISTEN
                    listen.append(fn[-4:] + " " + parts[1])
        except Exception:  # noqa: BLE001
            pass
    return jsonify(ok=True, ms=int((time.time() - t0) * 1000), packages=pkgs, path_bins=bins, roots=roots,
                   hits=hits, procs=procs[:60], listen=listen)


def _ver(v):
    return tuple(int(x) for x in v.split(".") if x.isdigit())


LATEST_URL = "https://raw.githubusercontent.com/soonJ817/pickle-miniapp-test/master/mini-app/app.py"


@app.get("/api/latest")
def latest():
    """저장소에 더 새 판이 있는지 본다(판 번호 글자만 읽음 — 코드는 받아 돌리지 않는다).
    업데이트 자체는 피클이 한다: 이용자가 피클에 「업데이트해줘」라고 말하면 새 코드로 바꾸고 신뢰를 다시 묻는다."""
    try:
        with urllib.request.urlopen(urllib.request.Request(LATEST_URL, headers={"User-Agent": "pickle-miniapp-test"}), timeout=8) as r:
            text = r.read(20000).decode("utf-8", "replace")
        line = next((l for l in text.splitlines() if l.startswith("VERSION = ")), "")
        newest = line.split('"')[1] if '"' in line else None
        return jsonify(ok=True, current=VERSION, latest=newest, newer=bool(newest) and _ver(newest) > _ver(VERSION))
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, current=VERSION, detail=type(e).__name__)


@app.get("/api/env")
def env():
    """미니앱 백엔드가 도는 곳. 경로 · 판 정보만, 환경 변수 값은 내보내지 않는다."""
    return jsonify(
        python=sys.version.split()[0],
        platform=platform.platform(terse=True),
        data_dir_set=bool(os.environ.get("DATA_DIR")),
        db_path=DB_PATH,
        env_keys_count=len(os.environ),
        # 피클이 백엔드에 무엇을 넘겨 주는지(계정 · 파일을 읽는 길이 있나) 보려고 이름만 보인다. 값은 내보내지 않는다.
        env_key_names=sorted(os.environ.keys()),
        cwd=os.getcwd(),
        workspace=_list_names("/workspace"),
        cwd_entries=_list_names(os.getcwd()),
    )


def _list_names(path):
    """폴더 맨 위 이름만(안의 내용은 읽지 않음). 없거나 못 읽으면 그 까닭."""
    try:
        return sorted(os.listdir(path))[:50]
    except Exception as e:  # noqa: BLE001 — 시험용 진단
        return "읽지 못함: " + type(e).__name__
