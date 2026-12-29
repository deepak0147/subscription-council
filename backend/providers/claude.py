"""Claude, through the official Claude Code CLI."""

import re

from .base import Model, UsageLimit
from .cli import CliProvider
from .process import ProcessResult, run_process

USAGE_LINE = re.compile(r"^Current (session|week)[^:]*: (\d+)% used.*?resets (.+?)(?: \(.*\))?$", re.M)
LABELS = {"session": "5-hour limit", "week": "Weekly limit"}


class ClaudeProvider(CliProvider):
    id = "claude"
    name = "Claude"
    binary = "claude"
    install_command = "curl -fsSL https://claude.ai/install.sh | bash"
    login_command = "claude auth login"
    status_args = ["auth", "status"]

    def build_args(self, prompt: str, research: bool, model: str) -> list[str]:
        # Web tools only: Claude never gets file or shell access
        tools = "WebSearch,WebFetch" if research else ""
        args = [
            "-p",
            "--output-format", "json",
            "--tools", tools,
            "--strict-mcp-config",
            "--no-session-persistence",
            "--system-prompt", "You are a knowledgeable assistant. Answer in Markdown.",
        ]
        if research:
            args += ["--allowedTools", tools]
        else:
            args += ["--effort", "low"]
        return args + (["--model", model] if model else [])

    def parse(self, result: ProcessResult) -> str:
        data = self.parse_json(result)
        if result.code != 0 or data.get("is_error"):
            raise self.failure(result, data.get("result"))
        return data.get("result") or ""

    async def read_models(self, path: str) -> list[Model]:
        # Claude Code can't list models, but these names always mean the newest version
        return [Model(name, name.capitalize()) for name in ("opus", "sonnet", "haiku")]

    async def read_usage(self, path: str) -> list[UsageLimit]:
        args = [path, "-p", "/usage", "--output-format", "json", "--no-session-persistence"]
        text = self.parse(await run_process(args, timeout=30))
        return [
            UsageLimit(LABELS[period], int(percent), resets)
            for period, percent, resets in USAGE_LINE.findall(text)
        ]
