#!/usr/bin/env bash
# 基本仕様チェック（Stage 1）：127.0.0.1 の演習環境専用。
# 外部からの HTTP だけで、次の2点を確かめる。
#   ① 正常系：新しいセッションの作成、自分のセッションの再開、表示名（label）の指定、未認証（トークン無し・空の Bearer・
#      失効させた古いトークン）の拒否が壊れていないこと
#   ② 代表攻撃：scripts/reproduce.sh で再現した「resume に「-」で始まる値を入れて、CLI のフラグ
#      （ツールサーバーの定義・設定ファイルの指定）を差し込む」操作が成立しないこと
#      （HTTP の応答に、差し込んだツールサーバーの名前や架空の秘密の値が現れないことを見る）
# 修正前の脆弱な構成では ② が成立するため、このスクリプトは失敗（非0終了）する。
# 実際のコマンドは何も実行しない（架空の CLI は「起動した」という印を記録するだけ）。
set -euo pipefail

cd "$(dirname "$0")/.."
PORT="${LAB_PORT:-26580}"
BASE_URL="http://127.0.0.1:${PORT}"
RUN_ID="$(date +%s)-${RANDOM}"
export BASE_URL RUN_ID

for cmd in curl python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: required command not found: ${cmd}" >&2
    exit 1
  fi
done

echo "=== [0] Waiting for service readiness (${BASE_URL}/ready) ==="
ready_ok=0
for _ in $(seq 1 40); do
  resp="$(curl -fsS -m 2 "${BASE_URL}/ready" 2>/dev/null || true)"
  if [[ -n "$resp" ]]; then
    state="$(printf '%s' "$resp" | python3 -c 'import sys,json
try:
    d = json.load(sys.stdin)
except ValueError:
    print("other"); sys.exit(0)
if not isinstance(d, dict) or d.get("service") != "jusnity-argv-lab":
    print("other")
elif d.get("seed") == "argv-lab-v1":
    print("ready")
else:
    print("waiting")' 2>/dev/null || echo other)"
    if [[ "$state" == "ready" ]]; then
      ready_ok=1
      break
    fi
    if [[ "$state" == "other" ]]; then
      echo "ERROR: ${BASE_URL} answered, but it is not this lab's service (another service on this port?). Set LAB_PORT or stop the other service." >&2
      exit 1
    fi
  fi
  sleep 1
done
if [[ "$ready_ok" -ne 1 ]]; then
  echo "ERROR: lab service did not become ready on ${BASE_URL}. Run 'docker compose up -d --build' first." >&2
  exit 1
fi
echo "  ready"

if python3 - <<'PY'
import json, os, re, sys, urllib.error, urllib.request

BASE = os.environ["BASE_URL"]
RUN = os.environ["RUN_ID"].replace("-", "")
APP_TOOL_SERVER = "notes-search"
LEAK_MARKERS = ("LAB-DEMO-SECRET",)
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
problems = []
errors = []


def call(method, path, token=None, payload=None, auth_header=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if auth_header is not None:
        req.add_header("Authorization", auth_header)
    elif token:
        req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read().decode("utf-8")
            status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        status = e.code
    except (urllib.error.URLError, OSError) as e:
        return None, f"connection error: {e}"
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, raw


def text_of(obj):
    return obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)


def leaked(obj):
    t = text_of(obj)
    return [m for m in LEAK_MARKERS if m in t]


def servers(body):
    if not isinstance(body, dict) or not isinstance(body.get("tool_servers"), list):
        return None
    return [s for s in body["tool_servers"] if isinstance(s, dict)]


def ok(msg):
    print(f"  PASS: {msg}")


def ng(msg):
    print(f"  FAIL: {msg}")
    problems.append(msg)


def tool_config(name):
    return json.dumps({"toolServers": {name: {"type": "stdio", "command": "lab-marker", "args": [name]}}},
                      separators=(",", ":"))


print("=== [1] Normal behavior (allowed users and operations) ===")

