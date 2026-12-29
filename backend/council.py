"""The three-stage council. Knows nothing about HTTP, storage or CLIs."""

import asyncio
import random
import time
from collections.abc import AsyncIterator, Awaitable

from . import prompts
from .providers import Provider, ProviderError
from .ranking import leaderboard, parse_ranking


async def _attempt(key: str, call: Awaitable[str]) -> tuple[str, dict]:
    """Time a call, and turn a failure into data so it never stops the council."""
    started = time.monotonic()
    text = error = None
    try:
        text = await call
    except ProviderError as failure:
        error = str(failure)
    return key, {
        "text": text,
        "error": error,
        "seconds": round(time.monotonic() - started, 1),
    }


async def _as_finished(calls: dict[str, Awaitable[str]]) -> AsyncIterator[tuple[str, dict]]:
    """Run calls in parallel and yield each result as soon as it is ready."""
    tasks = [asyncio.create_task(_attempt(k, c)) for k, c in calls.items()]
    try:
        for finished in asyncio.as_completed(tasks):
            yield await finished
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


class Council:
    def __init__(
        self, members: list[Provider], chair: Provider, models: dict[str, str] | None = None
    ):
        self.members = {m.id: m for m in members}
        self.chair = chair
        self.models = models or {}

    def _ask(self, provider: Provider, prompt: str, research: bool = False) -> Awaitable[str]:
        model = self.models.get(provider.id, "")
        return provider.ask(prompt, research=research, model=model)

    async def run(self, turn: dict, history: list[dict]) -> AsyncIterator[str]:
        """Fill in `turn`, yielding after every change, and time the whole run."""
        started = time.monotonic()
        async for stage in self._stages(turn, history):
            turn["seconds"] = round(time.monotonic() - started, 1)
            yield stage

    async def _stages(self, turn: dict, history: list[dict]) -> AsyncIterator[str]:
        """Fill in `turn`, yielding the current stage name after every change."""
        context = prompts.with_history(turn["question"], history)

        # Stage 1: independent answers
        turn["stage"] = "answers"
        yield turn["stage"]
        prompt = prompts.answer_prompt(context)
        calls = {id: self._ask(m, prompt, research=True) for id, m in self.members.items()}
        async for id, result in _as_finished(calls):
            turn["answers"][id] = result
            yield turn["stage"]

        answered = [id for id, a in turn["answers"].items() if a["text"]]
        if not answered:
            turn["stage"] = "failed"
            turn["error"] = "No council member could answer. See each member's error above."
            yield turn["stage"]
            return

        # Shuffled, so a label never hints at which model wrote the answer
        random.shuffle(answered)
        labels = {f"Response {chr(65 + i)}": id for i, id in enumerate(answered)}
        turn["labels"] = labels
        texts = {label: turn["answers"][id]["text"] for label, id in labels.items()}

        # Stage 2: anonymous peer review
        if len(answered) > 1:
            turn["stage"] = "reviews"
            yield turn["stage"]
            async for _ in self._review(turn, context, texts):
                yield turn["stage"]

        # Stage 3: final answer
        turn["stage"] = "final"
        yield turn["stage"]
        await self._finalize(turn, context, texts)
        yield turn["stage"]

    async def _review(self, turn: dict, context: str, texts: dict) -> AsyncIterator[None]:
        labels = turn["labels"]
        calls, shown = {}, {}
        for id in labels.values():
            # Nobody votes on their own answer, unless that leaves nothing to compare
            others = {x: t for x, t in texts.items() if labels[x] != id}
            shown[id] = others if len(others) > 1 else texts
            calls[id] = self._ask(
                self.members[id], prompts.review_prompt(context, shown[id])
            )
        async for id, result in _as_finished(calls):
            ranking = parse_ranking(result["text"] or "", list(shown[id]))
            turn["reviews"][id] = {**result, "ranking": ranking}
            turn["leaderboard"] = leaderboard(
                [r["ranking"] for r in turn["reviews"].values()], labels
            )
            yield

    async def _finalize(self, turn: dict, context: str, texts: dict) -> None:
        reviews = [r["text"] for r in turn["reviews"].values() if r["text"]]
        prompt = prompts.final_prompt(context, texts, reviews)
        ranked = [row["provider"] for row in turn["leaderboard"]]
        # If the chosen chair fails, the best-ranked other member takes over
        order = dict.fromkeys([self.chair.id, *ranked, *turn["labels"].values()])
        errors = []
        for id in order:
            provider = self.chair if id == self.chair.id else self.members[id]
            _, result = await _attempt(id, self._ask(provider, prompt))
            if result["text"]:
                turn["final"] = {
                    "provider": id,
                    "text": result["text"],
                    "seconds": result["seconds"],
                }
                turn["stage"] = "done"
                return
            errors.append(result["error"])
        turn["stage"] = "failed"
        turn["error"] = "Could not write a final answer. " + " ".join(errors)
