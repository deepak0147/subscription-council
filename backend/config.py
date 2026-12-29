"""Settings, all overridable through environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path = PROJECT_ROOT / "data" / "conversations"
    timeout_seconds: float = 240.0
    demo: bool = False
    # Optional model override per provider id. Empty means the CLI's own default.
    models: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        models = {
            "claude": env.get("COUNCIL_CLAUDE_MODEL", ""),
            "chatgpt": env.get("COUNCIL_CHATGPT_MODEL", ""),
            "gemini": env.get("COUNCIL_GEMINI_MODEL", ""),
        }
        return cls(
            data_dir=Path(env.get("COUNCIL_DATA_DIR") or cls.data_dir),
            timeout_seconds=float(env.get("COUNCIL_TIMEOUT") or cls.timeout_seconds),
            demo=env.get("COUNCIL_DEMO") == "1",
            models={k: v for k, v in models.items() if v},
        )
