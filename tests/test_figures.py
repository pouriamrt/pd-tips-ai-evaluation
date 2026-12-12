import json

import pytest
from PIL import Image

import figures

STATS = json.loads((figures.OUT / "stats.json").read_text(encoding="utf-8"))
NAMES = [figures.FIG4, figures.FIG5, figures.FIG_S1]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("figs")
    return out, figures.main(out)


def test_figures_written_at_300dpi(built):
    out, _ = built
    for n in NAMES:
        dpi = Image.open(out / f"{n}.png").info["dpi"]
        assert dpi == pytest.approx((300, 300), abs=1)
        assert (out / f"{n}.pdf").stat().st_size > 0


def test_figure_4_values_match_stats(built):
    d = built[1][figures.FIG4]
    for panel, outcome in (("a", "right"), ("b", "outside_set")):
        for arm in figures.ARMS:
            for sc, row in STATS["per_scenario"].items():
                assert d[panel][arm][sc]["p"] == row[arm][outcome]["p"]
                assert d[panel][arm][sc]["ci"] == row[arm][outcome]["ci"]
            assert d[panel][arm]["All"]["p"] == STATS["study1"]["arms"][arm][outcome]["p"]


def test_figure_s1_values_match_stats(built):
    d = built[1][figures.FIG_S1]
    for arm in ("typed", "taps"):
        c = STATS["study1"]["arms"][arm]["trajectory"]["counts"]
        assert [d[arm][lab] for lab in figures.TRAJ] == [c.get(lab, 0) for lab in figures.TRAJ]


def test_figure_5_values_match_stats(built):
    d = built[1][figures.FIG5]
    for r in STATS["c2"]["belief"]:
        if r["reply"] != "weak_yes":
            continue
        key = "mass_WV" if r["reading"] == "two" else "b_W"
        got = d["belief"].get((r["reading"], r["table"]))
        if got is not None:
            assert got[r["k"]] == r[key]
    for r in STATS["c2"]["stress"]:
        assert d["stress"][r["table"]][r["e_sim"]]["p"] == r["hidden"]["p"]
        assert d["stress"][r["table"]][r["e_sim"]]["ci"] == r["hidden"]["ci"]
    assert d["tau"] == 0.7
    assert all(r["wrong_offers_one"] == 0 for r in STATS["c2"]["stress"])


def test_bars_skip_interval_for_no_interval_rows():
    """Figure 4: the pooled All bars carry no error bar; per-scenario bars keep theirs."""
    fig, ax = figures.plt.subplots()
    rows = [{"p": 0.5, "ci": [0.3, 0.7]}, {"p": 0.5, "ci": [0.3, 0.7], "no_interval": True}]
    bars = figures._bars(ax, [0, 1], rows, 0.3, "black", "")
    segs = bars.errorbar.lines[2][0].get_segments()
    assert round(abs(segs[0][1][1] - segs[0][0][1]), 6) == 0.4
    assert segs[1].size == 0  # NaN: no error bar is drawn
    assert all(cap.get_xydata()[1][1] != cap.get_xydata()[1][1] for cap in bars.errorbar.lines[1])  # nor caps
    figures.plt.close(fig)