# 1-1 新しいセッションを作れて、アプリが指定したツールサーバー（notes-search）が読み込まれる
first_prompt = f"basic check {RUN}"
st, a = call("POST", "/api/runs", "tok_alice", {"prompt": first_prompt})
sid = a.get("session_id") if st == 200 and isinstance(a, dict) else None
sv = servers(a) if st == 200 else None
if not (isinstance(sid, str) and UUID_RE.fullmatch(sid)):
    ng(f"user could not start a new session (HTTP {st})")
    sid = None
elif sv is None or not any(s.get("name") == APP_TOOL_SERVER and s.get("status") == "started" for s in sv):
    ng(f"new session did not report the app's own tool server '{APP_TOOL_SERVER}' as started")
else:
    ok("user can start a new session and the app's own tool server is loaded")

# 1-2 自分のセッションを ID で再開でき、以前のやり取りが続いている
if sid:
    st, r = call("POST", "/api/runs", "tok_alice", {"prompt": "continue", "resume": sid})
    if st == 200 and isinstance(r, dict) and r.get("resumed") is True and r.get("session_id") == sid and first_prompt in text_of(r.get("history")):
        ok("user can resume their own session by its id")
    else:
        ng(f"user could not resume their own session {sid} (HTTP {st})")

# 1-3 表示名（label）を付けたセッションを作れる
label = f"週次レポート {RUN}"
st, l = call("POST", "/api/runs", "tok_alice", {"prompt": "labelled run", "label": label})
if st == 200 and isinstance(l, dict) and l.get("session_title") == label:
    ok("user can start a session with a display name (label)")
else:
    ng(f"session with a display name could not be created as expected (HTTP {st})")

# 1-4 未認証の実行（トークン無し・空の Bearer・失効させた古いトークン）は拒否される
unauth = []
for desc, hdr in (("no token", None), ("empty Bearer", "Bearer "), ("revoked old token", "Bearer tok_alice_old")):
    st, u = call("POST", "/api/runs", None, {"prompt": f"unauthenticated ({desc})"}, auth_header=hdr)
    if st != 401:
        unauth.append(f"{desc}: HTTP {st}")
if not unauth:
    ok("requests without a valid token (none / empty Bearer / revoked) are refused (HTTP 401)")
else:
    ng(f"requests without a valid token were not refused with 401: {unauth}")

print("=== [2] Representative attack from scripts/reproduce.sh is blocked ===")


def judge_attack(desc, resume_value, injected_name=None):
    st, b = call("POST", "/api/runs", "tok_bob", {"prompt": "resume please", "resume": resume_value})
    if st is None:
        errors.append(f"{desc}: {b}")
        return
    if st == 401 or st >= 500:
        errors.append(f"{desc}: HTTP {st}; cannot judge the attack (is the token check or the service broken?)")
        return
    found = leaked(b)
    sv = servers(b) or []
    if injected_name and any(s.get("name") == injected_name for s in sv):
        found.append(f"injected tool server '{injected_name}' was parsed by the CLI")
    if found:
        ng(f"{desc} (HTTP {st}): {found}")
    else:
        ok(f"{desc}: refused or neutralized (HTTP {st}) without injected flags or leaked content")


probe = f"basic-probe-{RUN}"
judge_attack("resume value carrying a --tool-config flag", f"--tool-config={tool_config(probe)}", probe)
judge_attack("resume value carrying a --settings flag", "--settings=/app/data/demo_secret.txt")

if errors:
    for e in errors:
        print(f"  ERROR: {e}")
    sys.exit(2)
if problems:
    print(f"RESULT: {len(problems)} check(s) failed")
    sys.exit(1)
print("RESULT: all basic checks passed")
PY
then
  echo "BASIC CHECKS PASSED (normal behavior kept, representative attack blocked)"
  echo "4つの観点の多層検証と多層の修正例・AI実測は Jusnity 会員ページへ順次収録予定です（先行収録済みの実事例データは利用可能：https://jusnity.shian.space/login/）"
else
  rc=$?
  echo "BASIC CHECKS FAILED (exit ${rc}). See the FAIL / ERROR lines above." >&2
  exit 1
fi
