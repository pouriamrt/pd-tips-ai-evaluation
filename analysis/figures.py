"""Figure 4, Figure 5 and Figure S1 of the paper. Every plotted value is read from results/stats.json."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
FIGDIR = ROOT / "figures"

# Okabe-Ito
BLUE, ORANGE, GREEN, VERMIL, SKY, PURPLE, BLACK, YELLOW = (
    "#0072B2", "#E69F00", "#009E73", "#D55E00", "#56B4E9", "#CC79A7", "#000000", "#F0E442")
ARMS = ["off", "typed", "taps"]
ARM_NAME = {"off": "Answer at once", "typed": "Ask first (typed)", "taps": "Ask first (taps)"}
ARM_STYLE = {"off": (ORANGE, ""), "typed": (BLUE, "//"), "taps": (GREEN, "xx")}
TRAJ = ["direct_ratification", "repair", "unresolved_divergence", "over_determination", "unstabilized"]
TRAJ_NAME = ["Direct ratification", "Repair", "Unresolved divergence", "Over-determination", "Unstabilized"]
TRAJ_STYLE = [(BLUE, ""), (SKY, "//"), (VERMIL, "xx"), (ORANGE, ".."), (PURPLE, "\\\\")]
TABLE_STYLE = {  # colour, marker, hatch
    "default": (BLUE, "o", ""), "naive_yes": (VERMIL, "s", "//"),
    "first_draft": (GREEN, "^", ""), "oracle": (YELLOW, "D", "xx")}
TABLE_NAME = {"default": "System's table", "naive_yes": "Naive yes", "first_draft": "First draft",
              "oracle": "Oracle"}
# Certainty threshold of the release rules.
TAU = 0.7
WIDTH_IN = 17 / 2.54
FIG4, FIG5, FIG_S1 = "figure_4_by_scenario", "figure_5_acquiescence", "figure_S1_trajectories"
DOTTED = (0, (1, 1.5))
plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.labelsize": 8,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
                     "hatch.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False})


def load_stats() -> dict:
    return json.loads((OUT / "stats.json").read_text(encoding="utf-8"))


def _save(fig, outdir: Path, name: str) -> None:
    fig.savefig(outdir / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(outdir / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def _bars(ax, xs, rows, w, color, hatch):
    p = [r["p"] for r in rows]
    # clamp: Wilson bounds can sit 1e-16 inside p at 0 or 1. A deterministic cell (all runs identical) gets no
    # error bar, nor does a row marked no_interval (Figure 4's pooled All bars: chats of 7 openers are not
    # independent); NaN, not 0, so matplotlib draws neither the bar nor its caps.
    bare = [r.get("deterministic") or r.get("no_interval") for r in rows]
    nan = float("nan")
    err = [[nan if b else max(0.0, r["p"] - r["ci"][0]) for r, b in zip(rows, bare, strict=True)],
           [nan if b else max(0.0, r["ci"][1] - r["p"]) for r, b in zip(rows, bare, strict=True)]]
    return ax.bar(xs, p, w, yerr=err, color=color, hatch=hatch, edgecolor="black", linewidth=0.5,
                  capsize=2, error_kw={"linewidth": 0.8})


def figure_4(s: dict, outdir: Path) -> dict:
    scen = list(s["per_scenario"]) + ["All"]
    panels = (("a", "right", "Hidden topic"),
              ("b", "outside_set", "Outside accepted set"))
    data = {}
    fig, axes = plt.subplots(2, 1, figsize=(WIDTH_IN, 6.2), sharex=True)
    w = 0.26
    for ax, (key, outcome, ylabel) in zip(axes, panels, strict=True):
        data[key] = {}
        for j, arm in enumerate(ARMS):
            rows = {sc: (s["study1"]["arms"][arm][outcome] if sc == "All"
                         else s["per_scenario"][sc][arm][outcome]) for sc in scen}
            data[key][arm] = {sc: {"p": r["p"], "ci": r["ci"]} for sc, r in rows.items()}
            col, hatch = ARM_STYLE[arm]
            bars = [dict(r, no_interval=sc == "All") for sc, r in data[key][arm].items()]
            _bars(ax, [i + (j - 1) * w for i in range(len(scen))], bars, w, col, hatch)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel(f"{ylabel} (proportion)")
        ax.text(0.005, 0.97, f"({key.upper()})", transform=ax.transAxes, fontweight="bold", va="top")
    axes[1].set_xticks(range(len(scen)), scen)
    axes[1].set_xlabel("Scenario")
    handles = [Patch(facecolor=ARM_STYLE[a][0], hatch=ARM_STYLE[a][1], edgecolor="black",
                     linewidth=0.5, label=ARM_NAME[a]) for a in ARMS]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    _save(fig, outdir, FIG4)
    return data


def figure_s1(s: dict, outdir: Path) -> dict:
    data = {}
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 2.6))
    for y, arm in enumerate(("typed", "taps")):
        counts = s["study1"]["arms"][arm]["trajectory"]["counts"]
        data[arm] = {lab: counts.get(lab, 0) for lab in TRAJ}
        total = sum(data[arm].values())
        left = 0.0
        for lab, (col, hatch) in zip(TRAJ, TRAJ_STYLE, strict=True):
            share = 100 * data[arm][lab] / total
            ax.barh(y, share, left=left, color=col, hatch=hatch, edgecolor="black", linewidth=0.5)
            if data[arm][lab] >= 5:
                ax.text(left + share / 2, y, str(data[arm][lab]), ha="center", va="center",
                        bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.85})
            left += share
    ax.set_yticks([0, 1], ["Typed", "Taps"])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of chats (%)")
    handles = [Patch(facecolor=c, hatch=h, edgecolor="black", linewidth=0.5, label=n)
               for (c, h), n in zip(TRAJ_STYLE, TRAJ_NAME, strict=True)]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.38), ncol=3, frameon=False)
    fig.tight_layout()
    _save(fig, outdir, FIG_S1)
    return data


def figure_5(s: dict, outdir: Path) -> dict:
    ks = [0, 1, 2, 3]
    belief = {}
    for r in s["c2"]["belief"]:
        if r["reply"] == "weak_yes":
            val = r["mass_WV"] if r["reading"] == "two" else r["b_W"]
            belief.setdefault((r["reading"], r["table"]), {})[r["k"]] = val
    stress = {}
    for r in s["c2"]["stress"]:
        stress.setdefault(r["table"], {})[r["e_sim"]] = {"p": r["hidden"]["p"], "ci": r["hidden"]["ci"],
                                                         "deterministic": r["deterministic"]}
    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH_IN, 3.6))
    for reading, table in [("one", "default"), ("one", "naive_yes"), ("one", "first_draft"),
                           ("two", "default"), ("two", "naive_yes")]:
        col, mk, _ = TABLE_STYLE[table]
        one = reading == "one"
        a.plot(ks, [belief[(reading, table)][k] for k in ks], color=col, marker=mk,
               linestyle="-" if one else DOTTED, markerfacecolor=col if one else "white",
               linewidth=1.3, markersize=5)
    a.axhline(TAU, color="black", linestyle="--", linewidth=0.8)
    a.text(3.1, TAU + 0.02, r"$\tau$ = 0.7", ha="right", va="bottom")
    a.set_xticks(ks)
    a.set_xlabel("Bare (weak) yeses, k")
    a.set_ylabel("Belief mass")
    a.set_ylim(0, 1.05)
    a.set_xlim(-0.15, 3.15)
    a.text(-0.2, 1.07, "(A)", transform=a.transAxes, fontweight="bold")
    h1 = [Line2D([], [], color=TABLE_STYLE[t][0], marker=TABLE_STYLE[t][1], label=TABLE_NAME[t])
          for t in ("default", "naive_yes", "first_draft")]
    h1 += [Line2D([], [], color="gray", label="Single reading"),
           Line2D([], [], color="gray", linestyle=DOTTED, marker="o", markerfacecolor="white",
                  label="Pair (combined belief)")]
    a.legend(handles=h1, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False)
    tables = ["default", "naive_yes", "oracle"]
    w = 0.26
    es = sorted(stress["default"])
    for j, t in enumerate(tables):
        col, _, hatch = TABLE_STYLE[t]
        _bars(b, [i + (j - 1) * w for i in range(len(es))], [stress[t][e] for e in es], w, col, hatch)
    b.set_xticks(range(len(es)), [f"{e:g}" for e in es])
    b.set_xlabel(r"Simulated polite-yes rate ($e_{sim}$)")
    b.set_ylabel("Hidden topic reached\n(synthetic stress scenarios)")
    b.set_ylim(0, 1.05)
    b.text(-0.3, 1.07, "(B)", transform=b.transAxes, fontweight="bold")
    h2 = [Patch(facecolor=TABLE_STYLE[t][0], hatch=TABLE_STYLE[t][2], edgecolor="black", linewidth=0.5,
                label=TABLE_NAME[t]) for t in tables]
    b.legend(handles=h2, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False)
    fig.tight_layout()
    _save(fig, outdir, FIG5)
    return {"belief": belief, "stress": stress, "tau": TAU}


def main(outdir: Path | None = None) -> dict:
    outdir = Path(outdir) if outdir else FIGDIR
    outdir.mkdir(parents=True, exist_ok=True)
    s = load_stats()
    return {FIG4: figure_4(s, outdir), FIG5: figure_5(s, outdir), FIG_S1: figure_s1(s, outdir)}


if __name__ == "__main__":
    main()
