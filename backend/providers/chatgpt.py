"""ChatGPT, through the official Codex CLI."""

from datetime import datetime, timezone

from .base import Model, UsageLimit
from .cli import CliProvider, format_reset
from .process import ProcessResult, json_rpc


def window_label(minutes: int) -> str:
    days = minutes / 1440
    if days >= 28:
        return "Monthly limit"
    if days == 7:
        return "Weekly limit"
    return f"{days:.0f}-day limit" if days >= 1 else f"{minutes / 60:.0f}-hour limit"


class ChatGPTProvider(CliProvider):
    id = "chatgpt"
    name = "ChatGPT"
    binary = "codex"
    install_command = "npm install -g @openai/codex"
    login_command = "codex login"
    status_args = ["login", "status"]

    def build_args(self, prompt: str, research: bool, model: str) -> list[str]:
        args = [
            "exec",
            "--sandbox", "read-only",
            "--ephemeral",
            "--skip-git-repo-check",
            "--ignore-user-config",
            "-c", "features.shell_tool=false",
            "--web-search", "live" if research else "disabled",
        ]
        if not research:
            args += ["--effort", "low"]
        if model:
            args += ["--model", model]
        return args + ["-"]  # read the prompt from stdin

    def parse(self, result: ProcessResult) -> str:
        # Progress goes to stderr; stdout holds only the final message.
        if result.code != 0:
            raise self.failure(result)
        return result.stdout

    async def read_models(self, path: str) -> list[Model]:
        reply = await json_rpc([path, "app-server"], "model/list", timeout=30)
        return [Model(m["id"], m["displayName"]) for m in reply["data"]]

    async def read_usage(self, path: str) -> list[UsageLimit]:
        reply = await json_rpc([path, "app-server"], "account/rateLimits/read", timeout=30)
        limits = reply["rateLimits"]
        return [
            UsageLimit(
                window_label(w["windowDurationMins"]),
                round(w["usedPercent"]),
                format_reset(datetime.fromtimestamp(w["resetsAt"], timezone.utc)),
            )
            for w in (limits.get("primary"), limits.get("secondary"))
            if w
        ]
