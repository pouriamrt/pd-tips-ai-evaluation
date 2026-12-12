import json

import check_chats
import run_stats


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
    assert fresh == stored
    assert (tmp_path / "tables.md").read_text(encoding="utf-8") == (run_stats.OUT / "tables.md").read_text(encoding="utf-8")
