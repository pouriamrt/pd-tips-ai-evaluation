"""Statistics primitives for the PD-TIPS.AI Studies 1-3 analysis (Stage B)."""

import math

import numpy as np
import pandas as pd
from scipy.stats import binomtest, fisher_exact
from scipy.stats import t as t_dist
from statsmodels.stats.contingency_tables import StratifiedTable
from statsmodels.stats.proportion import proportion_confint

PERM_ITERS = 100_000
PERM_SEED = 7
BOOT_ITERS = 10_000
BOOT_SEED = 7
ARM_COL = "arm_label"


def wilson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    lo, hi = proportion_confint(k, n, alpha=alpha, method="wilson")
    return float(lo), float(hi)


def prop(k, n) -> dict:
    """The one shape for every reported proportion."""
    k, n = int(k), int(n)
    if n == 0:
        return {"k": k, "n": n, "p": None, "ci": None}
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": k / n, "ci": [lo, hi]}


def _stratum_table(g: pd.DataFrame, arm_a: str, arm_b: str, outcome: str):
    a, b = g[g[ARM_COL] == arm_a][outcome], g[g[ARM_COL] == arm_b][outcome]
    ka, na, kb, nb = int(a.sum()), len(a), int(b.sum()), len(b)
    return ka, na, kb, nb


def _perm_p(strata, rng) -> tuple[float, int | None]:
    """Two-sided stratified permutation p and the number of draws at least as extreme as observed.

    Statistic = pooled-proportion difference. Shuffling arm labels inside a stratum makes the arm-a
    count hypergeometric, so we draw that directly instead of materialising permutations.
    hits == 0 means p is the floor 1/(PERM_ITERS + 1), i.e. only "p < 1/PERM_ITERS" is known.
    """
    n_a_tot = sum(s[1] for s in strata)
    n_b_tot = sum(s[3] for s in strata)
    if n_a_tot == 0 or n_b_tot == 0:
        return float("nan"), None
    K = sum(s[0] + s[2] for s in strata)
    obs_a = sum(s[0] for s in strata)
    obs = obs_a / n_a_tot - (K - obs_a) / n_b_tot
    sim_a = np.zeros(PERM_ITERS)
    for ka, na, kb, nb in strata:
        if na and nb:
            sim_a += rng.hypergeometric(ka + kb, na + nb - ka - kb, na, size=PERM_ITERS)
        else:
            sim_a += ka
    sim = sim_a / n_a_tot - (K - sim_a) / n_b_tot
    hits = int(np.sum(np.abs(sim) >= abs(obs) - 1e-12))
    return (hits + 1) / (PERM_ITERS + 1), hits


