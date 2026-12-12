# PD-TIPS.AI evaluation: simulated chats and analysis code

[![check](https://github.com/pouriamrt/pd-tips-ai-evaluation/actions/workflows/check.yml/badge.svg)](https://github.com/pouriamrt/pd-tips-ai-evaluation/actions/workflows/check.yml)

PD-TIPS.AI is a self-care assistant for people with Parkinson disease. Before it gives care tips, it offers its
reading of the concern and waits for the person to confirm or correct it. This repository holds the stored simulated
chats from its evaluation and the code that turns them into the numbers and figures of the paper
"An Interlocutory Logic–Informed Large Language Model Assistant for Parkinson Disease Self-Care: Development and
Simulation-Based Evaluation Study" (in preparation).

> [!IMPORTANT]
> Every chat here is simulated. No patient took part, and no clinician rated the replies or checked the tips for harm.
> Do not use this material as medical advice.

## Main result

Each configuration ran 140 chats: 7 opening messages, 20 runs each. The outcome is the topic of the first care tips.

| Configuration | First tips on the hidden topic | First tips outside the accepted set |
|---|---|---|
| Answer at once | 50/140 | 38/140 |
| Ask first, typed replies | 84/140 | 3/140 |
| Ask first, tapped replies | 83/140 | 1/140 |

With the opening message as the unit of analysis (n = 7), the difference in hidden-topic hits is not statistically
detectable. The simulated patient also corrects any offer that holds no accepted topic, which largely explains the low
counts in the last column.

![Share of chats whose first tips named the hidden topic, and share outside the accepted set, by scenario](figures/figure_4_by_scenario.png)

## Reproduce the numbers

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.14 and the locked packages. No API key is needed,
because the code reads stored runs and calls no model.

```bash
git clone https://github.com/pouriamrt/pd-tips-ai-evaluation.git
cd pd-tips-ai-evaluation
uv sync
uv run python analysis/check_chats.py       # raw chats against the scored table
uv run python analysis/run_stats.py         # results/stats.json and results/tables.md
uv run python analysis/figures.py           # Figures 4, 5 and S1
uv run python analysis/figures_dialogue.py  # Figures 2 and 3
uv run pytest
```

The tests regenerate the results and compare them with the committed files.

## What is in the repository

| Path | Content |
|---|---|
| `data/chats/` | 770 simulated chats, one JSON object per line |
| `data/openers.yaml` | The 7 opening messages with their hidden topics and accepted sets |
| `data/tables/` | Scored tables and summary files that the statistics read |
| `analysis/` | Statistics, tables and figures |
| `results/` | Generated numbers (`stats.json`) and tables (`tables.md`) |
| `figures/` | Figures 2 to 5 and S1 of the paper |
| `tests/` | Checks of the statistics, the figures and the raw chats |

[`data/README.md`](data/README.md) explains the file names, the fields and the codes.

## Limits

- The developers proposed the hidden topics and accepted sets. No clinician has confirmed them.
- The 7 opening messages were also used during development, so there is no held-out set.
- The simulated patient answers truthfully from the same accepted sets that score the outcome, which favors asking first.
- The source code of PD-TIPS.AI and its care-tip database are not included. You can recompute every statistic here, but
  you cannot generate new chats or repeat the rule-based simulations, whose stored counts are in `data/tables/`.
- The chats contain care tips as the assistant worded them. They cite 100 of the 531 tips in the database, by
  identifier and source link.

## Cite and reuse

Use the "Cite this repository" button, which reads [`CITATION.cff`](CITATION.cff). The code is under the
[MIT License](LICENSE). The data, results and figures are under [CC BY 4.0](data/LICENSE.md).

## Funding

Canadian Institutes of Health Research, Project Grant, application number 524372.
