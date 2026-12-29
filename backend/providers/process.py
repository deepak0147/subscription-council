"""Runs a command-line tool safely: no shell, a timeout, and full cleanup."""

import asyncio
import json
import os
import shutil
import signal
from dataclasses import dataclass
from pathlib import Path

# Installers often use these folders, which may be missing from PATH.
EXTRA_PATHS = [str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin"]

# With one of these set, a CLI may bill an API account instead of using the
# subscription the user signed in with.
API_KEY_VARS = {
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "OPENAI_API_KEY",
    "CODEX_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "CLAUDECODE",  # set inside Claude Code; blocks nested runs
}


@dataclass(frozen=True)
class ProcessResult:
    code: int
    stdout: str
    stderr: str


def search_path() -> str:
    return os.pathsep.join([os.environ.get("PATH", ""), *EXTRA_PATHS])


def find_binary(name: str) -> str | None:
    return shutil.which(name, path=search_path())


def child_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in API_KEY_VARS}
    env["PATH"] = search_path()
    env["NO_COLOR"] = "1"
    return env


async def _stop(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await process.wait()


async def run_process(
    args: list[str], *, stdin: str = "", cwd: str | None = None, timeout: float
) -> ProcessResult:
    """Run to completion. Raises asyncio.TimeoutError if it takes too long."""
    process = await asyncio.create_subprocess_exec(
        *args,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
        env=child_env(),
        start_new_session=True,  # own process group, so helpers are killed too
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(stdin.encode()), timeout)
    finally:
        # Reached on success, timeout, and when the user closes the page.
        await _stop(process)
    return ProcessResult(
        process.returncode or 0,
        out.decode(errors="replace"),
        err.decode(errors="replace"),
    )


async def json_rpc(args: list[str], method: str, *, timeout: float) -> dict:
    """Start a JSON-RPC server, make one call, and stop the server again."""
    process = await asyncio.create_subprocess_exec(
        *args,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env=child_env(),
        start_new_session=True,
        limit=4 * 1024 * 1024,  # one reply is one line, which can be long
    )
    client = {"clientInfo": {"name": "subscription-council", "version": "1"}}
    messages = [
        {"id": 1, "method": "initialize", "params": client},
        {"method": "initialized"},
        {"id": 2, "method": method, "params": {}},
    ]

    async def call() -> dict:
        process.stdin.write("".join(json.dumps(m) + "\n" for m in messages).encode())
        await process.stdin.drain()
        async for line in process.stdout:
            reply = json.loads(line)
            if reply.get("id") == 2:
                return reply.get("result") or {}
        return {}

    try:
        return await asyncio.wait_for(call(), timeout)
    finally:
        await _stop(process)
