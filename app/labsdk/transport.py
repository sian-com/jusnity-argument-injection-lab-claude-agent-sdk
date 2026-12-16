import subprocess

from .options import AgentOptions

CHILD_ENV = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": "/app/data/home"}


def build_command(options: AgentOptions) -> list[str]:
    """CLI に渡す argv を組み立てる。"""
    cmd = [options.cli_path, "--print", "--output-format", "json"]
    if options.tool_config is not None:
        cmd.extend(["--tool-config", options.tool_config])
    if options.strict_tool_config:
        cmd.append("--strict-tool-config")
    if options.resume:
        cmd.extend(["--resume", options.resume])
    if options.session_id:
        cmd.extend(["--session-id", options.session_id])
    for flag, value in options.extra_args.items():
        if value is None:
            cmd.append(f"--{flag}")
        else:
            cmd.extend([f"--{flag}", str(value)])
    return cmd


def run_cli(cmd: list[str], prompt: str, options: AgentOptions) -> subprocess.CompletedProcess:
    # シェルを介さず argv のリストのまま起動する（プロンプトは標準入力で渡す）
    return subprocess.run(
        cmd,
        input=prompt,
        capture_output=True,
        text=True,
        cwd=options.cwd,
        env=CHILD_ENV,
        timeout=options.timeout,
        check=False,
    )
