"""The one place that lists council members. Add a new provider here."""

from ..config import Settings
from .base import Provider
from .chatgpt import ChatGPTProvider
from .claude import ClaudeProvider
from .demo import DemoProvider
from .gemini import GeminiProvider

PROVIDER_CLASSES = [ClaudeProvider, ChatGPTProvider, GeminiProvider]


def build_providers(settings: Settings) -> dict[str, Provider]:
    if settings.demo:
        return {
            cls.id: DemoProvider(cls.id, cls.name, delay=1 + i * 0.5)
            for i, cls in enumerate(PROVIDER_CLASSES)
        }
    return {
        cls.id: cls(settings.models.get(cls.id, ""), settings.timeout_seconds)
        for cls in PROVIDER_CLASSES
    }
