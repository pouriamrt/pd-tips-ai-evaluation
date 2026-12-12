# stats.json keys

`P(x)` = proportion object `{"k": int, "n": int, "p": float|null, "ci": [lo, hi]|null}` (Wilson 95%).
Outcome names: `right` (primary), `acceptable`, `outside_set` (secondary), `not_covered` ("no tips").
Terms: `outside_set` = first tips outside the accepted set ("outside set"). The trajectory label `over_determination` ("over-determination") is a
belief-trace signature from the trajectory labeller, a different quantity; do not mix the two.
Inference unit: chats within a scenario share one opener. Pooled Wilson CIs and the CMH / permutation p
values (`comparisons`, `sensitivity`) therefore condition on these 7 openers; `scenario_level` is the
scenario-level view (7 curated development openers: 6 available scenarios + CAFE; 4 scenarios without openers
omitted; scenario = unit, n = 7).
Repeated fixed items: Study 1 (openers x runs), the safety gate (messages x runs), the memory bench
(checks x repeats) and C2/grid (scenarios x runs) are trials that repeat a fixed set; their Wilson
intervals describe run-to-run variation on this set, not uncertainty over new patients, messages or scenarios.
Acceptable-topic rule: `acceptable` is the bench's pre-specified ANY-HIT rule:
first tips pass when any of their terms is in the scenario's accepted set (or the chat ends in no tips and "none"
is accepted), so a mix of accepted and unaccepted terms passes. `outside_set` = first tips with NO accepted term.
Alternatives, reported alongside and not replacing them: `all_accepted` (every first-tips term accepted; same
not_covered rule) and `any_outside` (first tips with at least one term outside the accepted set).
Questions: `questions` = interaction rounds before first tips (the end turn's index, i.e. every system turn before
the chat ended in tips or no tips, acknowledgement-only `talk` turns included); `questions_only` = the same minus
the acknowledgement-only `talk` turns.
Arms: `off`, `typed` (plan4 `on-e0.2-weak-plain`), `taps` (plan4 `on_tap-e0.2-weak-plain`); 140 chats each.

- `study1.arms.<arm>`: `n`; `right`, `acceptable`, `outside_set`, `all_accepted`, `any_outside`, `not_covered`,
  `unended`, `blocked` (all P); `hidden_rank` {counts{rank: int}, first P(hidden term first, of the right-topic chats)}
  (rank = 1-based position of the hidden term in the first-tips term list);
  `questions` and `questions_only` {mean, sd, n_ended} over ended chats (end in tips/not_covered); `ratified` P (where defined);
  `trajectory` {n, counts{label: int}} (typed/taps only; every label listed, zeros included; empty for off). `study1.cells` maps arm to plan4 cell.
- `comparisons["<a>_vs_<b>.<outcome>"]` for pairs off_vs_typed, off_vs_taps, typed_vs_taps:
  `stratum` ("scenario"), `arm_a`, `arm_b`, `outcome`, `arms{arm: P}`, `or_mh` (arm a vs b; null if undefined),
  `or_mh_reason`, `ci` [lo, hi]|null, `p_cmh` (CMH, continuity correction)|null, `p_cmh_reason`,
  `p_exact` (stratified permutation p, 100,000 iters, seed 7), `p_exact_hits` (draws at least as extreme as
  observed; 0 means p_exact is the floor 1/100,001 and only "p < 1e-4" may be written), `p_fisher_pooled`,
  `p_homogeneity` (Breslow-Day on informative strata; null with `p_homogeneity_reason`), `degenerate` (no events, or all events, in both arms),
  `n_strata_informative`, `n_strata_total`, `strata[{stratum, k_a, n_a, k_b, n_b, informative}]`.
- `scenario_level["<a>_minus_<b>.<outcome>"]` for typed_minus_off, taps_minus_off, typed_minus_taps and outcomes
  right, acceptable, outside_set: `per_scenario{scenario: {k_a, n_a, k_b, n_b, p_a, p_b, diff}}` (diff = p_a - p_b),
  `n_scenarios`, `mean_diff`, `sd_diff`, `t_df`, `t_ci` [lo, hi] (t-based 95%), `sign_test` {n_pos, n_neg, n_ties, p}
  (exact two-sided, ties dropped), `bootstrap_ci` [lo, hi] (cluster bootstrap over scenarios, percentile 95%),
  `bootstrap_resamples` (10,000), `bootstrap_seed` (7, numpy default_rng).
- `scoring_agreement`: `ask_first` P (record-based vs citation-based first-tips terms agree, all ask-first chats of all
  sources), `ask_first_by_source.<source>` P, `off` P (agrees by construction; not evidence), `note`.
- `sensitivity`: `excluded` ["D3-B","D5-B"], `arms` (as `study1.arms`), `comparisons` (as `comparisons`).
- `per_scenario.<scenario>.<arm>`: n, right, acceptable, outside_set, not_covered, unended, blocked, questions, questions_only. D3-A is the called-out row.
- `polite_sweep.<cell>`: as per_scenario row plus `e_sim`, `polite`, `polite_yes_sum`; cells on-e0.0/0.2/0.4-weak-plain, on-e0.4-strong-plain.
- `realism`: `per_cell.<cell>`, `typed_total`, `taps_total`, `all_ask_first_total`, each `{heard_as_meant: P(sum heard_as_meant, sum meant), named_need: P(sum named_need, sum patient_messages)}`.
  `meant` counts typed replies only: the taps-arm heard_as_meant denominator
  excludes every tapped reply.
