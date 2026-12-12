import json

import check_chats
import pytest
import run_stats


def leaves(node, path=""):
    """Every value of a nested result, by its path."""
    if isinstance(node, dict | list):
        items = node.items() if isinstance(node, dict) else enumerate(node)
        return {p: v for key, child in items for p, v in leaves(child, f"{path}/{key}").items()} or {path: repr(node)}
    return {path: node}


def test_raw_chats_reproduce_the_scored_table():
    compared, wrong = check_chats.mismatches()
    assert compared == 770
    assert wrong == []


def test_committed_results_are_current(tmp_path):
    run_stats.main(tmp_path)
    fresh = json.loads((tmp_path / "stats.json").read_text(encoding="utf-8"))
    stored = json.loads((run_stats.OUT / "stats.json").read_text(encoding="utf-8"))
    for stats in (fresh, stored):
        del stats["meta"]["generated_utc"]
    fresh, stored = leaves(fresh), leaves(stored)
    assert fresh.keys() == stored.keys()
    # The last digit of a float can differ between operating systems.
    differ = [k for k, v in stored.items() if fresh[k] != (pytest.approx(v, rel=1e-12, abs=1e-12) if isinstance(v, float) else v)]
    assert differ == []
    assert (tmp_path / "tables.md").read_text(encoding="utf-8") == (run_stats.OUT / "tables.md").read_text(encoding="utf-8")
