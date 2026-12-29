"""HTTP layer. Run with: python -m backend.main"""

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import Settings
from .council import Council
from .providers import Provider, build_providers
from .storage import ConversationRepository


# Starts with a letter or digit, so it can never be read as a command-line option
ModelId = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", max_length=80)]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=20_000, pattern=r"\S")
    members: list[str] = Field(min_length=1)
    chair: str
    models: dict[str, ModelId] = {}  # provider id to model; missing means default


def new_turn(question: str, models: dict[str, str] | None = None) -> dict:
    return {
        "question": question,
        "models": models or {},
        "stage": "answers",  # answers, reviews, final, then done / failed / stopped
        "answers": {},
        "labels": {},
        "reviews": {},
        "leaderboard": [],
        "final": None,
        "error": None,
        "seconds": 0,
    }


def create_app(
    settings: Settings | None = None, providers: dict[str, Provider] | None = None
) -> FastAPI:
    settings = settings or Settings.from_env()
    providers = providers or build_providers(settings)
    repository = ConversationRepository(settings.data_dir)
    busy: set[UUID] = set()

    app = FastAPI(title="Subscription Council")
    # This server can spend your subscription usage, so it answers only to
    # localhost. No CORS headers are sent: other websites can't call it.
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    def load(id: UUID) -> dict:
        conversation = repository.get(id)
        if conversation is None:
            raise HTTPException(404, "Conversation not found")
        return conversation

    @app.get("/api/providers")
    async def list_providers():
        async def describe(provider: Provider) -> dict:
            status, models = await asyncio.gather(provider.status(), provider.models())
            return {**status.to_dict(), "models": [asdict(m) for m in models]}

        return await asyncio.gather(*(describe(p) for p in providers.values()))

    @app.get("/api/usage")
    async def usage():
        """Plan limits per provider. Reading them uses none of the plan."""
        limits = await asyncio.gather(*(p.usage() for p in providers.values()))
        return {id: [asdict(x) for x in xs] for id, xs in zip(providers, limits)}

    @app.get("/api/conversations")
    def list_conversations():
        return repository.list()

    @app.post("/api/conversations", status_code=201)
    def create_conversation():
        return repository.create()

    @app.get("/api/conversations/{id}")
    def get_conversation(id: UUID):
        return load(id)

    @app.delete("/api/conversations/{id}", status_code=204)
    async def delete_conversation(id: UUID):
        if id in busy:
            raise HTTPException(409, "The council is still answering here")
        repository.delete(id)

    @app.post("/api/conversations/{id}/ask")
    async def ask(id: UUID, request: AskRequest):
        """Stream the turn as server-sent events, one full snapshot per change."""
        conversation = load(id)
        unknown = {*request.members, request.chair, *request.models} - providers.keys()
        if unknown:
            raise HTTPException(422, f"Unknown council member: {', '.join(sorted(unknown))}")
        if id in busy:
            raise HTTPException(409, "The council is still answering here")

        members = [providers[m] for m in dict.fromkeys(request.members)]
        council = Council(members, providers[request.chair], request.models)

        async def events() -> AsyncIterator[str]:
            if id in busy:
                return
            busy.add(id)
            history = list(conversation["turns"])
            turn = new_turn(request.question.strip(), request.models)
            if not history:
                conversation["title"] = " ".join(turn["question"].split())[:60]
            conversation["turns"].append(turn)
            try:
                async for _ in council.run(turn, history):
                    repository.save(conversation)
                    yield f"data: {json.dumps(turn)}\n\n"
            except Exception as error:
                turn["stage"] = "failed"
                turn["error"] = f"Unexpected error: {error}"
                yield f"data: {json.dumps(turn)}\n\n"
            finally:
                if turn["stage"] not in ("done", "failed"):
                    turn["stage"] = "stopped"  # the user pressed Stop or left
                repository.save(conversation)
                busy.discard(id)

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8010)
