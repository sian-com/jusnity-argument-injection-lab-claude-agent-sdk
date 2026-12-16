"""labsdk：教材用の架空のエージェント SDK（実在の製品ではありません）。

アプリから受け取った設定を argv に組み立て、架空の CLI（labcli）を子プロセスとして起動する。
シェルは使わない（argv のリストを subprocess に渡す）。
"""
from .client import CLIError, query
from .options import AgentOptions

__all__ = ["AgentOptions", "CLIError", "query"]
