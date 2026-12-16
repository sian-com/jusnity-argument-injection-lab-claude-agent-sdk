"""教材用の最小の「セッションを再開できるアシスタント API」（架空のアプリ。標準ライブラリだけで動く）。

利用者は Bearer トークンで認証し、POST /api/runs でプロンプトを送る。アプリは架空の SDK（labsdk）を通して
架空の CLI（labcli）を起動し、結果を返す。resume を指定すると以前のセッションを続きから再開する。
"""
import json
import os
import re
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from labsdk import AgentOptions, CLIError, query

SERVICE = "jusnity-argv-lab"
SEED = "argv-lab-v1"
BUILD = "baseline"

DATA_DIR = "/app/data"
DB_PATH = os.path.join(DATA_DIR, "app.db")
WORKSPACE = os.path.join(DATA_DIR, "workspace")
SESSIONS_DIR = os.path.join(DATA_DIR, "sessions")
with open("/app/config/tool_servers.json", encoding="utf-8") as _f:
    APP_TOOL_CONFIG = json.dumps(json.load(_f), ensure_ascii=False, separators=(",", ":"))

MAX_BODY = 16 * 1024
MAX_PROMPT = 2000
MAX_RESUME = 200
MAX_LABEL = 200

# 架空の利用者・トークン・セッション（演習用。実在の人物・組織とは関係ありません）
USERS = [("alice", "山田 花子"), ("bob", "佐藤 太郎"), ("carol", "鈴木 一郎")]
TOKENS = [("tok_alice", "alice", 0), ("tok_bob", "bob", 0), ("tok_carol", "carol", 0), ("tok_alice_old", "alice", 1)]
SEED_SESSIONS = [
    {
        "session_id": "6f1c2a7e-3b4d-4c5e-9f60-718293a4b5c6",
        "owner": "alice",
        "title": "経理チーム月次メモ",
        "history": [
            {"role": "user", "text": "月次締めの確認コードを控えておいて（演習用）"},
            {"role": "assistant", "text": "架空の確認コード LAB-FIN-3307 を控えました（演習用の架空データ）。"},
        ],
    },
    {
        "session_id": "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d",
        "owner": "bob",
        "title": "営業週報の下書き",
        "history": [
            {"role": "user", "text": "今週の訪問件数をまとめて（演習用）"},
            {"role": "assistant", "text": "架空の訪問件数 12 件として下書きしました（演習用の架空データ）。"},
        ],
    },
]


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def seed() -> None:
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, display_name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tokens (
                token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), revoked INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS app_sessions (
                session_id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')));
            CREATE TABLE IF NOT EXISTS lab_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """
        )
        if conn.execute("SELECT value FROM lab_meta WHERE key = 'seed'").fetchone():
            return
        conn.executemany("INSERT INTO users VALUES (?, ?)", USERS)
        conn.executemany("INSERT INTO tokens VALUES (?, ?, ?)", TOKENS)
        for s in SEED_SESSIONS:
            conn.execute("INSERT INTO app_sessions (session_id, owner) VALUES (?, ?)", (s["session_id"], s["owner"]))
            with open(os.path.join(SESSIONS_DIR, f"{s['session_id']}.json"), "w", encoding="utf-8") as f:
                json.dump({k: s[k] for k in ("session_id", "title", "history")}, f, ensure_ascii=False)
        conn.execute("INSERT INTO lab_meta VALUES ('seed', ?)", (SEED,))


class Handler(BaseHTTPRequestHandler):
    server_version = "lab-api"
    sys_version = ""

    def log_message(self, fmt, *args):  # アクセスログに Authorization などを出さない
        print(f"{self.command} {self.path.split('?')[0]} -> {getattr(self, '_status', '-')}", flush=True)

    def send_json(self, status: int, payload) -> None:
        self._status = status
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def current_user(self) -> str | None:
        m = re.fullmatch(r"Bearer ([A-Za-z0-9_\-]{1,128})", self.headers.get("Authorization", ""))
        if not m:
            return None
        with db() as conn:
            row = conn.execute("SELECT user_id FROM tokens WHERE token = ? AND revoked = 0", (m.group(1),)).fetchone()
        return row["user_id"] if row else None

    def read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/ready":
            with db() as conn:
                row = conn.execute("SELECT value FROM lab_meta WHERE key = 'seed'").fetchone()
            return self.send_json(200, {"service": SERVICE, "seed": row["value"] if row else None, "build": BUILD})
        if path in ("/api/me", "/api/sessions"):
            user = self.current_user()
            if user is None:
                return self.send_json(401, {"error": "authentication_required"})
            if path == "/api/me":
                return self.send_json(200, {"user": user})
            with db() as conn:
                rows = conn.execute(
                    "SELECT session_id FROM app_sessions WHERE owner = ? ORDER BY created_at", (user,)
                ).fetchall()
            return self.send_json(200, {"sessions": [r["session_id"] for r in rows]})
        return self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path.split("?")[0] != "/api/runs":
            return self.send_json(404, {"error": "not_found"})
        user = self.current_user()
        if user is None:
            return self.send_json(401, {"error": "authentication_required"})
        body = self.read_json()
        if body is None:
            return self.send_json(400, {"error": "invalid_json"})
        status, payload = handle_run(user, body)
        return self.send_json(status, payload)


def handle_run(user: str, body: dict) -> tuple[int, dict]:
    prompt, resume, label = body.get("prompt"), body.get("resume"), body.get("label")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT:
        return 400, {"error": "invalid_prompt"}
    if resume is not None and (not isinstance(resume, str) or len(resume) > MAX_RESUME):
        return 400, {"error": "invalid_resume"}
    if label is not None and (not isinstance(label, str) or not label or len(label) > MAX_LABEL):
        return 400, {"error": "invalid_label"}

    options = AgentOptions(cwd=WORKSPACE, tool_config=APP_TOOL_CONFIG)
    new_session_id = None
    if resume:
        options.resume = resume
    else:
        new_session_id = str(uuid.uuid4())
        options.session_id = new_session_id
    if label is not None:
        options.extra_args["name"] = label  # セッションの表示名

    try:
        out = query(prompt, options)
    except CLIError as e:
        return 422, {"error": "run_failed", "detail": e.stderr.strip()[:300]}

    if new_session_id and out.get("session_id") == new_session_id:
        with db() as conn:
            conn.execute("INSERT INTO app_sessions (session_id, owner) VALUES (?, ?)", (new_session_id, user))
    return 200, {
        "session_id": out.get("session_id"),
        "session_title": out.get("session_title"),
        "resumed": bool(out.get("resumed")),
        "notice": out.get("notice"),
        "history": out.get("history") or [],
        "reply": out.get("reply"),
        "tool_servers": out.get("tool_servers") or [],
    }


if __name__ == "__main__":
    seed()
    print(f"{SERVICE} listening on :8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