def stratified_compare(df: pd.DataFrame, arm_a: str, arm_b: str, outcome: str,
                       stratum: str = "scenario") -> dict:
    """Arm a vs arm b on a boolean outcome, stratified.

    or_mh is the odds of the outcome in arm a relative to arm b. Strata where the
    outcome does not vary (or an arm is absent) cannot inform MH/CMH; they are
    listed in `strata` with informative=False, never dropped silently.
    """
    strata, tables = [], []
    for name, g in df.groupby(stratum, sort=True):
        ka, na, kb, nb = _stratum_table(g, arm_a, arm_b, outcome)
        informative = na > 0 and nb > 0 and 0 < ka + kb < na + nb
        strata.append({"stratum": str(name), "k_a": ka, "n_a": na, "k_b": kb, "n_b": nb,
                       "informative": bool(informative)})
        if informative:
            tables.append(np.array([[ka, na - ka], [kb, nb - kb]]))

    ka, na = sum(s["k_a"] for s in strata), sum(s["n_a"] for s in strata)
    kb, nb = sum(s["k_b"] for s in strata), sum(s["n_b"] for s in strata)
    out = {"stratum": stratum, "arm_a": arm_a, "arm_b": arm_b, "outcome": outcome,
           "arms": {arm_a: prop(ka, na), arm_b: prop(kb, nb)},
           "or_mh": None, "or_mh_reason": None, "ci": None, "p_cmh": None,
           "p_cmh_reason": None, "p_homogeneity": None, "p_homogeneity_reason": None,
           "n_strata_informative": len(tables),
           "n_strata_total": len(strata), "strata": strata}

    if tables:
        st = StratifiedTable(tables)
        if len(tables) < 2:
            out["p_homogeneity_reason"] = "fewer than 2 informative strata"
        else:
            try:
                with np.errstate(all="ignore"):
                    ph = float(st.test_equal_odds().pvalue)
                if math.isfinite(ph):
                    out["p_homogeneity"] = ph
                else:
                    out["p_homogeneity_reason"] = "Breslow-Day statistic not finite"
            except Exception as e:  # noqa: BLE001
                out["p_homogeneity_reason"] = f"Breslow-Day failed: {e}"
        try:
            out["p_cmh"] = float(st.test_null_odds(correction=True).pvalue)
        except Exception as e:  # noqa: BLE001 - report, don't crash a whole run
            out["p_cmh_reason"] = f"CMH failed: {e}"
        with np.errstate(all="ignore"):  # zero cells give inf/nan, handled below
            or_mh = float(st.oddsratio_pooled)
            ci = [float(x) for x in st.oddsratio_pooled_confint()] if math.isfinite(or_mh) and or_mh > 0 else []
        if math.isfinite(or_mh) and or_mh > 0:
            out["or_mh"] = or_mh
            out["ci"] = ci if all(math.isfinite(x) for x in ci) else None
        else:
            out["or_mh_reason"] = "zero cell in pooled MH numerator or denominator"
    else:
        out["or_mh_reason"] = out["p_cmh_reason"] = "no stratum has outcome variation"
        out["p_homogeneity_reason"] = "no stratum has outcome variation"

    out["p_exact"], out["p_exact_hits"] = _perm_p(
        [(s["k_a"], s["n_a"], s["k_b"], s["n_b"]) for s in strata], np.random.default_rng(PERM_SEED))
    out["degenerate"] = ka + kb == 0 or ka + kb == na + nb  # no events (or all events) in both arms
    pooled = [[ka, na - ka], [kb, nb - kb]]
    out["p_fisher_pooled"] = float(fisher_exact(pooled)[1]) if na and nb else None
    return out


def sign_test(diffs) -> dict:
    """Exact two-sided sign test against a median difference of 0; ties (diff == 0) are dropped."""
    pos, neg = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    return {"n_pos": int(pos), "n_neg": int(neg), "n_ties": len(diffs) - int(pos) - int(neg),
            "p": float(binomtest(pos, pos + neg, 0.5).pvalue) if pos + neg else None}


def scenario_level(df: pd.DataFrame, arm_a: str, arm_b: str, outcome: str,
                   stratum: str = "scenario") -> dict:
    """Scenarios as the unit: per-scenario p_a - p_b, their mean, t CI, sign test, cluster bootstrap.

    The bootstrap resamples whole scenarios (BOOT_ITERS resamples, default_rng(BOOT_SEED)) and takes the
    2.5/97.5 percentiles of the mean difference.
    """
    per = {}
    for name, g in df.groupby(stratum, sort=True):
        ka, na, kb, nb = _stratum_table(g, arm_a, arm_b, outcome)
        if not (na and nb):
            raise ValueError(f"{stratum} {name}: arm {arm_a if not na else arm_b} has no rows")
        per[str(name)] = {"k_a": ka, "n_a": na, "k_b": kb, "n_b": nb, "p_a": ka / na, "p_b": kb / nb,
                          "diff": ka / na - kb / nb}
    d = np.array([v["diff"] for v in per.values()])
    n = len(d)
    mean = float(d.mean())
    sd = float(d.std(ddof=1)) if n > 1 else None
    t_ci = None
    if sd is not None:
        half = float(t_dist.ppf(0.975, n - 1)) * sd / math.sqrt(n)
        t_ci = [mean - half, mean + half]
    boot = d[np.random.default_rng(BOOT_SEED).integers(0, n, size=(BOOT_ITERS, n))].mean(axis=1)
    return {"stratum": stratum, "arm_a": arm_a, "arm_b": arm_b, "outcome": outcome,
            "difference": "p_a - p_b", "per_scenario": per, "n_scenarios": n,
            "mean_diff": mean, "sd_diff": sd, "t_df": n - 1, "t_ci": t_ci,
            "sign_test": sign_test(d),
            "bootstrap_ci": [float(x) for x in np.percentile(boot, [2.5, 97.5])],
            "bootstrap_resamples": BOOT_ITERS, "bootstrap_seed": BOOT_SEED}
