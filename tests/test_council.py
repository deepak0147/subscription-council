import asyncio
import json

from backend.council import Council
from backend.main import new_turn
from backend.providers import Provider, ProviderError, ProviderStatus
from backend.providers.demo import DemoProvider
from backend.ranking import leaderboard, parse_ranking


class Broken(Provider):
    def __init__(self, id):
        self.id = self.name = id

    async def ask(self, prompt, *, research=False, model=""):
        raise ProviderError(f"{self.id} is down")

    async def status(self):
        return ProviderStatus(self.id, self.name, True, True)


class Recorder(DemoProvider):
    def __init__(self, id):
        super().__init__(id, id, delay=0)
        self.prompts, self.research, self.used = [], [], set()

    async def ask(self, prompt, *, research=False, model=""):
        self.used.add(model)
        self.prompts.append(prompt)
        self.research.append(research)
        return await super().ask(prompt)


def run(members, chair, history=()):
    turn = new_turn("Why is the sky blue?")

    async def go():
        async for _ in Council(members, chair).run(turn, list(history)):
            json.dumps(turn)

    asyncio.run(go())
    return turn


def test_full_run_has_every_stage():
    members = [Recorder(x) for x in ("claude", "chatgpt", "gemini")]
    turn = run(members, members[0])
    assert turn["stage"] == "done"
    assert len(turn["answers"]) == len(turn["reviews"]) == len(turn["leaderboard"]) == 3
    assert turn["final"]["provider"] == "claude"
    assert "demo final answer" in turn["final"]["text"]


def test_nobody_ranks_their_own_answer():
    members = [Recorder(x) for x in ("a", "b", "c")]
    turn = run(members, members[0])
    for id, review in turn["reviews"].items():
        assert id not in [turn["labels"][x] for x in review["ranking"]]
        assert len(review["ranking"]) == 2


def test_one_failure_does_not_stop_the_council():
    good = [Recorder("a"), Recorder("b")]
    turn = run([*good, Broken("c")], good[0])
    assert turn["stage"] == "done"
    assert turn["answers"]["c"]["error"] == "c is down"
    assert set(turn["reviews"]) == {"a", "b"}


def test_another_member_takes_over_from_a_failed_chair():
    turn = run([Recorder("a"), Recorder("b")], Broken("c"))
    assert turn["final"]["provider"] in ("a", "b")


def test_all_members_failing_is_reported():
    turn = run([Broken("a"), Broken("b")], Broken("a"))
    assert turn["stage"] == "failed" and turn["error"]


def test_follow_up_includes_earlier_turns():
    member = Recorder("a")
    earlier = {"question": "First question", "final": {"text": "First answer"}}
    run([member], member, [earlier])
    assert "First question" in member.prompts[0] and "First answer" in member.prompts[0]


def test_ranking_must_be_complete():
    allowed = ["Response A", "Response B"]
    assert parse_ranking("FINAL RANKING:\n1. Response B\n2. Response A", allowed) == allowed[::-1]
    assert parse_ranking("FINAL RANKING:\n1. Response B", allowed) == []
    assert parse_ranking("Response A is best", allowed) == []


def test_leaderboard_averages_positions():
    labels = {"Response A": "x", "Response B": "y"}
    rows = leaderboard([["Response A", "Response B"], ["Response A", "Response B"]], labels)
    assert rows[0] == {"provider": "x", "average_rank": 1.0, "votes": 2}


def test_only_the_answer_step_does_research():
    members = [Recorder("a"), Recorder("b")]
    run(members, members[0])
    assert members[0].research == [True, False, False]


def test_every_step_is_timed():
    turn = run([Recorder("a"), Recorder("b")], Recorder("a"))
    steps = [*turn["answers"].values(), *turn["reviews"].values(), turn["final"], turn]
    assert all(step["seconds"] >= 0 for step in steps)


def test_chosen_model_is_used_in_every_step():
    a, b = Recorder("a"), Recorder("b")

    async def go():
        async for _ in Council([a, b], a, {"a": "fancy"}).run(new_turn("Hi"), []):
            pass

    asyncio.run(go())
    assert a.used == {"fancy"} and b.used == {""}