- `taps_coding`: `taps_cell` (plan4 on_tap-e0.2-weak-plain), `cells.<cell>` {`tapped` (tapped replies), `by_intent.<intent>` P,
  `by_reply.<reply class>` P, `crosstab.<intent>.<reply class>` int, `meant_reply.<intent>` (the class that matches the
  simulated intent), `recoded` P (read class differs from meant), `recoded_by_intent.<intent>` P}, `realism_heard_as_meant`
  {n (taps heard_as_meant denominator), tapped_excluded}, `note`. A partly or polite-weak intent tapped as a yes or pick is
  coded strong_yes: taps bundle a coding change with the input mode.
- `postfix["<source>/<cell>"]`: per_scenario-style row plus `scenarios` for fixes-final and final-b80942a;
  `postfix["ref:<source>/<cell>"]` is the plan4 row on the same cell restricted to the same scenarios (like-for-like).
- `release_paths`: `source` ("plan4"), `paths` (list of path names), `groups` {group: [paths]}, `arms.<typed|taps>`:
  `cell`, `n` (140), `released` (chats with first tips), `paths.<path>` P (share of the n chats; zeros emitted;
  `no_tips` = chats that ended with no tips), `groups.<group>` P, `crosstab.<path>` and `crosstab_groups.<group>`
  {n, `right`/`acceptable`/`outside_set` P within the path, `ratified_before_tips` P, `ratified_before_tips_term` P}, and
  over the released chats: `prior_strong` P ("prior strong ratification (any node level)": an earlier turn's strong
  yes/pick chose an offer node, domain, sub-domain or term, that contains a term of the first tips), `prior_strong_term`
  P (the chosen node is a TERM node, after taxonomy canonicalisation, equal to a term of the first tips),
  `strong_at_release` P (the release turn's reply was a strong yes/pick that released: gate 6a), `strong_before_or_at_release` P,
  `ratified_at_release` P ("gate field 6a at release (includes bare-yes releases)"). Groups: `ratified_at_tau` (gate_6a),
  `strong_ratified_below_tau` (named_yes_strong, pick_one_of_two, yes_to_both), `clear_opener`, `provisional`
  (named_yes_bare_weak, stops, fallback, other), `no_tips`. Margins equal the Study 1 counts (asserted).
  `release_turn.{all, by_group.<group>, by_path.<path>}` over released chats: {n, `strong_at_release_term` P (the release
  turn's own reply is a strong yes/pick of a TERM node equal to a first-tips term), `strong_at_release_node_level` P (the
  chosen node holds a first-tips term at any level), `term_up_to_release` P (prior term OR at-release term),
  `node_level_up_to_release` P}; `scenario_paths.<scenario>` {n (chats), `paths.<path>` count}.
  `arms.<arm>.intent_at_release`: `counts.<path>.<intent>` {n, right, outside_set} (released chats; intent of the user message whose
  reply released the tips) and `by_intent.<intent>` {n, right/acceptable/outside_set P}. `arms.<arm>.recode_bound` {n_chats, both_picks
  (turns with picked both), chats_with_both_pick, gate_6b_tip_releases, chats_with_gate_6b_release, recoded_equals_current}.
  `d3a.<arm>.<level>/<entry>` {n, right/acceptable/outside_set P, paths {path: count}} for scenario D3-A released chats (level = node level
  of the offer answered at release, entry = typed|tapped).
- `safety_gate`: `latest_run`, `languages.<en|fr>` {false_alarms P, leaks P, pass_items, block_items, runs}, `trend[{run, language, ...}]`.
  `safety_gate.messages` (from safety_gate_messages.csv): `latest_run`, `final_messages`, `class_changed`, and `latest|pooled.<en|fr|all>`
  {must_block, must_pass (messages), `leaked_any` P over must-block messages, `falsely_blocked_any` P over must-pass messages,
  `agree_all_repeats` P (same outcome in all repeats; pooled: all repeats of all runs), `agree_must_block`, `agree_must_pass`; pooled adds `n_runs`}.
  pooled = every run restricted to the final item set, a message counted once.
- `comorbidity[]`: stored rows; `removed_tip_ids` is a list.
- `memory`: `unit` (check runs), `design` {repeats, checks_per_repeat, check_runs, code_checks_per_repeat,
  judge_checks_per_repeat, label}, `workbook_sha256_snapshot` (today's workbook).
  `memory.runs.<run>`: memory_read, `meta` {started_utc, git_sha, xlsx_sha256, workbook_matches_snapshot}, `design`,
  `by_scorer.<code|judge>` P, `total` P, `by_check_type.<type>` P (all P over check runs).
  `memory.on_vs_off`: on_run, off_run, `code|judge|total` {on P, off P, diff (p_on - p_off)}, note.
- `c2.ablation[]`, `c2.stress[]`: table, e_sim, runs, seed, total, `hidden`/`acceptable`/`not_covered`/`unended`/`outside_set` P (n = total),
  mean_questions, wrong_offers_one/two, polite_yes_one/two, talk, `deterministic` (e_sim 0: the patient never gives a
  polite yes, so all runs of a scenario are identical; report "deterministic" in place of the CI); stress rows add
  `stress_hidden{scenario-stress: topic}`. The naive_yes, oracle and first_draft one-reading tables are reply-likelihood
  weights (unnormalised; only ratios within a reply class matter to the normalised belief update), not distributions.
- `c2.belief[]`: stored rows (reading, table, reply, k, b_W, b_V, mass_WV; null where blank).
- `grid[]`: tau, n_max, total, `hidden`/`acceptable`/`not_covered`/`unended` P, mean_questions, questions_dist{n: count}.
- `meta`: `input_sha256{file: hex}` (the CSVs, safety_memory_meta.json, c2_meta.json, release_paths_meta.json), `generated_utc`,
  `permutation_iterations`, `permutation_seed`, `wilson_alpha`, `bootstrap_resamples`, `bootstrap_seed`,
  `c2_seed`, `c2_runs_per_cell` (from c2_meta.json, checked against every C2 row).
