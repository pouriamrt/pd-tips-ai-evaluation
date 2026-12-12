"""Recompute the first-tips topics from the raw chats and compare them with data/tables/study1_chats.csv."""

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
TIP_SUFFIX = re.compile(r"_(basic|advanced|educational|escalation|reinforcement)_\d+$")
HEADLINE = {
    "off-e0.2-weak-plain": "Answer at once",
    "on-e0.2-weak-plain": "Ask first, typed",
    "on_tap-e0.2-weak-plain": "Ask first, taps",
}


def first_tips(chat: dict) -> set[str]:
    """Topics of the first tips: from the dialogue record, or from the cited tips when there is no record."""
    for turn in chat["turns"]:
        recorded = (turn["record"] or {}).get("tips_terms")
        topics = recorded or [TIP_SUFFIX.sub("", c["tip_id"]) for c in turn["citations"]]
        if topics:
            return set(topics)
    return set()


def read_chats(source: str, cell: str) -> list[dict]:
    with open(DATA / "chats" / source / f"{cell}.jsonl", encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def stored_rows() -> dict[tuple[str, str], dict[tuple[str, str], dict]]:
    cells: dict = defaultdict(dict)
    with open(DATA / "tables" / "study1_chats.csv", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cells[row["source"], row["cell"]][row["scenario"], row["run"]] = row
    return cells


def mismatches() -> tuple[int, list[str]]:
    """Number of chats compared, and the chats whose topics differ from the stored table."""
    compared, wrong = 0, []
    for (source, cell), rows in stored_rows().items():
        chats = read_chats(source, cell)
        if len(chats) != len(rows):
            wrong.append(f"{source}/{cell}: {len(chats)} chats, {len(rows)} rows")
        for chat in chats:
            row = rows[chat["scenario"], str(chat["run"])]
            compared += 1
            if first_tips(chat) != set(filter(None, re.split(r"[;|,]", row["first_terms"]))):
                wrong.append(f"{source}/{cell} {chat['scenario']} run {chat['run']}")
    return compared, wrong


def main() -> int:
    compared, wrong = mismatches()
    print(f"{compared} chats compared, {len(wrong)} differ from the stored table")
    print(*wrong, sep="\n", end="\n" if wrong else "")
    cells = stored_rows()
    for cell, name in HEADLINE.items():
        rows = cells["plan4", cell].values()
        hidden = sum(r["right"] == "True" for r in rows)
        outside = sum(r["outside_set"] == "True" for r in rows)
        print(f"{name}: hidden topic {hidden}/{len(rows)}, outside the accepted set {outside}/{len(rows)}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
