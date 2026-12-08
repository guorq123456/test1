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

## The chain's result, and two more generations for 精灵 (registered 2026-12-08 ~10:25Z, before any game of g4)

Salem's PC, 2026-12-08 07:47:54Z to 09:55:07Z, two chains at 11 workers each, all eight fits on the graphics card
(no fit fell back), no stop, no restart. The record is with the learning-plan thread; the headline rows, each at
the equal-CPU N of its gate (one rerun, as the drivers do):

| | g1 | g2 | g3 alone | g3 + prior | prior over g3 | g3 over g2, same deals |
|---|---|---|---|---|---|---|
| glory/FOREST-1, training field | −3.8 ± 4.3 | +4.3 ± 4.8 | **+14.8 ± 4.7** (48.2% / 33.3%, N 55) | +19.3 ± 4.7 (N 38) | +4.5 ± 4.2 | **+11.0 ± 4.4** |
| egg/RUNE-1, training field | +3.2 ± 4.7 | +14.5 ± 4.4 | **+21.2 ± 4.8** (51.7% / 30.5%, N 57) | +27.3 ± 4.9 (N 39) | +6.2 ± 4.9 | +0.2 ± 4.9 |
| glory/FOREST-1, unseen 12 | | | **+4.5 ± 4.4** (53.7% / 49.2%, N 50) | +6.0 ± 4.7 (N 33) | +1.5 ± 4.7 | |
| egg/RUNE-1, unseen 12 | | | **+18.3 ± 4.7** (70.7% / 52.3%, N 53) | +26.0 ± 4.6 (N 35) | +7.7 ± 4.2 | |

- Efficiency cores (affinity 0x3FC3FC, 15 workers, `--time 24`): ratios 1.078, 1.171 (精灵 g3 alone, + prior) and
  1.199, 1.152 (巫师); N for a pool run 51, 32 and 48, 34.
- Predictions: G1 held. G2: at least +5 held for both; at least +15 held for 巫师, not for 精灵 (+14.8). G3: 巫师
  held (29.8%), 精灵 did not (35.7%). G4 held. G5: at least 0 on the training field held for both; on the unseen 12
  the prior was +1.5 (精灵, under +3 as expected) and +7.7 (巫师, the 0.25 side happened). G6: 巫师 held, 精灵 did
  not.
- **What the 精灵 result decides:** +14.8 is between the two lines, so the unseen-12 number and the baseline's level
  are read first: +4.5 ± 4.4 against a baseline of 49.2%. Most of the training-field gain did not carry.
- Two things that are not as written above. (1) The chains ran at normal priority: the drivers call
  `SetPriorityClass(GetCurrentProcess(), 0x4000)` through ctypes without declaring the handle's type, the 64-bit
  pseudo-handle is truncated and the call fails (error 6); the same holds for every earlier PC run of these drivers.
  Search is by simulation count, so no game changes; the gates' CPU ratios were taken with both chains running at
  the same priority. (2) After its one rerun, six of the eight training-field rows above still have an in-gate
  ratio over 1.08: g3 alone and g3 + prior of both decks (1.108, 1.109, 1.096, 1.135) and 巫师's g1 and g2 (1.111,
  1.098); the unseen rows are at 1.042 to 1.065.

**Extension, 精灵 only.** On the same deals g3 is +11.0 ± 4.4 over g2, so this deck's curve had not flattened at
g3 (巫师's had: +0.2 ± 4.9; the two December pilots before it gained 5 to 6 points from g2 to g3). Before anything
is proposed about the inputs, the cheapest question is whether more of the same recipe closes the gap:
`pilot_next_win.py gloryforest 4 22`, `... 5 22`, then `pilot_prior_win.py gloryforest 22 4 5` (the drivers'
layout: self-play +7000 and +9000, gates +8000 and +10000, time matches +8900, +10900, +11900), alone on the PC at
22 workers, launched below normal priority from the launcher. Then the unseen 12 on the same deals as above
(97540000) for g5 alone and g5 + its prior at their equal-CPU N, and the efficiency-core time matches at seeds
+12030 (g5 alone) and +12130 (g5 + prior). 巫师 is not extended. This is inside Salem's standing approval for
training steps of this line (S49); nothing is installed anywhere.

- (X1) g4 over g3 on g4's deals is at least 0: 0.75; at least +5: 0.4. g5 over g4 on g5's deals is at least +5: 0.25.
- (X2) g5 alone at equal CPU on the training field is at least +15: 0.75; at least +20: 0.45.
- (X3) Unseen 12, g5 alone at equal CPU: at least +10: 0.35; at least as good as g3 alone on the same deals: 0.65.
- **What it decides.** Unseen 12, g5 alone, **at least +10**: more generations are this deck's remedy; no input
  change is proposed and g5 is the arm for the pool. **At most +5**: more of the same recipe does not carry to
  decks it has not met; the proposal to Salem is then the plan's step 2 in its cheapest form (combo count and
  evolved-this-turn as inputs, this deck retrained as the comparison), and the pool arm is g5 if it is at least as
  good as g3 on the unseen deals, else g3. **Between**: both numbers are reported and the same rule picks the pool
  arm.

