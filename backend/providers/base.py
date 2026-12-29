"""The interface every council member implements (Strategy pattern).

The council only knows about `Provider`. How a provider gets its answer (a CLI,
an API, canned demo text) is hidden behind `ask`.
"""

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass


class ProviderError(Exception):
    """A failure with a message that is safe and useful to show the user."""


@dataclass(frozen=True)
class ProviderStatus:
    id: str
    name: str
    installed: bool
    signed_in: bool
    install_command: str = ""
    login_command: str = ""

    @property
    def ready(self) -> bool:
        return self.installed and self.signed_in

    def to_dict(self) -> dict:
        return {**asdict(self), "ready": self.ready}


@dataclass(frozen=True)
class Model:
    id: str
    name: str


@dataclass(frozen=True)
class UsageLimit:
    """How much of one plan limit is used, such as a weekly allowance."""

    label: str
    used_percent: int
    resets: str


class Provider(ABC):
    id: str
    name: str

    @abstractmethod
    async def ask(self, prompt: str, *, research: bool = False, model: str = "") -> str:
        """Return the answer text, or raise ProviderError.

        With `research`, the model may search the web and think for longer.
        Without it, the model should work quickly from the prompt alone.
        An empty `model` means the provider's default.
        """

    @abstractmethod
    async def status(self) -> ProviderStatus:
        """Report whether this provider can be used right now."""

    async def models(self) -> list[Model]:
        """Models the user can pick. Empty if unknown."""
        return []

    async def usage(self) -> list[UsageLimit]:
        """The plan's current limits. Empty if unknown."""
        return []
