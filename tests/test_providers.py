"""Runs the real adapters against small fake CLIs, so no account is needed."""

import asyncio
import os
import time

import pytest

from backend.providers import ProviderError, process
from backend.providers.chatgpt import ChatGPTProvider
from backend.providers.claude import ClaudeProvider
from backend.providers.gemini import GeminiProvider


@pytest.fixture
def fake_cli(tmp_path, monkeypatch):
    monkeypatch.setattr(process, "EXTRA_PATHS", [])
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}/usr/bin{os.pathsep}/bin")

    def write(name, body):
        path = tmp_path / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    return write


def ask(provider, prompt="hi"):
    return asyncio.run(provider.ask(prompt))


def test_claude(fake_cli):
    fake_cli("claude", """cat >/dev/null; echo '{"result":"hello","is_error":false}'""")
    assert ask(ClaudeProvider()) == "hello"


def test_claude_reports_its_error(fake_cli):
    fake_cli("claude", """cat >/dev/null; echo '{"result":"Limit reached","is_error":true}'""")
    with pytest.raises(ProviderError, match="Limit reached"):
        ask(ClaudeProvider())


def test_chatgpt_gets_prompt_on_stdin(fake_cli):
    fake_cli("codex", "echo progress >&2; cat")
    assert ask(ChatGPTProvider(), "echo me") == "echo me"


def test_gemini_gets_prompt_as_last_argument(fake_cli):
    fake_cli("agy", """for last; do :; done; printf '{"response":"%s"}' "$last" """)
    assert ask(GeminiProvider(), "$(whoami); hi") == "$(whoami); hi"


def test_api_keys_are_not_passed_on(fake_cli, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    fake_cli("codex", 'cat >/dev/null; echo "key=[$OPENAI_API_KEY]"')
    assert ask(ChatGPTProvider()) == "key=[]"


def test_timeout_kills_the_process(fake_cli):
    fake_cli("codex", "sleep 30")
    start = time.monotonic()
    with pytest.raises(ProviderError, match="did not answer"):
        ask(ChatGPTProvider(timeout=0.3))
    assert time.monotonic() - start < 5


def test_status(fake_cli):
    missing = asyncio.run(GeminiProvider().status())
    assert not missing.installed and not missing.ready
    fake_cli("agy", "exit 1")
    assert not asyncio.run(GeminiProvider().status()).ready
    fake_cli("agy", "exit 0")
    assert asyncio.run(GeminiProvider().status()).ready


def test_gemini_never_runs_in_auto_mode():
    args = GeminiProvider().build_args("hi", research=True, model="")
    assert args[args.index("--mode") + 1] == "plan"
    assert "--disable-slash-commands" in args and "--sandbox" in args


def test_claude_gets_web_tools_only_for_research():
    research = ClaudeProvider().build_args("hi", research=True, model="")
    assert research[research.index("--tools") + 1] == "WebSearch,WebFetch"
    quick = ClaudeProvider().build_args("hi", research=False, model="")
    assert quick[quick.index("--tools") + 1] == ""


def test_model_choice_overrides_the_default():
    fake = ClaudeProvider(model="haiku")
    assert "opus" in fake.build_args("hi", False, "opus")


CLAUDE_USAGE = (
    "Current session: 8% used · 44m of 5h · resets Dec 30 at 8:50am (Asia/Calcutta)\\n"
    "Current week (all models): 2% used · day 7 of 7 · resets Jan 6 at 6:30am (Asia/Calcutta)"
)


def test_claude_usage(fake_cli):
    fake_cli("claude", f"""cat <<'EOF'
{{"result":"{CLAUDE_USAGE}"}}
EOF""")
    session, week = asyncio.run(ClaudeProvider().usage())
    assert (session.label, session.used_percent, session.resets) == ("5-hour limit", 8, "Dec 30 at 8:50am")
    assert (week.label, week.used_percent) == ("Weekly limit", 2)


def test_chatgpt_models_and_usage(fake_cli):
    fake_cli("codex", """while read -r line; do case "$line" in
*model/list*) echo '{"id":2,"result":{"data":[{"id":"m1","displayName":"M One"}]}}';;
*rateLimits*) echo '{"id":2,"result":{"rateLimits":{"primary":{"usedPercent":1,"windowDurationMins":43200,"resetsAt":1801176363},"secondary":null}}}';;
esac; done""")
    [model] = asyncio.run(ChatGPTProvider().models())
    [limit] = asyncio.run(ChatGPTProvider().usage())
    assert (model.id, model.name) == ("m1", "M One")
    assert (limit.label, limit.used_percent) == ("Monthly limit", 1)


def test_gemini_models_and_usage(fake_cli):
    fake_cli("agy", """[ "$1" = models ] && printf 'g-1\\tGemini One\\n' && exit
echo '{"command":{"data":{"groups":[{"buckets":[{"window":"5h","name":"x","remaining_fraction":0.95,"reset_time":"2026-12-30T03:46:05Z"}]}]}}}'""")
    [model] = asyncio.run(GeminiProvider().models())
    [limit] = asyncio.run(GeminiProvider().usage())
    assert (model.id, model.name) == ("g-1", "Gemini One")
    assert (limit.label, limit.used_percent) == ("5-hour limit", 5)


def test_unreadable_usage_means_unknown(fake_cli):
    for name, provider in (("claude", ClaudeProvider()), ("codex", ChatGPTProvider()), ("agy", GeminiProvider())):
        fake_cli(name, "echo surprise")
        assert asyncio.run(provider.usage()) == []


def test_gemini_never_combines_model_and_effort():
    # agy rejects the two together
    assert "--effort" not in GeminiProvider().build_args("hi", False, "gemini-helium-high")
    assert "--effort" in GeminiProvider().build_args("hi", False, "")
