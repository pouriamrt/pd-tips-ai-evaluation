import math

import numpy as np
import pandas as pd
import pytest
from scipy.stats import hypergeom
from stats_core import stratified_compare, wilson
from statsmodels.stats.proportion import proportion_confint


@pytest.mark.parametrize("k,n", [(0, 20), (20, 20), (38, 140), (3, 140), (1, 140)])
def test_wilson_matches_statsmodels_at_edges(k, n):
    assert wilson(k, n) == pytest.approx(proportion_confint(k, n, method="wilson"))


@pytest.mark.parametrize("k,n", [(0, 20), (20, 20)])
def test_wilson_finite_at_extremes(k, n):
    lo, hi = wilson(k, n)
    assert math.isfinite(lo) and math.isfinite(hi) and 0 <= lo <= hi <= 1


def toy_with_one_stratum_all_zero():
    rows = []
    # (stratum, arm, k, n)
    for s, arm, k, n in [
        ("S1", "off", 8, 20), ("S1", "typed", 2, 20),
        ("S2", "off", 10, 20), ("S2", "typed", 5, 20),
        ("S3", "off", 0, 20), ("S3", "typed", 0, 20),
    ]:
        rows += [{"scenario": s, "arm_label": arm, "outside_set": i < k} for i in range(n)]
    return pd.DataFrame(rows)


def test_cmh_handles_all_zero_stratum():
    df = toy_with_one_stratum_all_zero()
    r = stratified_compare(df, "off", "typed", "outside_set")
    assert math.isfinite(r["p_cmh"])
    assert r["n_strata_informative"] < df["scenario"].nunique()
    assert r["stratum"] == "scenario"
    assert [s["informative"] for s in r["strata"]] == [True, True, False]


def test_undefined_or_is_none_with_reason():
    df = toy_with_one_stratum_all_zero()
    df = df[df.scenario == "S3"]
    r = stratified_compare(df, "off", "typed", "outside_set")
    assert r["or_mh"] is None and r["or_mh_reason"]
    assert r["n_strata_informative"] == 0


def test_permutation_p_is_reproducible():
    df = toy_with_one_stratum_all_zero()
    a = stratified_compare(df, "off", "typed", "outside_set")
    b = stratified_compare(df, "off", "typed", "outside_set")
    assert a["p_exact"] == b["p_exact"] and 0 < a["p_exact"] < 0.1


def _two_stratum_df():
    rows = []
    for s, arm, k, n in [("S1", "off", 6, 10), ("S1", "typed", 2, 10),
                         ("S2", "off", 5, 10), ("S2", "typed", 1, 10)]:
        rows += [{"scenario": s, "arm_label": arm, "right": i < k} for i in range(n)]
    return pd.DataFrame(rows)


def test_hand_worked_mh_or_and_exact_p():
    r = stratified_compare(_two_stratum_df(), "off", "typed", "right")
    # MH OR = (6*8/20 + 5*9/20) / (4*2/20 + 5*1/20) = 93/13
    assert r["or_mh"] == pytest.approx(93 / 13)
    # Exact conditional p: arm-off count per stratum is hypergeometric(20, K, 10);
    # with equal arm sizes the statistic is monotone in the summed count t.
    pmf = np.convolve(hypergeom.pmf(np.arange(11), 20, 8, 10),
                      hypergeom.pmf(np.arange(11), 20, 6, 10))
    t = np.arange(len(pmf))
    obs = 11
    exact = pmf[np.abs(2 * t - 14) >= abs(2 * obs - 14)].sum()
    se = math.sqrt(exact * (1 - exact) / 100_000)
    assert abs(r["p_exact"] - exact) < 3 * se
    assert r["p_homogeneity"] is not None and 0 <= r["p_homogeneity"] <= 1


def test_degenerate_flag_and_homogeneity_reason():
    df = toy_with_one_stratum_all_zero()
    df = df[df.scenario == "S3"]
    r = stratified_compare(df, "off", "typed", "outside_set")
    assert r["degenerate"] is True and r["p_homogeneity"] is None and r["p_homogeneity_reason"]
    assert r["or_mh_reason"] == "no stratum has outcome variation"


def test_sign_test_on_toy_examples():
    from stats_core import sign_test

    # 3 up, 1 down, 1 tie: p = 2 * P(X <= 1 | n=4) = 2 * 5/16
    assert sign_test([0.1, 0.2, 0.0, -0.1, 0.3]) == {"n_pos": 3, "n_neg": 1, "n_ties": 1, "p": pytest.approx(0.625)}
    # 6 up, 1 down: p = 2 * (1 + 7) / 128
    assert sign_test([0.1] * 6 + [-0.1])["p"] == pytest.approx(0.125)
    assert sign_test([0.0, 0.0])["p"] is None


def test_scenario_level_by_hand():
    from stats_core import scenario_level

    r = scenario_level(_two_stratum_df(), "typed", "off", "right")
    assert [r["per_scenario"][s]["diff"] for s in ("S1", "S2")] == [pytest.approx(-0.4), pytest.approx(-0.4)]
    assert r["mean_diff"] == pytest.approx(-0.4) and r["t_ci"] == [pytest.approx(-0.4), pytest.approx(-0.4)]
    assert r["bootstrap_ci"] == [pytest.approx(-0.4), pytest.approx(-0.4)]
    assert r["sign_test"]["n_neg"] == 2 and r["sign_test"]["p"] == pytest.approx(0.5)


def test_permutation_hits_reproduce_p():
    from stats_core import PERM_ITERS

    r = stratified_compare(toy_with_one_stratum_all_zero(), "off", "typed", "outside_set")
    assert r["p_exact"] == (r["p_exact_hits"] + 1) / (PERM_ITERS + 1)