## The extension's result (Salem's PC, 2026-12-08 10:35:19Z to 12:02:28Z)

Alone on the PC at 22 workers, below normal priority (read back), all three fits on the graphics card, no stop.

| glory/FOREST-1 | g3 alone | g4 alone | g5 alone | prior (2,3) on g3 | prior (4,5) on g4 |
|---|---|---|---|---|---|
| training field, own deals, equal-CPU row | +14.8 ± 4.7 (N 55, 1.108) | +15.2 ± 4.7 (N 54, 1.078) | +15.0 ± 4.7 (N 56, 1.085) | +19.3 ± 4.7 (N 38, 1.109) | +24.2 ± 4.4 (N 37, **1.176**) |
| unseen 12, the same 300 deals | +4.5 ± 4.4 (N 50) | +6.0 ± 4.5 (N 50) | **+9.5 ± 4.8** (N 50, 58.7% / 49.2%) | +6.0 ± 4.7 (N 33) | +13.7 ± 4.4 (N 32, 1.083) |

- Same deals, training field: g4 over g3 −3.2 ± 4.5 (g3 on g4's deals is +18.3 ± 4.5); g5 over g4 −1.2 ± 4.7, so the
  prior's init is g4 and the prior arm is g4 + prior (4,5); the prior over g4 +8.0 ± 4.7. Because the init is g4,
  g4 alone was also played on the unseen deals.
- Same deals, unseen 12: g5 over g3 +5.0 ± 4.7; prior (4,5) arm over g5 alone +4.2 ± 4.4; prior (4,5) arm over the
  prior (2,3) arm +7.7 ± 4.5.
- Efficiency cores: ratios 1.120 (g5 alone, N 56) and 1.212 (g4 + prior, N 37); N for a pool run 50 and 31.
- Predictions. X1: g4 over g3 at least 0 did not hold (−3.2); at least +5 did not; g5 over g4 at least +5 did not
  (as expected). X2: at least +15 held at the line (+15.0), at least +20 did not. X3: at least +10 did not (+9.5);
  at least as good as g3 on the same deals held (+5.0 ± 4.7).
- The reason given for the extension was wrong: the curve had flattened at g3. On the training field two more
  generations added nothing; on the unseen 12 the value net alone gained 5 points with an interval that touches 0,
  and the prior fitted from the later generations gained more.
- **What it decides:** +9.5 is between the two lines, so both numbers stand as reported and no input change is
  proposed on this result. The pool arm is g5 alone (at least as good as g3 on the unseen deals), with g4 + prior
  (4,5) as the side arm.
- Not as written: after its one rerun the prior's training-field row is still at 1.176, g5's at 1.085, and the
  prior's unseen row at 1.083.

## The whole-pool run, and two more generations for 巫师 (registered 2026-12-08 ~15:20Z, before any game of its g4)

The host's run (LD-126, LD-127): period 5's frozen pool, all 78 members, ladder conditions, Salem's PC on the
efficiency cores, 5 repeats of 1200 games an arm, nothing void and no repeat at a bound. Relative CR is against the
pool's frozen mean (1515); the difference is against the same list on the default play (Welch, 95%).

| arm | N | relative CR | over the default play | CPU ratio |
|---|---|---|---|---|
| glory/FOREST-1, default | 100 | −218 (−226 to −210) | | |
| glory/FOREST-1, g3 alone | 51 | −151 (−178 to −123) | +67 (+40 to +95) | 1.07 |
| glory/FOREST-1, g5 alone | 50 | −102 (−124 to −80) | **+116 (+94 to +138)** | 1.09 |
| glory/FOREST-1, g4 + prior (4,5) | 31 | −35 (−51 to −19) | +183 (+167 to +199) | **1.28** |
| egg/RUNE-1, default | 100 | −169 (−197 to −140) | | |
| egg/RUNE-1, g3 alone | 48 | −77 (−95 to −59) | **+91 (+62 to +120)** | 1.08 |
| egg/RUNE-1, g3 + prior | 34 | +30 (−1 to +61) | +199 (+164 to +234) | **1.33** |

- The value net alone, at 1.07 to 1.09 times the default play's CPU, is worth about 100 CR for both lists against
  opponents that are 93% to 96% players' own strategies.
- 精灵's two more generations, which showed nothing on the training field, are worth about 49 CR in the pool (Welch
  on the five repeats each: +19 to +78), in line with the unseen 12 (+5.0 ± 4.7).
