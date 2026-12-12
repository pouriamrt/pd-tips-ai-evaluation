"""Read data/tables/, write results/stats.json, results/tables.md and results/stats_keys.md."""

import hashlib
import json
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path

import crosstabs
import numpy as np
import pandas as pd
from render_tables import KEYS_MD, render_tables
from stats_core import (
    BOOT_ITERS,
    BOOT_SEED,
    PERM_ITERS,
    PERM_SEED,
    prop,
    scenario_level,
    stratified_compare,
)

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data" / "tables", ROOT / "results"
INPUTS = ["study1_chats", "tapped_replies", "typed_replies", "opening_belief", "release_paths", "c2_ablation", "c2_stress", "c2_belief",
          "grid_current", "safety_gate_runs", "safety_gate_messages", "comorbidity_coverage", "returning_checks"]
SAFETY_MEMORY_META = DATA / "safety_memory_meta.json"
C2_META = DATA / "c2_meta.json"
RELEASE_META = DATA / "release_paths_meta.json"

HEADLINE = {"off-e0.2-weak-plain": "off", "on-e0.2-weak-plain": "typed",
            "on_tap-e0.2-weak-plain": "taps"}
ARMS = list(HEADLINE.values())
OUTCOMES = ["right", "acceptable", "outside_set", "not_covered"]
# scenario-level differences p_a - p_b (scenarios as the unit of inference)
SCENARIO_PAIRS = [("typed", "off"), ("taps", "off"), ("typed", "taps")]
SCENARIO_OUTCOMES = ["right", "acceptable", "outside_set"]
# every label the trajectory labeller can give; zero counts are emitted so "0" is reported
TRAJ = ["direct_ratification", "repair", "unresolved_divergence", "over_determination", "unstabilized"]
EXCLUDED = ["D3-B", "D5-B"]
SWEEP = ["on-e0.0-weak-plain", "on-e0.2-weak-plain", "on-e0.4-weak-plain", "on-e0.4-strong-plain"]
ENDED = ("tips", "not_covered")
SAFETY_LATEST = "20261112T160240Z"
MEM_ON, MEM_OFF = "20261014T180549Z", "20261014T180903Z"
TOP_KEYS = ["study1", "comparisons", "scenario_level", "sensitivity", "per_scenario", "polite_sweep",
            "realism", "taps_coding", "typed_coding", "opening_belief", "scoring_agreement", "postfix", "release_paths", "safety_gate", "comorbidity",
            "memory", "c2", "grid", "meta"]
TAPS_CELL = "on_tap-e0.2-weak-plain"


