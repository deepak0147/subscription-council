"""Canned council members, for trying the UI without any accounts."""

import asyncio
import re

from .base import Model, Provider, ProviderStatus, UsageLimit


class DemoProvider(Provider):
    def __init__(self, id: str, name: str, delay: float = 1.0):
        self.id, self.name, self.delay = id, name, delay

    async def ask(self, prompt: str, *, research: bool = False, model: str = "") -> str:
        await asyncio.sleep(self.delay)
        # Checked first: the chair's prompt also contains the reviews
        if "chair of a council" in prompt:
            return "This is a **demo final answer**. Turn demo mode off to use real models."
        if "FINAL RANKING:" in prompt:
            labels = re.findall(r"^## (Response [A-Z])$", prompt, re.M)
            ranking = "\n".join(f"{i}. {x}" for i, x in enumerate(labels, 1))
            return f"This is a **demo review** of {len(labels)} answers.\n\nFINAL RANKING:\n{ranking}"
        return f"This is a **demo answer** standing in for {self.name}."

    async def status(self) -> ProviderStatus:
        return ProviderStatus(self.id, f"{self.name} (demo)", True, True)

    async def models(self) -> list[Model]:
        return [Model("demo-fast", "Demo fast"), Model("demo-smart", "Demo smart")]

    async def usage(self) -> list[UsageLimit]:
        return [UsageLimit("5-hour limit", 12, "in 3 hours"), UsageLimit("Weekly limit", 40, "Monday")]
