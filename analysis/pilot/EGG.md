# Two ladder lists from X get a trained pilot, on the rules after the order fix (registered 2026-12-07 ~03:25Z, before any game)

Salem, 2026-12-06 evening (America/New_York; 2026-12-07 02:54-03:03Z), in the learning-plan thread, after reading
「基于当前模拟器的学习方案」: go by the plan, with one change: train 皇家护卫 and 梦魇 first, on the lists 茄子 posted
on X, "so that we can reproduce". 茄子 posted four lists (精灵, 皇家护卫, 龙族, 巫师) and no 梦魇 list; asked which
deck takes its place, Salem picked 茄子's 龙族. His other words that evening: the settlement-order fix goes in
(「结算要修」); who owns this line is not decided now (「线先不选」, so A12 stands: nothing here enters a player's
workspace); the input-encoding changes stay out for now; the PC runs on all cores.

| hero | list | run name | seed bank (analysis/ladder/SEEDS.md, not ladder seeds) |
|---|---|---|---|
| egg/SWORD-1 (皇家护卫) | 「偵探皇」, posted 2026-12-03, CR 2035 | pilot-eggsword-bot-g1 | 97300000-97359999 |
| egg/DRAGON-1 (龙族) | 「海洋跳費龍」, posted 2026-12-04, CR 2091 | pilot-eggdragon-bot-g1 | 97360000-97419999 |

- **Lists.** Read from the deck screenshots in the two posts (x.com/egg_plant_ice/status/2128367092806414632 and
  .../2128752086745858450), card by card at twice the size; each card matched to the simulator's pool by cost, stats,
  type and name. The mana curve and the follower / spell / amulet counts printed on each screenshot agree with the
  transcription. In the 龙族 list one count was hidden by the mouse pointer and follows from the totals
  (金银绚烂·璐米欧儿&雅尔贞特 x3, from "8+ cost: 12" and "followers: 30"); in the 皇家护卫 list three names were
  too small to read and were matched by cost, stats and art. `decks.validate` returns no error and
  `decks.unimplemented` is empty for both. These are public ladder lists, not tournament lists (P-05 concerns the
  latter); they enter self-play and training by Salem's word above.
- **Fields.** `analysis/pilot/fields/bot-frozen7-egg-sword.txt` and `bot-frozen7-egg-dragon.txt`: bot-frozen7 with the
  list in place of the bot's deck of that class; the opponents are the six bot decks of the other classes, as for
  every pilot of November.
- **Recipe: unchanged** (PC-PILOTS.md, PRIOR-HAVEN.md). `analysis/process/pilot_chain_win.py eggsword W` and
  `... eggdragon W`: g1 (10 x 1000 self-play, mcts:100+plan both sides; holdout 2 x 1000), g2 and g3 (the hero
  self-plays with the previous net at its gate N; the net is fresh on all generations), then the move prior from
  g2/g3 (`--tau 0.5 --ftz --epochs 35`, `+puct=<prior>:2:1`). Each step is gated on 300 pairs of its own confirmation
  deals against mcts:100+plan, with an equal-CPU rerun when the in-gate ratio is over 1.08. Seeds inside each bank as
  the drivers lay them out: self-play base, +3000, +5000; holdout +1000; gates +2000, +4000, +6000; time matches
  +2900, +4900, +6900, +9800. No change to the value net's inputs, its size or the search.
- **Rules.** The branch after the settlement-order fix (Salem's ruling of 2026-12-01; rules hash
  9d8cfc2f12731c1c, ladder environment order-2026-12-07). Every net records its provenance; the nets of November
  were trained before the balance changes of 2026-11-26 and before this fix, and are not used here.
- **Machine.** Salem's PC (Core Ultra 9 285K, 24 cores), a separate clone outside the ladder directory, two chains at
  11 workers each, below-normal priority, BLAS on one thread. X and the baseline play in the same pool, so the CPU
  ratio stays paired while the two chains share the machine.
- **What this measures and what it does not.** The gate is the training field: the six bot decks at mcts:100+plan.
  In November the gain against 12 unseen decks was much smaller than against the training field for four of five
  heroes (+1.5 to +7.0 against +9.2 to +17.7). A result here is "the recipe still works on the current rules and on a
  tuned list", not "the pilot is strong". The check against unseen opponents (the period-5 frozen pool) is a
  separate step, registered before it runs.

## Predictions (before any game)

Precedents at equal CPU on the training field (seven bot heroes, October-November): g1 −11.2 to +0.7; g3 +4.5 to
+17.0 for the four PC heroes; the final arm (init + prior) +9.2 (皇家护卫) to +28.3 (巫师), 龙族 +22.0; the prior
over its init +3.0 to +15.

- (E1) g1 at equal CPU is at most +5 for both decks: 0.8.
- (E2) g3 at equal CPU is at least +5 over the hand-set evaluation: 皇家护卫 0.45, 龙族 0.75.
- (E3) The final arm (init + prior) at equal CPU on g3's deals: 皇家护卫 at least +5: 0.65; 龙族 at least +10: 0.7.
- (E4) 龙族's final gain is larger than 皇家护卫's: 0.7. (A ramp deck pays for its early turns late, which the
  hand-set evaluation of one turn does not see; 皇家护卫 had the smallest gain of the seven.)
- (E5) The prior over its init is at least 0 for both: 0.75.
- (E6) The baseline's own score on g1's deals (mcts:100+plan with the list against the six bot decks): 皇家护卫 at
  least 67.5% and 龙族 at least 38.5%, the bot lists' baselines of November (other rules, other deals, so only a
  rough comparison): 0.55 and 0.8.

If the final arm is under +5 for both decks, the recipe did not carry over to tuned lists on the current rules, and
the input changes of the plan's step 2 come before any further deck. Nothing is installed in the bot, the trainer
page or the ladder without Salem's word.