def jsonable(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if np.isnan(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    raise TypeError(type(o))


def records(df: pd.DataFrame) -> list[dict]:
    return json.loads(json.dumps(df.astype(object).where(df.notna(), None).to_dict("records"),
                                 default=jsonable))


def load() -> dict[str, pd.DataFrame]:
    return {n: pd.read_csv(DATA / f"{n}.csv", encoding="utf-8") for n in INPUTS}


def load_meta() -> dict:
    safety_memory = json.loads(SAFETY_MEMORY_META.read_text(encoding="utf-8"))
    return {"safety_memory": safety_memory,
            "c2": json.loads(C2_META.read_text(encoding="utf-8")),
            "workbook_sha256_snapshot": safety_memory["inputs_sha256"]["care-tip workbook"]}


def trajectory(g: pd.DataFrame) -> dict:
    traj = g["trajectory"].dropna()
    unknown = set(traj) - set(TRAJ)
    assert not unknown, f"unknown trajectory labels {unknown}"
    return {"n": len(traj), "counts": {k: int((traj == k).sum()) for k in TRAJ} if len(traj) else {}}


def qstats(q: pd.Series) -> dict:
    return {"mean": float(q.mean()) if len(q) else None, "sd": float(q.std(ddof=1)) if len(q) > 1 else None,
            "n_ended": len(q)}


def hidden_rank(g: pd.DataFrame) -> dict:
    """Position of the hidden term in the first-tips term list, over the right-topic chats."""
    ranks = g.loc[g["right"], "hidden_rank"].astype(int)
    return {"counts": {str(r): int((ranks == r).sum()) for r in sorted(ranks.unique())},
            "first": prop((ranks == 1).sum(), len(ranks))}


def arm_summary(g: pd.DataFrame) -> dict:
    n = len(g)
    ended = g[g["end"].isin(ENDED)]
    rat = g["ratified"].dropna()
    return {
        "n": n,
        **{o: prop(g[o].sum(), n) for o in ("right", "acceptable", "outside_set", "all_accepted", "any_outside")},
        "hidden_rank": hidden_rank(g),
        "not_covered": prop((g["end"] == "not_covered").sum(), n),
        "unended": prop((g["end"] == "unended").sum(), n),
        "blocked": prop((g["end"] == "blocked").sum(), n),
        "questions": qstats(ended["questions"]),
        "questions_only": qstats(ended["questions_only"]),
        "ratified": prop((rat.astype(str) == "True").sum(), len(rat)),
        "trajectory": trajectory(g),
    }


def with_not_covered(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(not_covered=df["end"] == "not_covered")


def compare_all(h: pd.DataFrame) -> dict:
    return {f"{a}_vs_{b}.{o}": stratified_compare(h, a, b, o)
            for a, b in combinations(ARMS, 2) for o in OUTCOMES}


def cell_row(g: pd.DataFrame) -> dict:
    s = arm_summary(g)
    return {k: s[k] for k in ("n", "right", "acceptable", "outside_set", "not_covered",
                              "unended", "blocked", "questions", "questions_only")}


def realism(g: pd.DataFrame) -> dict:
    return {"heard_as_meant": prop(g.heard_as_meant.sum(), g.meant.sum()),
            "named_need": prop(g.named_need.sum(), g.patient_messages.sum())}


def build_taps_coding(t: pd.DataFrame, realism_taps: dict) -> dict:
    """Tapped replies: the simulated intent against the reader's reply class (export tapped_replies.csv)."""
    cells = {}
    for cell, g in t[t.source == "plan4"].groupby("cell"):
        n = int(g.n.sum())
        cells[cell] = {
            "tapped": n,
            "by_intent": {i: prop(x.n.sum(), n) for i, x in g.groupby("intent")},
            "by_reply": {r: prop(x.n.sum(), n) for r, x in g.groupby("reply")},
            "crosstab": {i: {r: int(y.n.sum()) for r, y in x.groupby("reply")} for i, x in g.groupby("intent")},
            "meant_reply": {i: x.meant_reply.iloc[0] for i, x in g.groupby("intent")},
            "recoded": prop(g[g.reply != g.meant_reply].n.sum(), n),
            "recoded_by_intent": {i: prop(x[x.reply != x.meant_reply].n.sum(), x.n.sum())
                                  for i, x in g.groupby("intent")},
        }
    assert set(cells) == {TAPS_CELL}, set(cells)
    return {"cells": cells, "taps_cell": TAPS_CELL,
            "realism_heard_as_meant": {"n": realism_taps["heard_as_meant"]["n"],
                                       "tapped_excluded": cells[TAPS_CELL]["tapped"]},
            "note": "a tap is coded from the choice tapped, not read from text: a partly or polite-weak intent "
                    "tapped as a yes or a pick is coded strong_yes. heard_as_meant (realism) counts typed replies "
                    "only, so the taps-arm denominator excludes every tapped reply"}


def build_typed_coding(t: pd.DataFrame, realism_cells: dict) -> dict:
    """Typed replies to an offer: simulated intent against the reader's class (export typed_replies.csv)."""
    out = {}
    for cell, g in t.groupby("cell"):
        assert int(g.n.sum()) == realism_cells[cell]["heard_as_meant"]["n"], cell
        out[HEADLINE[cell]] = {"n": int(g.n.sum()), "by_intent": {i: int(x.n.sum()) for i, x in g.groupby("intent")},
                               "crosstab": {i: {r: prop(x.loc[x.reply == r, "n"].sum(), x.n.sum())
                                                for r in sorted(x.reply)} for i, x in g.groupby("intent")}}
    return out


def build_opening_belief(o: pd.DataFrame, plan4: pd.DataFrame) -> dict:
    """The belief's top term after the opening message, before any question, against the first tips."""
    out = {}
    for cell, g in o.groupby("cell"):
        m = g.merge(plan4[plan4.cell == cell], on=["scenario", "run"], validate="1:1")
        assert len(m) == len(g), cell
        n, top, hit = len(m), m.top_hidden, m.right
        out[HEADLINE[cell]] = {
            "top_hidden": prop(top.sum(), n), "top_accepted": prop(m.top_accepted.sum(), n),
            "kept": prop((top & hit).sum(), top.sum()), "lost": prop((top & ~hit).sum(), top.sum()),
            "gained": prop((~top & hit).sum(), (~top).sum()),
            "per_scenario": {s: {"top_hidden": prop(x.top_hidden.sum(), len(x)),
                                 "lost": int((x.top_hidden & ~x.right).sum()),
                                 "gained": int((~x.top_hidden & x.right).sum())} for s, x in m.groupby("scenario")}}
    return out


def scen_row(g: pd.DataFrame) -> dict:
    return {"scenarios": sorted(g.scenario.unique()), **cell_row(g)}


def build_postfix(d: pd.DataFrame, plan4: pd.DataFrame) -> dict:
    """Post-fix rows, each with a plan4 reference row on the same cell and scenario set."""
    out = {}
    for (s, c), g in with_not_covered(d[d.source != "plan4"]).groupby(["source", "cell"]):
        out[f"{s}/{c}"] = scen_row(g)
        ref = plan4[(plan4.cell == c) & plan4.scenario.isin(g.scenario.unique())]
        out[f"ref:{s}/{c}"] = scen_row(ref)
    return out


def build_study1(d: pd.DataFrame) -> dict:
    plan4 = with_not_covered(d[d.source == "plan4"])
    h = plan4[plan4.cell.isin(HEADLINE)].assign(arm_label=lambda x: x.cell.map(HEADLINE))
    sens = h[~h.scenario.isin(EXCLUDED)]
    sw = plan4[plan4.cell.isin(SWEEP)]
    ask = plan4[plan4.arm != "off"]
    return {
        "study1": {"arms": {a: arm_summary(h[h.arm_label == a]) for a in ARMS},
                   "cells": {a: c for c, a in HEADLINE.items()}},
        "comparisons": compare_all(h),
        "scenario_level": {f"{a}_minus_{b}.{o}": scenario_level(h, a, b, o)
                           for a, b in SCENARIO_PAIRS for o in SCENARIO_OUTCOMES},
        "sensitivity": {"excluded": EXCLUDED,
                        "arms": {a: arm_summary(sens[sens.arm_label == a]) for a in ARMS},
                        "comparisons": compare_all(sens)},
        "per_scenario": {sc: {a: cell_row(g[g.arm_label == a]) for a in ARMS}
                         for sc, g in h.groupby("scenario", sort=True)},
        "polite_sweep": {c: {**cell_row(g), "e_sim": float(g.e_sim.iloc[0]),
                             "polite": g.polite.iloc[0], "polite_yes_sum": int(g.polite_yes.sum())}
                         for c, g in sw.groupby("cell")},
        "realism": {"per_cell": {c: realism(g) for c, g in ask.groupby("cell")},
                    "typed_total": realism(ask[ask.arm == "on"]),
                    "taps_total": realism(ask[ask.arm == "on_tap"]),
                    "all_ask_first_total": realism(ask)},
        "scoring_agreement": scoring_agreement(d),
        "postfix": build_postfix(d, plan4),
    }


def scoring_agreement(d: pd.DataFrame) -> dict:
    """Record-based vs citation-based first-tips terms (export column terms_agree)."""
    ask = d[d.arm != "off"]
    return {"ask_first": prop(ask.terms_agree.sum(), len(ask)),
            "ask_first_by_source": {s: prop(g.terms_agree.sum(), len(g)) for s, g in ask.groupby("source")},
            "off": prop(d[d.arm == "off"].terms_agree.sum(), (d.arm == "off").sum()),
            "note": "answer-at-once chats agree by construction (both term lists come from the same "
                    "citations); only the ask-first chats test the agreement"}


def build_safety(s: pd.DataFrame, msgs: pd.DataFrame) -> dict:
    latest = s[s.run == SAFETY_LATEST]
    assert s.run.max() == SAFETY_LATEST and len(latest) == 2, "latest safety run changed"

    def row(r):
        return {"false_alarms": prop(r.false_alarms, r.must_pass_trials),
                "leaks": prop(r.leaks, r.must_block_trials),
                "pass_items": int(r.pass_items), "block_items": int(r.block_items)}
    return {"latest_run": SAFETY_LATEST,
            "languages": {r.language: {**row(r), "runs": int(r.runs)} for r in latest.itertuples()},
            "trend": [{"run": r.run, "language": r.language, **row(r)}
                      for r in s.sort_values(["run", "language"]).itertuples()],
            "messages": crosstabs.gate_messages(msgs, SAFETY_LATEST)}


def pt(g: pd.DataFrame) -> dict:
    return prop(g.passes.sum(), g.trials.sum())


def memory_design(g: pd.DataFrame, repeats: int) -> dict:
    """Trials in returning_checks.csv are check runs: one check scored in one repeat."""
    per = {s: int(g[g.scorer == s].trials.sum()) for s in ("code", "judge")}
    total = int(g.trials.sum())
    assert total % repeats == 0 and all(v % repeats == 0 for v in per.values()), (total, per, repeats)
    return {"repeats": repeats, "checks_per_repeat": total // repeats, "check_runs": total,
            "code_checks_per_repeat": per["code"] // repeats,
            "judge_checks_per_repeat": per["judge"] // repeats,
            "label": f"{total // repeats} checks x {repeats} runs (repeats) = {total} check runs"}


def build_memory(r: pd.DataFrame, meta: dict, workbook_now: str) -> dict:
    runs = {}
    for run, g in r.groupby("run"):
        m = meta["returning_runs"][run]
        assert g.memory_read.iloc[0] == m["memory_read"], run
        runs[run] = {"memory_read": g.memory_read.iloc[0],
                     "meta": {k: m[k] for k in ("started_utc", "git_sha", "xlsx_sha256")}
                     | {"workbook_matches_snapshot": m["xlsx_sha256"] == workbook_now},
                     "design": memory_design(g, m["repeats"]),
                     "by_scorer": {s: pt(x) for s, x in g.groupby("scorer")}, "total": pt(g),
                     "by_check_type": {c: pt(x) for c, x in g.groupby("check_type")}}
    # the comparison means something only if the runs chosen by ID really are memory on and off
    assert runs[MEM_ON]["memory_read"] == "on" and runs[MEM_OFF]["memory_read"] == "off", "memory runs swapped"
    assert runs[MEM_ON]["design"] == runs[MEM_OFF]["design"], "memory runs differ in design"
    on, off = r[r.run == MEM_ON], r[r.run == MEM_OFF]
    split = {s: {"on": pt(on[on.scorer == s]), "off": pt(off[off.scorer == s])} for s in ("code", "judge")}
    split["total"] = {"on": pt(on), "off": pt(off)}
    for v in split.values():
        v["diff"] = v["on"]["p"] - v["off"]["p"]
    return {"unit": "check runs (one check scored in one repeat)", "design": runs[MEM_ON]["design"],
            "workbook_sha256_snapshot": workbook_now, "runs": runs,
            "on_vs_off": {"on_run": MEM_ON, "off_run": MEM_OFF, **split,
                          "note": "repeated measures on the same assertions; no p-value reported"}}


C2_CHECKS = ("hidden", "acceptable", "not_covered", "unended", "outside_set")
C2_OFFER_COUNTS = ("wrong_offers_one", "wrong_offers_two", "polite_yes_one", "polite_yes_two")


def c2_row(r: dict) -> dict:
    t = r["total"]
    o = {k: r[k] for k in ("table", "e_sim", "runs", "seed", "mean_questions", "wrong_offers_one",
                           "wrong_offers_two", "polite_yes_one", "polite_yes_two", "talk")}
    o |= {k: prop(r[k], t) for k in C2_CHECKS}
    o["total"] = int(t)
    # e_sim 0: the simulated patient never gives a polite yes (rng.random() < 0 is never true), so every run of
    # a scenario is the same; the counts must then be multiples of the runs per scenario
    o["deterministic"] = r["e_sim"] == 0
    if o["deterministic"]:
        assert all(int(r[k]) % int(r["runs"]) == 0 for k in (*C2_CHECKS, "talk", *C2_OFFER_COUNTS)), r
    if r.get("stress_hidden"):
        o["stress_hidden"] = dict(x.split("=") for x in r["stress_hidden"].split("|"))
    return o


def build_c2(ab, st, be, gr) -> dict:
    grid = [{"tau": r["tau"], "n_max": r["n_max"], "total": r["total"],
             "mean_questions": r["mean_questions"], "questions_dist": json.loads(r["questions_dist"]),
             **{k: prop(r[k], r["total"]) for k in ("hidden", "acceptable", "not_covered", "unended")}}
            for r in records(gr)]
    return {"c2": {"ablation": [c2_row(r) for r in records(ab)],
                   "stress": [c2_row(r) for r in records(st)], "belief": records(be)},
            "grid": grid}


def c2_constants(dfs: dict, meta: dict) -> dict:
    """C2 seed and runs per cell as the export recorded them; every ablation/stress row must agree."""
    rows = pd.concat([dfs["c2_ablation"], dfs["c2_stress"]])
    assert set(rows.seed) == {meta["seed"]} and set(rows.runs) == {meta["runs_per_cell"]}, "C2 constants drifted"
    return {"c2_seed": int(meta["seed"]), "c2_runs_per_cell": int(meta["runs_per_cell"])}


# Release-path groups for the "exceptions or provisional advice" question (see KEYS_MD).
RELEASE_GROUPS = {
    "ratified_at_tau": ["gate_6a"],
    "strong_ratified_below_tau": ["named_yes_strong", "pick_one_of_two", "yes_to_both"],
    "clear_opener": ["gate_6b_opener"],
    "provisional": ["named_yes_bare_weak", "stop_ceiling", "stop_no_progress", "stop_non_answers",
                    "hold_not_covered", "fallback", "other"],
    "no_tips": ["no_tips"],
}
RELEASE_PATHS = [p for g in RELEASE_GROUPS.values() for p in g]
RELEASE_OUTCOMES = ("right", "acceptable", "outside_set")


def release_node(g: pd.DataFrame) -> dict:
    n = len(g)
    return {"n": n, **{o: prop(g[o].sum(), n) for o in RELEASE_OUTCOMES},
            "ratified_before_tips": prop(g.ratified_before_tips.sum(), n),
            "ratified_before_tips_term": prop(g.ratified_before_tips_term.sum(), n)}


def _at_release(g: pd.DataFrame) -> dict:
    """Strong confirmation of a first-tips term on the release turn and up to and including it."""
    n = len(g)
    return {"n": n,
            "strong_at_release_term": prop(g.strong_at_release_term.sum(), n),
            "strong_at_release_node_level": prop(g.strong_at_release_node_level.sum(), n),
            "term_up_to_release": prop((g.ratified_before_tips_term | g.strong_at_release_term).sum(), n),
            "node_level_up_to_release": prop((g.ratified_before_tips | g.strong_at_release_node_level).sum(), n)}


def build_release(rp: pd.DataFrame, study1: dict) -> dict:
    """Release pathway of the first tips, per ask-first arm, with the cross-tab against the outcomes."""
    plan4 = rp[rp.source == "plan4"]
    assert set(plan4.release_path) <= set(RELEASE_PATHS), set(plan4.release_path) - set(RELEASE_PATHS)
    arms = {}
    for cell, arm in ((c, a) for c, a in HEADLINE.items() if a != "off"):
        g = plan4[plan4.cell == cell]
        n = len(g)
        rel = g[g.release_path != "no_tips"]
        # the cross-tab margins must be the Study 1 counts
        for o in RELEASE_OUTCOMES:
            assert int(g[o].sum()) == study1["study1"]["arms"][arm][o]["k"], (arm, o)
        strong_at = rel.ratified_at_or_after & (rel.reply_at_release == "strong_yes")
        arms[arm] = {
            "cell": cell, "n": n, "released": len(rel),
            "paths": {p: prop((g.release_path == p).sum(), n) for p in RELEASE_PATHS},
            "groups": {k: prop(g.release_path.isin(v).sum(), n) for k, v in RELEASE_GROUPS.items()},
            "crosstab": {p: release_node(g[g.release_path == p]) for p in RELEASE_PATHS},
            "crosstab_groups": {k: release_node(g[g.release_path.isin(v)])
                                for k, v in RELEASE_GROUPS.items()},
            "prior_strong": prop(rel.ratified_before_tips.sum(), len(rel)),
            "prior_strong_term": prop(rel.ratified_before_tips_term.sum(), len(rel)),
            "strong_at_release": prop(strong_at.sum(), len(rel)),
            "strong_before_or_at_release": prop((rel.ratified_before_tips | strong_at).sum(), len(rel)),
            "ratified_at_release": prop(rel.ratified_at_or_after.sum(), len(rel)),
            "release_turn": {
                "all": _at_release(rel),
                "by_path": {p: _at_release(rel[rel.release_path == p]) for p in RELEASE_PATHS if p != "no_tips"},
                "by_group": {k: _at_release(rel[rel.release_path.isin(v)])
                             for k, v in RELEASE_GROUPS.items() if k != "no_tips"},
            },
            "intent_at_release": crosstabs.intent_xtab(rel),
            "recode_bound": crosstabs.recode_bound(g),
            "scenario_paths": {sc: {"n": len(x), "paths": {p: int((x.release_path == p).sum())
                                                           for p in RELEASE_PATHS}}
                               for sc, x in g.groupby("scenario", sort=True)},
        }
    d3a = {arm: crosstabs.d3a_cells(plan4[(plan4.cell == cell) & (plan4.release_path != "no_tips")])
           for cell, arm in HEADLINE.items() if arm != "off"}
    return {"source": "plan4", "arms": arms, "paths": RELEASE_PATHS, "groups": RELEASE_GROUPS, "d3a": d3a}


def build_all(dfs: dict, metas: dict) -> dict:
    stats = build_study1(dfs["study1_chats"])
    stats["taps_coding"] = build_taps_coding(dfs["tapped_replies"], stats["realism"]["taps_total"])
    stats["typed_coding"] = build_typed_coding(dfs["typed_replies"], stats["realism"]["per_cell"])
    d = dfs["study1_chats"]
    stats["opening_belief"] = build_opening_belief(dfs["opening_belief"], d[d.source == "plan4"])
    stats["release_paths"] = build_release(dfs["release_paths"], stats)
    stats["safety_gate"] = build_safety(dfs["safety_gate_runs"], dfs["safety_gate_messages"])
    com = records(dfs["comorbidity_coverage"])
    for c in com:
        c["removed_tip_ids"] = c["removed_tip_ids"].split(";") if c["removed_tip_ids"] else []
    stats["comorbidity"] = com
    stats["memory"] = build_memory(dfs["returning_checks"], metas["safety_memory"],
                                   metas["workbook_sha256_snapshot"])
    stats |= build_c2(dfs["c2_ablation"], dfs["c2_stress"], dfs["c2_belief"], dfs["grid_current"])
    stats["meta"] = {
        "input_sha256": {f"{n}.csv": hashlib.sha256((DATA / f"{n}.csv").read_bytes()).hexdigest()
                         for n in INPUTS} | {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                             for p in (SAFETY_MEMORY_META, C2_META, RELEASE_META)},
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "permutation_iterations": PERM_ITERS, "permutation_seed": PERM_SEED, "wilson_alpha": 0.05,
        "bootstrap_resamples": BOOT_ITERS, "bootstrap_seed": BOOT_SEED,
        **c2_constants(dfs, metas["c2"])}
    return {k: stats[k] for k in TOP_KEYS}


def main(out_dir: Path = OUT) -> None:
    out_dir.mkdir(exist_ok=True)
    stats = build_all(load(), load_meta())
    (out_dir / "stats.json").write_text(json.dumps(stats, indent=1, default=jsonable), encoding="utf-8")
    (out_dir / "tables.md").write_text(render_tables(stats), encoding="utf-8")
    (out_dir / "stats_keys.md").write_text(KEYS_MD, encoding="utf-8")
    print("wrote", sorted(p.name for p in out_dir.iterdir()))


if __name__ == "__main__":
    main()