- The prior arms are not at equal CPU (1.28, 1.33) although their N was set on the efficiency cores: the time match
  on the training field does not carry to ladder conditions for them. Their differences are not equal-CPU numbers.
- 精灵 is not behind 巫师 in the pool, so nothing here asks for the input change.

**Extension, 巫师.** The reason 巫师 was not extended was that its curve had flattened on the training field
(g3 over g2 +0.2 ± 4.9). 精灵 shows that a flat training field does not mean no gain where it counts: g4 and g5
added nothing there and about 49 CR in the pool. So the same extension for 巫师, to see whether five generations
should be the recipe's length: `pilot_next_win.py eggrune 4 22`, `... 5 22`, `pilot_prior_win.py eggrune 22 4 5`
(self-play 97587000 and 97589000, gates 97588000 and 97590000, time matches +8900, +10900, +11900), alone on the PC
at 22 workers, below normal priority. Then the unseen 12 on the deals already played (97600000) for g5 alone and the
prior (4,5) arm on its init net, each at its equal-CPU N with one rerun over 1.08 (and g4 alone when the init is g4),
and the efficiency-core time matches at 97592030 (g5 alone) and 97592130 (the prior arm). The pool arms are the
host's step, registered by the host. Inside Salem's standing approval for training steps of this line (S49).

