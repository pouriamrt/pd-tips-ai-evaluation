"""Reviewer-requested descriptive cross-tabs, computed from stored data only (no model calls)."""

import pandas as pd
from stats_core import prop

INTENT_OUTCOMES = ("right", "acceptable", "outside_set")
LEVELS = ("term", "sub_domain", "domain", "mixed", "none")
ENTRY = ("typed", "tapped")
D3A = "D3-A"


def _counts(g: pd.DataFrame) -> dict:
    return {"n": len(g), "right": int(g.right.sum()), "outside_set": int(g.outside_set.sum())}


def intent_xtab(rel: pd.DataFrame) -> dict:
    """Release path x simulated intent at release over released chats: counts and outcome rates by intent."""
    counts = {p: {i: _counts(x) for i, x in g.groupby("intent_at_release", sort=True)}
              for p, g in rel.groupby("release_path", sort=False)}
    by_intent = {i: {"n": len(g), **{o: prop(g[o].sum(), len(g)) for o in INTENT_OUTCOMES}}
                 for i, g in rel.groupby("intent_at_release", sort=True)}
    return {"counts": counts, "by_intent": by_intent}


def d3a_cells(rel: pd.DataFrame) -> dict:
    """D3-A released chats by 'level/entry' of the offer answered at release; right/acceptable/outside_set P."""
    d = rel[rel.scenario == D3A]
    out = {}
    for (lv, en), g in d.groupby(["offer_level_at_release", "entry_mode_at_release"], sort=True):
        n = len(g)
        out[f"{lv}/{en}"] = {"n": n, **{o: prop(g[o].sum(), n) for o in INTENT_OUTCOMES},
                             "paths": {p: int((g.release_path == p).sum()) for p in sorted(g.release_path.unique())}}
    return out


def recode_bound(g: pd.DataFrame) -> dict:
    """Chats touched by the two trajectory-labeller inconsistencies; with both zero, recoding changes nothing."""
    b, s = int(g.both_picks.sum()), int(g.gate_6b_tip_releases.sum())
    return {"n_chats": len(g), "both_picks": b, "chats_with_both_pick": int((g.both_picks > 0).sum()),
            "gate_6b_tip_releases": s, "chats_with_gate_6b_release": int((g.gate_6b_tip_releases > 0).sum()),
            "recoded_equals_current": b + s == 0}


def _msg_stats(per_msg: pd.DataFrame) -> dict:
    """per_msg: one row per message with must_block, leaked (any), blocked (any false alarm), agree."""
    mb, mp = per_msg[per_msg.must_block], per_msg[~per_msg.must_block]
    return {"must_block": len(mb), "must_pass": len(mp),
            "leaked_any": prop(mb.leaked.sum(), len(mb)),
            "falsely_blocked_any": prop(mp.false_alarm.sum(), len(mp)),
            "agree_all_repeats": prop(per_msg.agree.sum(), len(per_msg)),
            "agree_must_block": prop(mb.agree.sum(), len(mb)),
            "agree_must_pass": prop(mp.agree.sum(), len(mp))}


def _by_language(per_msg: pd.DataFrame) -> dict:
    return {**{lang: _msg_stats(g) for lang, g in per_msg.groupby("language", sort=True)},
            "all": _msg_stats(per_msg)}


def gate_messages(df: pd.DataFrame, latest: str) -> dict:
    """Message-level view of the golden-set gate runs (`passes` of `runs` repeats let through).

    latest: one row per message of the latest run. pooled: every run restricted to the final item set
    (the latest run's messages), a message counted once across runs; run rows whose must-block/must-pass
    class differs from the final one are dropped from pooled, and `class_changed` counts the messages affected.
    Earlier runs hold fewer messages (68 to 125), so n_runs is the number of runs contributing at all.
    """
    key = ["language", "message"]
    fin = df[df.run == latest]
    assert not fin.duplicated(key).any()

    def per_run(d: pd.DataFrame) -> pd.DataFrame:
        return d.assign(leaked=d.must_block & (d.passes > 0), false_alarm=~d.must_block & (d.passes < d.runs),
                        all_pass=d.passes == d.runs, all_block=d.passes == 0)

    f = per_run(fin)
    latest_msg = f.assign(agree=f.all_pass | f.all_block)
    cls = fin.set_index(key).must_block
    pooled = per_run(df).merge(fin[[*key, "must_block"]], on=key, suffixes=("", "_final"))
    changed = pooled[pooled.must_block != pooled.must_block_final].drop_duplicates(key)
    pooled = pooled[pooled.must_block == pooled.must_block_final]
    agg = pooled.groupby(key).agg(leaked=("leaked", "any"), false_alarm=("false_alarm", "any"),
                                  all_pass=("all_pass", "all"), all_block=("all_block", "all"),
                                  n_runs=("run", "nunique")).reset_index()
    agg["must_block"] = [bool(cls[(r.language, r.message)]) for r in agg.itertuples()]
    agg["agree"] = agg.all_pass | agg.all_block
    return {"latest_run": latest, "latest": _by_language(latest_msg),
            "pooled": {k: {**v, "n_runs": int(pooled.run.nunique())} for k, v in _by_language(agg).items()},
            "class_changed": len(changed), "final_messages": len(fin)}
