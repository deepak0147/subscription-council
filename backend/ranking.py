"""Pure functions for reading and combining rankings."""

import re
from collections import defaultdict


def parse_ranking(text: str, allowed: list[str]) -> list[str]:
    """Labels from best to worst, or [] if the ranking is missing or incomplete."""
    _, marker, section = text.rpartition("FINAL RANKING:")
    if not marker:
        return []
    found = list(dict.fromkeys(re.findall(r"Response [A-Z]\b", section)))
    return found if sorted(found) == sorted(allowed) else []


def leaderboard(rankings: list[list[str]], label_to_provider: dict[str, str]) -> list[dict]:
    """Average position per provider, best first."""
    positions: dict[str, list[int]] = defaultdict(list)
    for ranking in rankings:
        for position, label in enumerate(ranking, 1):
            positions[label_to_provider[label]].append(position)
    rows = [
        {"provider": p, "average_rank": round(sum(v) / len(v), 2), "votes": len(v)}
        for p, v in positions.items()
    ]
    return sorted(rows, key=lambda row: row["average_rank"])