- (Y1) Training field: g4 over g3 on g4's deals is at least +5: 0.15; g5 alone at equal CPU is at least +20: 0.55.
- (Y2) Unseen 12, same deals: g5 alone is at least as good as g3 alone: 0.7; at least +5 better: 0.35.
- (Y3) Unseen 12, same deals: the prior (4,5) arm is at least as good as the prior (2,3) arm: 0.65.
- (Y4) Pool (the host's run): g5 alone over g3 alone is at least +25 CR: 0.5.
- **What it decides.** g5 at least as good as g3 on the unseen deals and at least +25 CR in the pool, as for 精灵:
  the next lists are trained for five generations. Not better on either: three generations stay the default and
  精灵 is read as that deck's own case. One of the two: reported as mixed, no change to the default.

**Extension, 巫师: result** (Salem's PC, 2026-12-08 15:27Z to 17:15Z, 22 workers at below-normal priority, no error,
no restart, the three fits on the GPU; the driver's summary is in `C:\claude\learn\egg2-run-summary.md`).

| arm | N | pilot | default | paired (95%) | CPU ratio |
|---|---|---|---|---|---|
| training field, g4 alone | 55 | 47.2% | 29.3% | +17.8 ± 4.8 | 1.065 |
| training field, g5 alone | 55 | 52.8% | 32.5% | +20.3 ± 4.6 | 1.088 |
| training field, g5 + prior (4,5) | 37 | 69.2% | 32.5% | +36.7 ± 5.0 | 1.130 |
| unseen 12, g5 alone | 55 | 70.7% | 52.3% | +18.3 ± 4.7 | 1.026 |
| unseen 12, g5 + prior (4,5) | 37 | 82.0% | 52.3% | +29.7 ± 4.6 | 1.073 |

- Same deals, training field: g4 − g3 −1.0 ± 4.5 (N 55), g5 − g4 +1.8 ± 4.4 (N 55), so the prior's init net is g5;
  prior − g5 +16.3 ± 4.7. Before the one rerun: g4 N 62 +20.7 (1.131), g5 N 65 +26.8 (1.178), prior N 47 +38.5 (1.264).
  The two rows over 1.08 after the rerun (g5 1.088, prior 1.130) stand as they are, the rule being one rerun.
- Same deals, unseen 12: g5 − g3 (N 53) **+0.0 ± 4.6** (70.7% both); prior (4,5) arm − g5 alone +11.3 ± 3.9;
  prior (4,5) arm − prior (2,3) arm (N 35) +3.7 ± 3.6.
- E-core time matches (24 pairs each): g5 alone 1.027 at N 55, the prior arm 1.027 at N 37; neither N changed.
- Files: `net-pilot-eggrune-bot-g4.npz` (sha256 4db6c0c1d94e385c…), `net-pilot-eggrune-bot-g5.npz`
  (da8865fafedd7399…), `prior-pilot-eggrune-bot-g5-ft-t05.npz` (6f7b3c00d56455c6…, its init and its value net g5).
- **Predictions.** Y1: g4 over g3 at least +5, no (−1.0; 0.15 given); g5 alone at least +20, yes by 0.3 and at 1.088
  (0.55). Y2: g5 at least as good as g3 on the unseen deals, yes at exactly 0.0 (0.7); at least +5 better, no (0.35).
  Y3: yes, +3.7 ± 3.6 (0.65). Y4 waits for the pool.
- **Reading so far.** Unlike 精灵 (+5.0 ± 4.7 on its unseen deals), two more generations show nothing for 巫师 outside
  the pool: flat on the training field and flat on the unseen 12. By the rule above the pool decides: at least +25 CR
  there and five generations become the default; under that, it is the rule's mixed case (g5 is not worse on the
  unseen deals): reported as mixed, three generations stay the default.

**The N of the follow-up pool arms (written before any of their games; the arms and their N are the host's to
register).** Per searched decision the pilot's CPU is not proportional to N. The same net at two N on the same deals:
巫师 g5 alone N 65 1.178, N 55 1.088 (N 100 1.539 in its time match); 巫师 g5 + prior N 47 1.264, N 37 1.130 (N 100
2.141); 精灵 g4 + prior (4,5) N 53 1.416, N 37 1.176 on the training field and N 37 1.161, N 32 1.083 on the unseen 12.
A line through any of these pairs has an intercept of about 0.5 to 0.63 of the baseline's cost, a part that does not shrink
with N, and a slope of about 0.010 a simulation for the value net alone and 0.013 to 0.017 with the prior. So
round(N / ratio) takes off about half of an excess each time. That is why the one rerun lands at 1.07 to 1.18. It
does not explain the prior arms' 1.28 and 1.33 in the pool (corrected at the host's review): the first round's prior
arms played the pool at the very N whose unseen gates had measured 1.10 and 1.08 and came in at 1.28 and 1.31, while
the value-net arms at their gate N moved by about 0.02 or less (LD-124); so the prior costs more in the pool only, for
a reason not yet shown. Scaling the pool's own point by such a line, ratio(N) = ratio(N0) × (a + bN) / (a + bN0):

- 巫师 prior arms from (N 34, 1.33): N 26 gives 1.16 to 1.20, N 20 gives 1.04 to 1.10.
- 精灵 prior arm from (N 31, 1.28): N 24 gives 1.13 to 1.17, N 20 gives 1.05 to 1.10.
- 巫师 g5 alone from g3's (N 48, 1.08), the nets being the same size: N 55 gives about 1.15, N 48 is 1.08.

