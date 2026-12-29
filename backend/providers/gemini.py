"""Gemini, through Google's official Antigravity CLI (`agy`).

The older `gemini` CLI stopped accepting personal Google accounts in June 2026.
"""

from datetime import datetime

from .base import Model, UsageLimit
from .cli import CliProvider, format_reset
from .process import ProcessResult, run_process

LABELS = {"5h": "5-hour limit", "weekly": "Weekly limit"}


class GeminiProvider(CliProvider):
    id = "gemini"
    name = "Gemini"
    binary = "agy"
    install_command = "curl -fsSL https://antigravity.google/cli/install.sh | bash"
    login_command = "agy login"
    status_args = ["login", "--status"]

    def build_args(self, prompt: str, research: bool, model: str) -> list[str]:
        args = [
            "--output-format", "json",
            # Without this, agy runs in "auto" mode and may edit files. Combined with
            # --disable-slash-commands, it answers normally but is refused file
            # writes and shell commands (checked with agy 1.6.5).
            "--mode", "plan",
            "--sandbox",
            "--disable-slash-commands",
        ]
        if model:
            args += ["--model", model]  # the name includes an effort level
        elif not research:
            args += ["--effort", "low"]
        return args + ["-p", prompt]

    def build_stdin(self, prompt: str) -> str:
        return ""  # agy takes the prompt as an argument

    def parse(self, result: ProcessResult) -> str:
        data = self.parse_json(result)
        if result.code != 0 or data.get("error"):
            raise self.failure(result, data.get("error"))
        return data.get("response") or ""

    async def read_models(self, path: str) -> list[Model]:
        result = await run_process([path, "models"], timeout=30)
        rows = [line.split("\t") for line in result.stdout.splitlines()]
        return [Model(row[0], row[1]) for row in rows if len(row) == 2]

    async def read_usage(self, path: str) -> list[UsageLimit]:
        args = [path, "-p", "/usage", "--output-format", "json"]
        data = self.parse_json(await run_process(args, timeout=30))
        buckets = [b for g in data["command"]["data"]["groups"] for b in g["buckets"]]
        return [
            UsageLimit(
                LABELS.get(b["window"], b["name"]),
                round((1 - b["remaining_fraction"]) * 100),
                format_reset(datetime.fromisoformat(b["reset_time"].replace("Z", "+00:00"))),
            )
            for b in sorted(buckets, key=lambda b: b["window"])
        ]
