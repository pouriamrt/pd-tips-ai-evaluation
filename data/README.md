# Data guide

All chats are simulated. Code chose what the simulated patient meant at each turn, and a language model worded it.
The assistant's questions, replies and tips were also written by a language model (`gpt-5.4-mini`).

## Chats (`chats/`)

One file per configuration, one chat per line. The folder is the run, and it matches the `source` column of the tables.

| Folder | Run | Chats |
|---|---|---|
| `plan4` | Main benchmark of 10 Nov 2026 and the polite-yes sweep | 630 |
| `fixes-final` | Small rerun on a later system version | 80 |
| `final-b80942a` | Small rerun on a later system version | 60 |

The file name gives the configuration, and it matches the `cell` column:

| Part | Values |
|---|---|
| Arm | `off`: answer at once. `on`: ask first, typed replies. `on_tap`: ask first, tapped replies |
| `e0.0`, `e0.2`, `e0.4` | Simulated rate of polite yeses, where the patient says yes to a wrong reading |
| `weak`, `strong` | Whether that polite yes is worded weakly or strongly |
| `plain` | Writing style of the simulated patient |

The paper's main comparison uses `off-e0.2-weak-plain`, `on-e0.2-weak-plain` and `on_tap-e0.2-weak-plain` in `plan4`.

### Fields of a chat

| Field | Meaning |
|---|---|
| `scenario`, `run` | Opening message (see `openers.yaml`) and repeat number |
| `arm`, `e_sim`, `polite`, `style` | Configuration, as in the file name |
| `turns` | The turns, in order |
| `turns[].user` | The simulated patient's message |
| `turns[].intent`, `which` | What code decided the patient meant, and which option of a pair (1 or 2) |
| `turns[].tapped` | The button tapped, or null for a typed reply |
| `turns[].content`, `choices` | The assistant's reply, and the buttons it offered |
| `turns[].citations` | The care tips cited, with their source links |
| `turns[].record` | The dialogue policy's log of the turn (empty when the answer-at-once planner replied) |

### Main fields of the turn log

| Field | Meaning |
|---|---|
| `reply`, `picked` | Class given to the patient's reply (`strong_yes`, `weak_yes`, `correction`), and the option picked |
| `act`, `readings` | What the assistant did, and the topic nodes it offered |
| `top5`, `none` | Belief after the turn: the 5 most likely topics, and "no topic fits" |
| `before`, `none_before` | The same before the turn |
| `gate`, `stop` | The rule that released tips, or the reason that asking stopped |
| `tips_terms` | Topics of the tips given |
| `params` | Parameter values in force |

## Opening messages (`openers.yaml`)

Each of the 7 messages has a hidden topic, which is the need the simulated patient has in mind, and a set of accepted
topics. The developers proposed both. No clinician has confirmed them.

## Tables (`tables/`)

| File | One row per |
|---|---|
| `study1_chats.csv` | Chat, with its scored outcomes |
| `release_paths.csv` | Ask-first chat, with the rule that released its first tips |
| `opening_belief.csv` | Ask-first chat, with the most likely topic before any question |
| `typed_replies.csv`, `tapped_replies.csv` | Simulated intent and class given to the reply, with counts |
| `c2_ablation.csv`, `c2_stress.csv`, `c2_belief.csv` | Cell of the rule-based acquiescence analyses |
| `grid_current.csv` | Setting of the certainty threshold and the question limit |
| `safety_gate_runs.csv` | Safety-gate run and language |
| `safety_gate_messages.csv` | Test message in a safety-gate run |
| `comorbidity_coverage.csv` | Condition, with the tips its rules remove or mark with a warning |
| `returning_checks.csv` | Check of the returning-user memory benchmark |

`figure_2_chat.json` and `figure_3_chat.json` hold the two chats drawn in those figures. The `*_meta.json` files hold
checksums of the inputs, run settings and rule definitions.

The developers wrote the safety-gate messages. Some of them mention self-harm or emergencies, because the gate must
catch such messages.

### Main columns of `study1_chats.csv`

| Column | Meaning |
|---|---|
| `end` | How the chat ended: `tips`, `not_covered`, `unended` (turn limit) or `blocked` (safety gate) |
| `first_terms` | Topics of the first tips |
| `right` | The hidden topic is among them |
| `acceptable` | At least one of them is accepted, or the chat ended `not_covered` where that is accepted |
| `outside_set` | First tips were given and none of their topics is accepted |
| `all_accepted`, `any_outside` | Every topic is accepted; at least one is not |
| `questions` | Assistant turns before the ending turn |
| `questions_only` | The same, without turns that only acknowledged the message |

[`../results/stats_keys.md`](../results/stats_keys.md) describes every key of `results/stats.json`. The table numbers in
`results/tables.md` are those of the analysis, not those of the paper.