My recommendation to the host, aimed at the value-net-only arms' 1.08 to 1.09 (the question is the prior over the
value net at the same CPU, and g5 over g3 at the same CPU), not at 1.00: **巫师 g5 alone N 48** (the g3 arm's N; the
E-core time match's 1.027 at N 55 is 24 pairs, and the same match gave g3 1.199 at N 57), **all three prior arms
N 20** (巫师 g5 + prior (4,5), 巫师 g3 + prior (2,3), 精灵 g4 + prior (4,5)). N 26 and N 24, one more division by the
pool's ratio, would by this leave them near 1.13 to 1.20. The pool's measured ratio is reported with each arm
whatever N is used, and an arm outside 1.03 to 1.13 is read as not at equal CPU.

**The follow-up pool arms: result** (the host's run on Salem's PC, 2026-12-08 19:08Z to 20:51Z, the efficiency cores,
15 processes, LD-126's frozen pool of 78; six arms of 5 repeats × 1200 games, the last 600 read; no game void, drawn or
lost by an error; the host's summary is `pilot-pool/egg2b-2026-12-08/summary.md` under the ladder's results, its
ledger lines LD-130 and LD-131. Welch 95% throughout, by the host's tool; I was given the aggregates only).

| arm | N | relative CR (95%) | over its default (95%) | CPU ratio |
|---|---|---|---|---|
| 巫师 default | 100 | −162 (−177 to −148) | | |
| 巫师 g5 alone | 48 | −51 (−73 to −28) | +112 (+89 to +135) | 1.117 |
| 巫师 g5 + prior (4,5) | 20 | +23 (−6 to +52) | +185 (+156 to +214) | 1.150 |
| 巫师 g3 + prior (2,3) | 20 | −6 (−42 to +30) | +157 (+121 to +192) | 1.130 |
| 精灵 default | 100 | −213 (−229 to −198) | | |
| 精灵 g4 + prior (4,5) | 20 | −60 (−81 to −40) | +153 (+131 to +175) | 1.075 |

- The two runs repeat: this run's default arm minus the morning's (LD-127) is +6.4 (−22 to +35) for 巫师 and +4.5
  (−11 to +20) for 精灵.
- **Y4: yes, at the line** (0.5 given). g5 alone (this run, 1.117) minus g3 alone (the morning's run, N 48, 1.075) is
  **+26.8 (+2.5 to +51.1)**. What that pass is worth: it clears +25 by 1.8 CR; the two arms come from two runs, and
  read against each run's own default arm instead ((g5 − its default) − (g3 − its default), Welch on the four arms,
  computed by the host) it is +20.4 (−13.3 to +54.2), under the line and wider, the two default arms differing by
  +6.4 (−22 to +35), within their noise; g5's arm had 0.04 more CPU.
  The rule was written on the difference itself, before the run, and is applied as written.
- **What it decides.** g5 is not worse than g3 on the unseen deals (+0.0 ± 4.6) and is at least +25 CR over it in the
  pool: **the next lists are trained for five generations.** This is the rule's outcome and not a measured gain of
  25 CR: for 巫师 the two more generations show nothing on the training field or on the unseen 12, and in the pool
  an interval that starts at +2.5. Two more generations cost about 1.5 to 2 hours of the PC a list.
- **The prior at about equal CPU.** By the line written before the run (an arm outside 1.03 to 1.13 is not at equal
  CPU): 巫师 g3 + prior at 1.130 is inside, at its edge; 精灵 g4 + prior at 1.075 is inside; 巫师 g5 + prior at 1.150
  is outside.
  - 巫师 g3 + prior (N 20) minus g3 alone (the morning's run, 1.075): **+71.7 (+35.9 to +107.5)**, across the two runs.
  - 精灵 g4 + prior (N 20) minus g5 alone (the morning's run, 1.09): **+41.7 (+16.3 to +67.1)**, across the two runs,
    and against a value net a generation newer than the prior arm's own.
  - 巫师 g5 + prior (N 20) minus g5 alone, both of this run: +73.6 (+42.5 to +104.6), at 1.150 against 1.117: not at
    equal CPU by the line above, reported and not read as the equal-CPU value.
  So with the search cut to N 20 the prior still adds about 40 to 70 CR over the value net alone; at N 31 and 34,
  with 1.28 and 1.33 of the CPU, it had shown +67 and +108. The morning's question (is the prior's gain in the pool
  bought with CPU) is answered: most of it is not.
- **The prior's cost in the pool.** At N 20 the three prior arms came in at 1.075, 1.130 and 1.150, where the scaling
  above gave 1.04 to 1.10 and the host's fit 1.01 to 1.13: near the top of what was expected or a little over, and
  nothing like the 1.28 to 1.33 of N 31 and 34. Why the prior costs more in the pool than in a gate at the same N is
  still not shown.
- By opponent (not fixed opponents: an arm meets whoever is near its CR): against the pool's player members
  巫师 default 37.6%, g5 alone 43.5%, g3 + prior 48.5%, g5 + prior 49.6%; 精灵 default 36.2%, g4 + prior 43.4%. Games
  against the five baseline members are 4% to 7% of each arm's.
- Not done: the prior on 精灵's g5 net in the pool; g4 alone for 精灵 in the pool (the prior arm's own value net);
  any arm repeated with another training seed.
