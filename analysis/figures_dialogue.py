"""Figures 2 and 3 of the paper: two stored chats with the belief after each turn. Text is quoted verbatim.

Figure 2: the first chat in file order whose first tips the tau rule released (rule stated after the runs).
Figure 3: the first stored CAFE chat (rule fixed before any transcript was read).
Both come from data/chats/plan4/on-e0.2-weak-plain.jsonl.
"""

from __future__ import annotations

import io
import json
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "tables"
OUT = ROOT / "figures"
TAU = 0.7  # certainty threshold of the release rules
PERSON, SYSTEM = "#ececec", "#fbe3cf"
REPLY = {"weak_yes": "weak yes", "strong_yes": "strong yes", "correction": "correction"}
ACT = {"offer_two": "T2, two readings", "offer_one": "T2, one reading", "talk": "acknowledgment",
       "tips": "T4, tips"}
NODE = {  # taxonomy names of the nodes offered in these two chats
    "domain:handling_daily_tasks_transitions_independance": "daily tasks",
    "domain:physical_symptoms_body_changes": "physical symptoms",
    "domain:mood_memory_concentration": "mood and memory",
    "domain:managing_medication_care": "medication and care",
    "domain:staying_active_engaged": "staying active",
    "sub_domain:movement_mobility": "movement and mobility",
    "sub_domain:adl_practical_adaptations": "practical adaptations",
    "term:bathing_dressing_eating": "bathing, dressing, eating",
    "term:stiffness": "stiffness",
    "term:tremors": "tremors",
}
FS, WRAP = 6.9, 66  # font size (pt) and wrap width (characters)
LINE_IN = FS * 1.3 / 72  # line height in inches
TAG_IN, GAP_IN, PAD_IN = 0.13, 0.07, 0.07
WIDTH_IN, DPI = 7.4, 300
GREY, ORANGE, BLUE = "#7f7f7f", "#d55e00", "#0072b2"  # Okabe-Ito
PANELS = {
    "A": {
        "src": "figure_2_chat.json",
        "terms": {"slow_movement_bradykinesia": ("Slow movement (bradykinesia)", GREY),
                  "mental_overload": ("Mental overload", ORANGE),
                  "bathing_dressing_eating": ("Bathing, dressing, eating (hidden topic)", BLUE)},
        "end": ("τ reached: tips on the hidden topic (T4).", "#1a6b2f"),
        "note": ("The words of the reply at turn 2 accept both readings; the reader recorded a strong pick "
                 "of the first. After a strong yes to the single reading, the hidden topic rises above τ "
                 "and the τ rule releases tips."),
    },
    "B": {
        "src": "figure_3_chat.json",
        "terms": {"tremors": ("Tremors", GREY),
                  "independance_home_safety": ("Independence, home safety", ORANGE),
                  "bathing_dressing_eating": ("Bathing, dressing, eating (hidden topic)", BLUE)},
        "end": ("Turn limit reached: no tips were given (no T4).", "#8b0000"),
        "note": ("At turn 5 the person picks “daily tasks and independence”, which contains the hidden "
                 "topic; the belief then favors a neighboring term and never reaches τ. Acknowledgments "
                 "are not replaced by the question ceiling."),
    },
}


def blocks(turns: list[dict]) -> list[tuple[str, str, str, float]]:
    """(tag, text, fill, x-indent) for each message, person then assistant."""
    out, prev_act = [], None
    for k, t in enumerate(turns, 1):
        rec = t["record"]
        heard = REPLY.get(rec["reply"], rec["reply"])
        if prev_act == "offer_two" and rec["picked"] == "neither" and rec["reply"] != "correction":
            # the pair update follows the pick: a weak yes marked "neither" uses the neither row
            heard += ", pick “neither” (neither row used)"
        # T3 only answers an offered reading; after an acknowledgment the reply is not a T3
        who = ("T1, concern" if k == 1 else
               f"T3, read as {heard}" if prev_act in ("offer_one", "offer_two") else f"reply, read as {heard}")
        out.append((f"Person, turn {k}: {who}", f"“{t['user']}”", PERSON, 0.0))
        act = ACT.get(rec["act"], rec["act"])
        if rec["act"].startswith("offer"):
            act += ": " + " | ".join(NODE[n] for n in rec["readings"])
        out.append((f"Assistant: {act}", t["content"], SYSTEM, 0.16))
        prev_act = rec["act"]
    return out


