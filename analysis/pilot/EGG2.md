# Two more lists get a trained pilot: a tournament combo Forest and 茄子's 秘術巫師 (registered 2026-12-08 ~08:00Z, before any game)

Salem, 2026-12-08 02:29 and 02:30 America/New_York (07:29Z, 07:30Z), in the learning-plan thread, after the
frozen-pool result of the first two pilots (EGG.md; the pool run is the host's LD-123, LD-124) and my proposal to
train 精灵 next with the inputs unchanged: 「好的，那就练一遍精灵——同时也练一遍法师，卡组就用glory刚夺冠的妖精和茄子
那个土法」, then 「接下来你做训练相关的我都默认批准——我去睡觉了」. 法师 is 巫师; 土法 is the 秘術巫師 list 茄子 posted.

| hero | list | run name | seed bank (analysis/ladder/SEEDS.md, not ladder seeds) |
|---|---|---|---|
| glory/FOREST-1 (精灵) | combo Forest, 「ダストデイズエルフ」, Japan Wildcard Qualifier 2026 Tokyo, 2026-12-06, 1st | pilot-gloryforest-bot-g1 | 97520000-97579999 |
| egg/RUNE-1 (巫师) | 「秘術巫師」, posted 2026-12-04, CR 2106 | pilot-eggrune-bot-g1 | 97580000-97639999 |

- **Lists.**
  - glory/FOREST-1: glory (MURASH GAMING) won the Shadowverse Japan Wildcard Qualifier 2026 Tokyo on 2026-12-06
    (two decks, best of three) with this list and a fusion Portal list; his post
    x.com/glory__2020/status/2129537899641307156 shows both deck screenshots. The deck code was taken from the
    tournament's list comparison at svlabo.jp/blog-entry-2062.html and checked card by card against the screenshot
    in his post: 15 different cards, every count, the mana curve 12 / 13 / 6 / 5 / 0 / 1 / 3 / 0, and 35 followers,
    2 spells, 3 amulets all agree.
  - egg/RUNE-1: read on 2026-12-06 with the other X lists (x.com/egg_plant_ice/status/2128837725864530117); one
    count was hidden by the mouse pointer and follows from the totals (歌剧助手 x2).
  - `decks.validate` returns no error and `decks.unimplemented` is empty for both, on the rules below.
- **A tournament list in training (P-05).** P-05 keeps professional lists out of search and training.
  glory/FOREST-1 is a professional's tournament list; it enters self-play and training here because Salem named it
  in the words above, for this list only. A12 stands: no net of this line enters a player's workspace, the bot, the
  trainer page or the ladder without his word.
- **Fields.** `analysis/pilot/fields/bot-frozen7-glory-forest.txt` and `bot-frozen7-egg-rune.txt`: bot-frozen7 with
  the list in place of the bot's deck of that class; the opponents are the six bot decks of the other classes.
- **Recipe: unchanged** (EGG.md, PC-PILOTS.md, PRIOR-HAVEN.md). `analysis/process/pilot_chain_win.py gloryforest W`
  and `... eggrune W`: g1, g2, g3, then the move prior from g2/g3, each step gated on 300 pairs of its own deals
  against mcts:100+plan with an equal-CPU rerun when the in-gate ratio is over 1.08. Seeds inside each bank as the
  drivers lay them out: self-play base, +3000, +5000; holdout +1000; gates +2000, +4000, +6000; time matches +2900,
  +4900, +6900, +9800. No change to the value net's inputs (Salem 2026-12-06: the input changes stay out for now),
  its size or the search.
- **The two fits run on the graphics card** (`PILOT_FAST=torch`, analysis/scaling/fastgrads.py; checked on
  2026-12-07 against the numpy fits of 龙族 g2 and its prior: gradients equal to 1e-12, the retrained nets equal to
  3e-08). Self-play and gates are as before. No whole chain has run this way yet; a fit that fails on the card is
  rerun without the switch and the record says so.
- **Rules.** The branch after S48 (R-16, R-17): rules hash a225e7a0d389c7fb, ladder environment order-2026-12-07b.
  glory/FOREST-1 runs three 大游戏世界 and none of the sources of 好奇的老鼠 that R-16 and R-17 concern.
- **Machine.** Salem's PC, the clone outside the ladder directory, two chains at 11 workers each, below-normal
  priority, BLAS on one thread.

## What is reported, and three changes from EGG.md's reporting

The frozen-pool run of the first two pilots (2026-12-07) showed: the value net's gain holds under ladder conditions
(皇家护卫 g3 alone +96 CR over the same list on the default play, at 1.07 times its CPU); the move prior's extra
gain was not at equal CPU on the efficiency cores (1.28 and 1.31 times) and showed mostly against the training
field's own opponents; and a control arm that is too weak falls out of a pool cut to its stronger half.

1. **The main arm is g3 alone** at its equal-CPU N. The prior is trained and gated as before and reported as a side
   arm.
2. **N for the pool is set on the efficiency cores.** After the chain, one time match per arm with the process
   affinity 0x3FC3FC and 15 workers (`herogate --time 24`, seeds bank +12000 for g3 alone and +12100 for g3 + prior);
   outside 0.97-1.03, N = round(N / ratio), once. These N go to the host for the pool run; the all-core N stay the
   ones of the gates below.
3. **The pool run uses the whole frozen pool** (the host's step, registered by the host before it runs).

## Unseen opponents (after the chain, before the pool)

As EGG-UNSEEN.md: `analysis/pilot/fields/unseen/glory-FOREST-1.txt` and `egg-RUNE-1.txt` (the bot's 12 lists outside
the frozen seven, mcts:100+plan); two arms of 300 pairs each on the same deals, 25 pairs an opponent, with one
equal-CPU rerun when the in-gate ratio is over 1.08: g3 alone, and g3 + prior, each at its equal-CPU N of the
training field. Seeds bank +20000 to +20299. 22 workers, one deck after the other. For glory/FOREST-1 the 12 include
bot/T3-FOREST-2, the bot's own combo Forest, a near mirror.

## Predictions (before any game)

Precedents at equal CPU on the training field. November, seven bot heroes: g1 −11.2 to +0.7, the final arm +9.2 to
+28.3 (巫师 +28.3, its baseline 27%). December, the two X lists: g3 alone +17.7 (皇家护卫, baseline 58%) and +26.7
(龙族, baseline 23%); the prior over g3 +4.5 and +10.2 on the training field, −1.2 and +3.0 on the unseen 12. A
smoke run of 12 games a deck on a throwaway seed (not counted) had the default play win 1 and 3.

- (G1) g1 at equal CPU is at most +5 for both: 0.75.
- (G2) g3 alone at equal CPU on the training field: 精灵 at least +5: 0.75, at least +15: 0.45; 巫师 at least +5:
  0.85, at least +15: 0.6.
- (G3) The baseline's own score on g1's deals: 精灵 at most 35%: 0.65; 巫师 at most 40%: 0.6.
- (G4) 巫师's g3 gain is larger than 精灵's: 0.6.
- (G5) The prior over g3 is at least 0 on the training field for both: 0.75; on the unseen 12 it is at least +3 for
  精灵: 0.25, for 巫师: 0.25.
- (G6) Unseen 12, g3 alone at equal CPU, at least +10: 精灵 0.5, 巫师 0.6.

## What the 精灵 result decides

The value net does not see the number of cards played this turn or whether the hero has evolved this turn, and
combo Forest is the deck that leans on both. Registered before any game:

- g3 alone at equal CPU on the training field **at least +15**: the blind spots do not stop this recipe from
  learning the deck. No input change is proposed now.
- **at most +5**: propose the plan's step 2 in its cheapest form (the combo count and evolved-this-turn as global
  inputs) with a retrain of this deck as the comparison. It is a proposal to Salem, not a change.
- **between**: read the unseen-12 number and the baseline's level before proposing anything.

Nothing is installed in the bot, the trainer page or the ladder without Salem's word.
