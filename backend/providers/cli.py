"""Shared behaviour of all CLI providers (Template Method pattern).

A subclass says which command to run and how to read its output. This class
handles lookup, the empty working folder, timeouts and errors.
"""

import asyncio
import json
import tempfile
from abc import abstractmethod
from datetime import datetime

from .base import Model, Provider, ProviderError, ProviderStatus, UsageLimit
from .process import ProcessResult, find_binary, run_process


def format_reset(when: datetime) -> str:
    """Local time in the same style Claude Code uses: "Dec 30 at 8:50am"."""
    local = when.astimezone()
    return f"{local:%b} {local.day} at {local:%I:%M%p}".replace(" 0", " ").lower().capitalize()


class CliProvider(Provider):
    binary: str
    install_command: str
    login_command: str
    status_args: list[str]  # must exit 0 only when signed in

    def __init__(self, model: str = "", timeout: float = 240.0):
        self.model = model
        self.timeout = timeout

    @abstractmethod
    def build_args(self, prompt: str, research: bool, model: str) -> list[str]:
        """Arguments that follow the binary."""

    def build_stdin(self, prompt: str) -> str:
        return prompt

    @abstractmethod
    def parse(self, result: ProcessResult) -> str:
        """Extract the answer, or raise ProviderError."""

    async def ask(self, prompt: str, *, research: bool = False, model: str = "") -> str:
        path = find_binary(self.binary)
        if path is None:
            raise ProviderError(f"{self.name} is not installed.")
        # An empty folder keeps these coding tools away from project files.
        with tempfile.TemporaryDirectory(prefix="council-") as workdir:
            try:
                result = await run_process(
                    [path, *self.build_args(prompt, research, model or self.model)],
                    stdin=self.build_stdin(prompt),
                    cwd=workdir,
                    timeout=self.timeout,
                )
            except asyncio.TimeoutError:
                raise ProviderError(
                    f"{self.name} did not answer within {self.timeout:.0f} seconds."
                ) from None
            except OSError as error:
                raise ProviderError(f"Could not start {self.name}: {error}") from error
        answer = self.parse(result).strip()
        if not answer:
            raise ProviderError(f"{self.name} returned an empty answer.")
        return answer

    async def status(self) -> ProviderStatus:
        path = find_binary(self.binary)
        signed_in = False
        if path:
            try:
                result = await run_process([path, *self.status_args], timeout=20)
                signed_in = result.code == 0
            except (asyncio.TimeoutError, OSError):
                pass
        return ProviderStatus(
            self.id,
            self.name,
            installed=path is not None,
            signed_in=signed_in,
            install_command=self.install_command,
            login_command=self.login_command,
        )

    # Model lists and usage are extras: if a CLI changes its output, the council
    # must keep working, so any problem here simply means "unknown".

    async def models(self) -> list[Model]:
        return await self._optional(self.read_models)

    async def usage(self) -> list[UsageLimit]:
        return await self._optional(self.read_usage)

    async def _optional(self, read) -> list:
        path = find_binary(self.binary)
        if path is None:
            return []
        try:
            return await read(path)
        except (ProviderError, asyncio.TimeoutError, OSError, ValueError, LookupError, TypeError):
            return []

    async def read_models(self, path: str) -> list[Model]:
        return []

    async def read_usage(self, path: str) -> list[UsageLimit]:
        return []

    def failure(self, result: ProcessResult, detail: object = None) -> ProviderError:
        text = str(detail or result.stderr or result.stdout).strip()
        return ProviderError(
            f"{self.name} failed: {text[-500:] or f'exit code {result.code}'}"
        )

    def parse_json(self, result: ProcessResult) -> dict:
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise self.failure(result) from None
        if not isinstance(data, dict):
            raise self.failure(result, "unexpected output format")
        return data
