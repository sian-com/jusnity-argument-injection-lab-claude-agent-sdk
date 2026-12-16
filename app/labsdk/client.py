import json
import subprocess

from .options import AgentOptions
from .transport import build_command, run_cli


class CLIError(Exception):
    """CLI が 0 以外で終了した（CLI が入力を拒否した、など）。"""

    def __init__(self, returncode: int, stderr: str):
        super().__init__(f"CLI exited with {returncode}")
        self.returncode = returncode
        self.stderr = stderr


def query(prompt: str, options: AgentOptions | None = None) -> dict:
    """CLI を1回起動して結果を返す。"""
    options = options or AgentOptions()
    cmd = build_command(options)
    try:
        proc = run_cli(cmd, prompt, options)
    except subprocess.TimeoutExpired:
        raise CLIError(-1, "error: the CLI did not finish in time") from None
    if proc.returncode != 0:
        raise CLIError(proc.returncode, proc.stderr)
    try:
        return json.loads(proc.stdout)
    except ValueError:
        # JSON 以外の出力（例：--version の表示）は「メッセージ0件」として扱う
        return {"session_id": None, "history": [], "tool_servers": [], "raw_output": proc.stdout[:200]}