def panel(cfg: dict) -> Image.Image:
    turns = json.loads((DATA / cfg["src"]).read_text(encoding="utf-8"))["chat"]["turns"]
    items = []
    for tag, txt, fill, x in blocks(turns):
        lines = [w for para in txt.split("\n") for w in (textwrap.wrap(para, WRAP) or [""])]
        items.append((tag, lines, fill, x))
    h_in = max(sum(TAG_IN + len(ls) * LINE_IN + PAD_IN + GAP_IN for _, ls, _, _ in items) + 0.45, 5.9)  # room for the side note under the belief plot
    fig = plt.figure(figsize=(WIDTH_IN, h_in), dpi=DPI)
    ax = fig.add_axes((0.0, 0.0, 0.62, 1.0))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, h_in)
    ax.axis("off")
    y = h_in - 0.12
    for tag, lines, fill, x in items:
        ax.text(x + 0.01, y, tag, fontsize=FS - 0.5, color="#555555", style="italic", va="top")
        y -= TAG_IN
        box_h = len(lines) * LINE_IN + PAD_IN
        ax.add_patch(FancyBboxPatch((x, y - box_h), 0.84, box_h, fc=fill, ec="none",
                                    boxstyle="round,pad=0,rounding_size=0.05", mutation_aspect=1))
        ax.text(x + 0.02, y - PAD_IN / 2, "\n".join(lines), fontsize=FS, va="top", linespacing=1.3)
        y -= box_h + GAP_IN
    end_text, end_col = cfg["end"]
    ax.text(0.16, y - 0.02, end_text, fontsize=FS + 0.3, weight="bold", color=end_col, va="top")

    top = 1 - 0.35 / h_in
    bx = fig.add_axes((0.70, top - 3.0 / h_in, 0.28, 2.7 / h_in))
    xs = [t["record"]["turn"] for t in turns]
    for term, (label, col) in cfg["terms"].items():
        ys = [dict(map(tuple, t["record"]["top5"])).get(term) for t in turns]
        pts = [(x, v) for x, v in zip(xs, ys, strict=True) if v is not None]
        bx.plot([p[0] for p in pts], [p[1] for p in pts], "-o", color=col, ms=3, lw=1.4, label=label)
    bx.axhline(TAU, ls="--", lw=0.9, color="black")
    bx.text(xs[0], TAU + 0.02, "τ", fontsize=8)
    bx.set_xlim(xs[0] - 0.4, xs[-1] + 0.4)
    bx.set_ylim(0, 0.85)
    bx.set_xticks(xs)
    bx.set_xlabel("Turn", fontsize=7.5)
    bx.set_ylabel("Belief after the turn", fontsize=7.5)
    bx.tick_params(labelsize=7)
    bx.spines[["top", "right"]].set_visible(False)
    bx.set_title("Belief over the taxonomy terms", fontsize=8, weight="bold", loc="left")
    bx.legend(fontsize=6.4, frameon=False, loc="upper left", bbox_to_anchor=(-0.05, -0.16))
    fig.text(0.70, top - 4.15 / h_in, textwrap.fill(cfg["note"] + " Points are shown while a term is "
             "among the 5 most likely.", 42), fontsize=6.6, va="top", color="#333333")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=DPI)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def main() -> None:
    for key, name in (("A", "figure_2_success"), ("B", "figure_3_failure")):
        im = panel(PANELS[key])
        out = OUT / name
        im.save(out.with_suffix(".png"), dpi=(DPI, DPI))
        im.save(out.with_suffix(".pdf"), resolution=DPI)
        print("wrote", out, im.size)


if __name__ == "__main__":
    main()
