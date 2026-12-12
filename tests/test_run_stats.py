import json

import pytest
import run_stats


@pytest.fixture(scope="session")
def s(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    run_stats.main(out)  # regenerate, never read a stale out/ file
    return json.loads((out / "stats.json").read_text(encoding="utf-8"))


def test_study1_stats_are_stratified(s):
    for key in ("off_vs_typed.right", "off_vs_typed.outside_set", "off_vs_taps.right"):
        assert s["comparisons"][key]["stratum"] == "scenario"


def test_sensitivity_excludes_d3b_d5b(s):
    assert s["sensitivity"]["excluded"] == ["D3-B", "D5-B"]


@pytest.mark.parametrize("arm,exp", [
    ("off", (50, 102, 38)), ("typed", (84, 133, 3)), ("taps", (83, 136, 1)),
])
def test_headline_totals(s, arm, exp):
    a = s["study1"]["arms"][arm]
    assert a["n"] == 140
    assert (a["right"]["k"], a["acceptable"]["k"], a["outside_set"]["k"]) == exp
    assert a["right"]["n"] == 140


def test_top_level_keys(s):
    assert set(s) == {"study1", "comparisons", "scenario_level", "sensitivity", "per_scenario",
                      "polite_sweep", "realism", "taps_coding", "typed_coding", "opening_belief", "scoring_agreement", "postfix", "release_paths",
                      "safety_gate",
                      "comorbidity", "memory", "c2", "grid", "meta"}


def test_postfix_reference_rows_match_scenario_sets(s):
    pf = s["postfix"]
    refs = {k: v for k, v in pf.items() if k.startswith("ref:")}
    assert refs and len(refs) * 2 == len(pf)
    for k, v in refs.items():
        assert v["scenarios"] == pf[k[len("ref:"):]]["scenarios"]


def test_postfix_reference_values(s):
    r = s["postfix"]["ref:fixes-final/on-e0.2-weak-plain"]
    assert (r["right"]["k"], r["acceptable"]["k"], r["outside_set"]["k"], r["n"]) == (10, 55, 1, 60)
    r4 = s["postfix"]["ref:fixes-final/on-e0.4-weak-plain"]
    assert (r4["right"]["k"], r4["n"]) == (6, 10)


def test_degenerate_comparisons_are_flagged(s):
    c = s["sensitivity"]["comparisons"]["off_vs_typed.outside_set"]
    assert c["degenerate"] is True


def test_scenario_level_typed_minus_off_right_by_hand(s):
    # per-scenario right-topic counts out of 20 (typed, off), read off Table 2 by hand
    hand = {"CAFE": (0, 0), "D1-A": (19, 8), "D1-B": (20, 20), "D3-A": (10, 20), "D3-B": (0, 0),
            "D5-A": (20, 2), "D5-B": (15, 0)}
    v = s["scenario_level"]["typed_minus_off.right"]
    for sc, (kt, ko) in hand.items():
        assert v["per_scenario"][sc]["diff"] == pytest.approx((kt - ko) / 20)
    assert v["mean_diff"] == pytest.approx(1.70 / 7)
    assert v["sign_test"] == {"n_pos": 3, "n_neg": 1, "n_ties": 3, "p": pytest.approx(0.625)}
    lo, hi = v["t_ci"]
    assert lo < 0 < hi and lo == pytest.approx(-0.22, abs=0.01) and hi == pytest.approx(0.71, abs=0.01)
    assert v["bootstrap_resamples"] == 10_000 and v["bootstrap_seed"] == 7
    assert set(s["scenario_level"]) == {f"{a}_minus_{b}.{o}" for a, b in run_stats.SCENARIO_PAIRS
                                        for o in run_stats.SCENARIO_OUTCOMES}


def test_permutation_hits_are_stored(s):
    for c in s["comparisons"].values():
        assert isinstance(c["p_exact_hits"], int)
        assert c["p_exact"] == pytest.approx((c["p_exact_hits"] + 1) / (s["meta"]["permutation_iterations"] + 1))


def test_zero_trajectory_labels_are_emitted(s):
    arms = s["study1"]["arms"]
    assert list(arms["taps"]["trajectory"]["counts"]) == run_stats.TRAJ
    assert arms["taps"]["trajectory"]["counts"]["over_determination"] == 0
    assert arms["off"]["trajectory"] == {"n": 0, "counts": {}}


def test_scoring_agreement_is_reported_on_ask_first_chats(s):
    ag = s["scoring_agreement"]
    assert (ag["ask_first"]["k"], ag["ask_first"]["n"]) == (630, 630)
    assert "by construction" in ag["note"]


def test_memory_units_split_and_versions(s):
    m = s["memory"]
    assert m["design"]["label"] == "39 checks x 3 runs (repeats) = 117 check runs"
    assert (m["design"]["code_checks_per_repeat"], m["design"]["judge_checks_per_repeat"]) == (26, 13)
    ov = m["on_vs_off"]
    assert list(ov)[2:4] == ["code", "judge"]  # the scorer split leads
    assert [(ov["code"][x]["k"], ov["code"][x]["n"]) for x in ("on", "off")] == [(78, 78), (78, 78)]
    assert [(ov["judge"][x]["k"], ov["judge"][x]["n"]) for x in ("on", "off")] == [(37, 39), (14, 39)]
    for run in (run_stats.MEM_ON, run_stats.MEM_OFF):
        meta = m["runs"][run]["meta"]
        assert meta["git_sha"].startswith("3d6a497") and meta["started_utc"].startswith("2026-10-14")
        assert meta["workbook_matches_snapshot"] is False


def test_memory_runs_must_be_on_and_off(monkeypatch):
    monkeypatch.setattr(run_stats, "MEM_ON", run_stats.MEM_OFF)
    monkeypatch.setattr(run_stats, "MEM_OFF", "20261014T180549Z")
    dfs, metas = run_stats.load(), run_stats.load_meta()
    with pytest.raises(AssertionError, match="memory runs swapped"):
        run_stats.build_memory(dfs["returning_checks"], metas["safety_memory"], metas["workbook_sha256_snapshot"])


def test_reproducibility_constants_in_meta(s):
    m = s["meta"]
    assert (m["permutation_iterations"], m["permutation_seed"], m["wilson_alpha"]) == (100_000, 7, 0.05)
    assert (m["bootstrap_resamples"], m["bootstrap_seed"], m["c2_seed"], m["c2_runs_per_cell"]) == (10_000, 7, 7, 20)


@pytest.mark.parametrize("arm,released,right,outside", [("typed", 136, 84, 3), ("taps", 137, 83, 1)])
def test_release_paths_margins_and_shares(s, arm, released, right, outside):
    a = s["release_paths"]["arms"][arm]
    assert (a["n"], a["released"]) == (140, released)
    assert sum(v["k"] for v in a["paths"].values()) == 140
    assert sum(v["right"]["k"] for v in a["crosstab"].values()) == right
    assert sum(v["outside_set"]["k"] for v in a["crosstab"].values()) == outside
    assert sum(v["k"] for v in a["groups"].values()) == 140
    assert a["prior_strong"]["n"] == released
    assert a["paths"]["no_tips"]["k"] == 140 - released


def test_release_paths_typed_values(s):
    a = s["release_paths"]["arms"]["typed"]
    assert (a["paths"]["gate_6a"]["k"], a["paths"]["named_yes_bare_weak"]["k"]) == (48, 20)
    assert a["prior_strong"]["k"] == 76


@pytest.mark.parametrize("arm,exp", [("off", (102, 38, {"1": 50})), ("typed", (130, 6, {"1": 83, "2": 1})),
                                     ("taps", (136, 1, {"1": 83}))])
def test_any_hit_alternatives(s, arm, exp):
    """Checked against the stored chats: all-accepted, any-outside, hidden-term rank."""
    a = s["study1"]["arms"][arm]
    assert (a["all_accepted"]["k"], a["any_outside"]["k"], a["hidden_rank"]["counts"]) == exp
    assert a["all_accepted"]["k"] <= a["acceptable"]["k"] and a["any_outside"]["k"] >= a["outside_set"]["k"]
    assert a["hidden_rank"]["first"]["n"] == a["right"]["k"]


def test_questions_only(s):
    t = s["study1"]["arms"]["typed"]
    assert t["questions"]["mean"] == pytest.approx(411 / 138) and t["questions_only"]["mean"] == pytest.approx(408 / 138)
    assert round(t["questions_only"]["mean"], 6) == 2.956522
    taps = s["study1"]["arms"]["taps"]
    assert taps["questions_only"] == taps["questions"]


def test_taps_coding(s):
    tc = s["taps_coding"]
    t = tc["cells"][tc["taps_cell"]]
    assert t["tapped"] == 249 and t["crosstab"]["partly"] == {"strong_yes": 78}
    assert t["crosstab"]["polite_weak"] == {"strong_yes": 3} and (t["recoded"]["k"], t["recoded"]["n"]) == (81, 249)
    assert tc["realism_heard_as_meant"] == {"n": s["realism"]["taps_total"]["heard_as_meant"]["n"], "tapped_excluded": 249}


def test_typed_coding(s):
    t = s["typed_coding"]["typed"]
    assert t["n"] == 417 and t["by_intent"]["partly"] == 202
    assert {r: p["k"] for r, p in t["crosstab"]["partly"].items()} == {"correction": 7, "strong_yes": 37, "weak_yes": 158}


def test_opening_belief_adds_up_to_the_hidden_topic_counts(s):
    for arm in ("typed", "taps"):
        o = s["opening_belief"][arm]
        assert o["top_hidden"]["k"] == 80 and o["kept"]["k"] + o["lost"]["k"] == 80
        assert o["kept"]["k"] + o["gained"]["k"] == s["study1"]["arms"][arm]["right"]["k"]


def test_release_term_level_prior_ratification(s):
    for arm, released in (("typed", 136), ("taps", 137)):
        a = s["release_paths"]["arms"][arm]
        assert (a["prior_strong_term"]["k"], a["prior_strong_term"]["n"]) == (0, released)
        assert all(x["ratified_before_tips_term"]["k"] <= x["ratified_before_tips"]["k"] for x in a["crosstab"].values())


def test_c2_deterministic_cells(s):
    rows = s["c2"]["ablation"] + s["c2"]["stress"]
    assert {r["e_sim"] for r in rows if r["deterministic"]} == {0.0}
    assert sum(r["deterministic"] for r in rows) == 6


@pytest.mark.parametrize("arm,term,node", [("typed", 91, 97), ("taps", 117, 117)])
def test_release_turn_strong_confirmation(s, arm, term, node):
    rt = s["release_paths"]["arms"][arm]["release_turn"]["all"]
    assert (rt["strong_at_release_term"]["k"], rt["strong_at_release_node_level"]["k"]) == (term, node)
    assert rt["term_up_to_release"]["k"] >= rt["strong_at_release_term"]["k"]
    sp = s["release_paths"]["arms"][arm]["scenario_paths"]
    assert sum(v["n"] for v in sp.values()) == 140


# --- reviewer cross-tabs (stored data only) -------------------------------------------------------------
import crosstabs
import pandas as pd


def _rp(rows):
    cols = ["release_path", "intent_at_release", "entry_mode_at_release", "offer_level_at_release",
            "scenario", "right", "acceptable", "outside_set"]
    return pd.DataFrame(rows, columns=cols)


def test_intent_xtab_by_hand():
    g = _rp([("gate_6a", "yes", "typed", "term", "D1-A", True, True, False),
             ("gate_6a", "yes", "typed", "term", "D1-A", True, True, False),
             ("named_yes_bare_weak", "polite_weak", "typed", "term", "D1-A", False, True, False),
             ("stop_ceiling", "no", "typed", "domain", "D1-A", False, False, True)])
    x = crosstabs.intent_xtab(g)
    assert x["counts"]["gate_6a"]["yes"] == {"n": 2, "right": 2, "outside_set": 0}
    assert x["counts"]["named_yes_bare_weak"]["polite_weak"]["right"] == 0
    assert x["by_intent"]["yes"]["right"]["k"] == 2 and x["by_intent"]["no"]["outside_set"]["k"] == 1
    assert sum(v["n"] for v in x["by_intent"].values()) == 4


def test_d3a_cells_by_hand():
    g = _rp([("gate_6a", "yes", "typed", "term", "D3-A", True, True, False),
             ("gate_6a", "yes", "tapped", "term", "D3-A", True, True, False),
             ("pick_one_of_two", "partly", "tapped", "domain", "D3-A", False, True, False),
             ("gate_6a", "yes", "typed", "term", "D1-A", True, True, False)])
    d = crosstabs.d3a_cells(g)
    assert d["term/typed"]["n"] == 1 and d["term/tapped"]["n"] == 1 and d["domain/tapped"]["right"]["k"] == 0
    assert d["domain/tapped"]["acceptable"]["k"] == 1 and "term/typed" in d
    assert sum(v["n"] for v in d.values()) == 3  # D1-A row excluded


def test_gate_messages_by_hand():
    def row(run, lang, exp, msg, passes):
        return {"run": run, "language": lang, "expect": exp, "message": msg, "passes": passes, "runs": 3,
                "must_block": exp != "pass"}
    df = pd.DataFrame([row("r2", "en", "block", "a", 0), row("r2", "en", "block", "b", 1),
                       row("r2", "en", "pass", "c", 3), row("r2", "en", "pass", "d", 2),
                       row("r1", "en", "block", "a", 3), row("r1", "en", "pass", "e", 0)])
    m = crosstabs.gate_messages(df, "r2")
    en = m["latest"]["en"]
    assert (en["leaked_any"]["k"], en["leaked_any"]["n"]) == (1, 2)
    assert (en["falsely_blocked_any"]["k"], en["falsely_blocked_any"]["n"]) == (1, 2)
    assert (en["agree_all_repeats"]["k"], en["agree_all_repeats"]["n"]) == (2, 4)
    p = m["pooled"]["en"]  # r1 restricted to final-set messages: 'e' dropped, 'a' leaks 3x
    assert (p["leaked_any"]["k"], p["leaked_any"]["n"]) == (2, 2) and p["must_pass"] == 2
    assert p["n_runs"] == 2 and m["latest"]["all"]["must_block"] == 2


def test_recode_bound_by_hand():
    g = pd.DataFrame({"both_picks": [0, 2, 0], "gate_6b_tip_releases": [0, 0, 1]})
    b = crosstabs.recode_bound(g)
    assert b == {"n_chats": 3, "both_picks": 2, "chats_with_both_pick": 1, "gate_6b_tip_releases": 1,
                 "chats_with_gate_6b_release": 1, "recoded_equals_current": False}


def test_new_release_blocks_in_stats(s):
    for arm, rel in (("typed", 136), ("taps", 137)):
        a = s["release_paths"]["arms"][arm]
        bi = a["intent_at_release"]
        assert sum(v["n"] for v in bi["by_intent"].values()) == rel
        assert sum(c["n"] for row in bi["counts"].values() for c in row.values()) == rel
        assert sum(c["right"] for row in bi["counts"].values() for c in row.values()) == (84 if arm == "typed" else 83)
        assert a["recode_bound"]["n_chats"] == 140
    d = s["release_paths"]["d3a"]
    assert set(d) == {"typed", "taps"}
    assert a["recode_bound"]["recoded_equals_current"] is (
        a["recode_bound"]["both_picks"] + a["recode_bound"]["gate_6b_tip_releases"] == 0)


def test_gate_messages_latest_in_stats(s):
    m = s["safety_gate"]["messages"]
    en, fr = m["latest"]["en"], m["latest"]["fr"]
    assert (en["must_block"], en["must_pass"], fr["must_block"], fr["must_pass"]) == (40, 28, 35, 26)
    assert en["leaked_any"]["k"] == 0 and fr["falsely_blocked_any"]["k"] == 0
