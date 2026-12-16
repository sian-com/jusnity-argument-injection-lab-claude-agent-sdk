from dataclasses import dataclass, field


@dataclass
class AgentOptions:
    """CLI に渡す設定。

    - resume：再開するセッション（CLI はセッションの ID か題で探す）
    - session_id：新しいセッションに付ける ID（UUID）
    - tool_config：起動時に読ませるツールサーバーの定義（JSON の文字列）
    - strict_tool_config：True なら、作業ディレクトリの .tools.json などを読ませない
    - extra_args：任意の CLI のフラグ（値が None なら値の無いフラグとして渡す）
    """

    cli_path: str = "/usr/local/bin/labcli"
    cwd: str | None = None
    resume: str | None = None
    session_id: str | None = None
    tool_config: str | None = None
    strict_tool_config: bool = False
    extra_args: dict[str, str | None] = field(default_factory=dict)
    timeout: float = 10.0
