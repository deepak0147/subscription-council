"""Conversation storage (Repository pattern): one JSON file per conversation."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4


class ConversationRepository:
    def __init__(self, folder: Path):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def _path(self, id: UUID) -> Path:
        return self.folder / f"{id}.json"  # a UUID can't contain path characters

    def create(self) -> dict:
        conversation = {
            "id": str(uuid4()),
            "title": "New conversation",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "turns": [],
        }
        self.save(conversation)
        return conversation

    def get(self, id: UUID) -> dict | None:
        try:
            return json.loads(self._path(id).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def save(self, conversation: dict) -> None:
        path = self._path(UUID(conversation["id"]))
        temporary = path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(conversation, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        os.replace(temporary, path)  # atomic: a crash can't leave half a file

    def list(self) -> list[dict]:
        items = []
        for path in self.folder.glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append({k: data[k] for k in ("id", "title", "created_at")})
        return sorted(items, key=lambda c: c["created_at"], reverse=True)

    def delete(self, id: UUID) -> None:
        self._path(id).unlink(missing_ok=True)
