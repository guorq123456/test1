# Opponents that play: the pilot field, then two generations against trained opponents (registered 2026-12-08 ~16:00Z, before any game)

Why. The four pilots of this line (EGG.md, EGG2.md) were all trained and gated against decks piloted by the default
pilot mcts:100+plan. Two things in the second round's whole-pool run (EGG2.md; the host's LD-126 to LD-128) point at
that choice without proving anything about it: 精灵's training field went flat at g3 (g4 − g3 −3.2 ± 4.5) while the
pool put g5 49 CR over g3 (+19 to +78), so the field no longer measures what later generations add; and the
value-net arms still sit 77 to 102 CR under the pool's mean. What is not known is how much of a pilot's gain is
specific to the default pilot across the table. By the ladder's average conversion (1 point of win rate = 8 CR),
精灵's +15 points on the training field is about 120 CR and its g5 made +116 in the pool, nearly all of it; 巫师's +21
points is about 170 CR and it made +91, a little over half.

Salem: 「接下来你做训练相关的我都默认批准」 (2026-12-08 07:30Z). I told him at 15:20Z that the next main direction is to
replace the training opponents with pilots trained on this line, and sent him the plan at 15:44Z (a document for him;
its steps and thresholds are the ones below). He has not answered; steps 0 and 1 run under the standing approval and
stop on his word. Nothing here touches the simulator's rules, the search, the value net's inputs, the ladder
directory or the pool; no net is installed anywhere (A12); players' strategies and pool games stay out of training.

## Step 0: the pilot field (no training)

- **Field.** `analysis/pilot/fields/league4.txt`: glory/FOREST-1, egg/RUNE-1, egg/SWORD-1, egg/DRAGON-1, the same
  deck codes as their training fields. Each in turn is the hero; the other three are the opponents.
- **Two passes on the same pairs** (deals, seats, agent seeds), 300 pairs a hero:
  pass A, the opponents piloted by mcts:100+plan; pass B, each opponent piloted by its own pilot. In both, the
  hero's pilot (X) and mcts:100+plan (the baseline) each play the pair from both seats, as tools.herogate does.
- **Pilots: value net only** (`mcts:N+plan+setnet=NET+netmid+netany`), the arm that held equal CPU in the pool.
  glory/FOREST-1 g5, egg/SWORD-1 g3, egg/DRAGON-1 g3; egg/RUNE-1 g5 if the extension running now puts g5 at or
  above g3 on the unseen twelve (the paired difference of EGG2.md's Y2 is >= 0), else g3. The config is fixed
  before pass A.
- **N.** Each pilot starts at the N of its unseen-twelve gate (glory g5 50, egg/SWORD-1 50, egg/DRAGON-1 42,
  egg/RUNE-1 g3 53 or g5's). If its CPU per searched decision in pass A is over 1.08 of the baseline's, pass A is
  played once more at round(N / ratio) and that N is the pilot's from then on: as the hero in pass B and as an
  opponent in the others' pass B. Pass B's ratio is reported, not acted on.
- **Tools.** `analysis/process/pilot_field_gate.py` (herogate's pairs and report, with a spec for each opponent; a
  run without `--specs` is herogate's run game for game, checked on three pairs) and
  `analysis/process/pilot_field_run.py analysis/pilot/league4-step0.json W --allow-stale` (both passes, the rerun
  rule, the summary). Salem's PC, the learning clone, all cores at low priority.
- **Stale models.** The egg/SWORD-1 and egg/DRAGON-1 nets were trained on rules 9d8cfc2f12731c1c, before S48. The
  1800-game check of 2026-12-07 found every game of those two lists identical before and after the change, and
  Salem chose 「用现有模型，记一笔旧规则」 for their pool run. They are used the same way here (`--allow-stale`,
  printed in every gate's output); their games in this step are on rules a225e7a0d389c7fb.
- **Seeds** (inside the four banks, unused so far): glory/FOREST-1 97533000-97533299, egg/RUNE-1
  97593000-97593299, egg/SWORD-1 97313000-97313299, egg/DRAGON-1 97373000-97373299. Both passes and a rerun of
  pass A play the same deals on purpose.

### What is read, and what follows

1. **The baseline's fall from A to B**, all four heroes' pairs together: how much harder the trained opponents are
   than the default pilot. Under 3 points: these pilots are not harder opponents, steps 1 and 2 as designed have
   no point, stop and think again.
2. **The pilot's gain over the baseline, B against A.** B's gain under half of A's: much of what the nets learned
   only works against the default pilot, and step 1 is expected to pay. B's gain near A's: what they learned does
   not depend on who pilots the other deck; step 1 still runs once, with a lower prediction.

### Predictions (before any game)

- (Z1) The baseline's fall, pooled, is at least 3 points: 0.9; at least 8 points: 0.55. It is the opponents' own
  gain against a list they never trained against, seen from the other side; on the unseen twelve the four value
  nets made +9.5, +18.3, +11.5 and +24.5.
- (Z2) The pilots' pooled gain in pass A is at least +8 points: 0.7.
- (Z3) B's pooled gain over A's: under 0.5: 0.2; 0.5 to 0.9: 0.35; 0.9 or more: 0.45. A lower baseline leaves more
  room, which works against a shrinking gain.
- (Z4) At the unseen-twelve N, at least three of the four pilots are within 1.08 in pass A: 0.6.

## Step 1: two more generations for glory/FOREST-1 and egg/RUNE-1, only the opponents changed (outline)

From g3, two more generations of 10 x 1000 self-play games each, the recipe otherwise as EGG2.md's extensions;
the 30 000 games of g1 to g3 stay in the training set, so the new games are four tenths of it. Three arms:

| arm | opponents in the two generations | their pilot | state |
|---|---|---|---|
| control | the six bot decks of the training field | mcts:100+plan | the g5 of EGG2.md |
| league | the other three lists of league4.txt | their own pilots, frozen at step 0's nets and N | to train |
| decks only | the other three lists of league4.txt | mcts:100+plan | to train |

League minus decks-only is what trained opponents add; decks-only minus control is what three more lists add.
Measured on the training field, the unseen twelve, the pilot field and the whole pool (the host). The pool
decides, by the league arm minus the control, Welch 95% on the repeats, value net only, each at its own E-core N:

- at least +25 CR with the interval's lower end above 0, for at least one of the two lists and the other's interval
  not wholly below 0: the next lists train against trained opponents, and step 2 (the four lists in turn, every
  pilot updated each generation) is planned;
- both lists' upper ends under +25: the direction is dropped;
- anything else: five more repeats an arm, judged once more by the same rule; still undecided counts as no gain.

My probability that it passes, before step 0: 0.35. The drivers, the seeds inside the two banks and the
predictions by arm are registered here before step 1's first game, after step 0's numbers.
