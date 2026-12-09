# Opponents that play: the pilot field, then two generations against trained opponents (registered 2026-12-08 ~16:00Z; amended 16:35Z and 17:56Z, before any game of a pilot of this line; step 0 played 18:39Z to 18:51Z; step 1 registered ~19:30Z, before its first game)

Why. The four pilots of this line (EGG.md, EGG2.md) were all trained and gated against decks piloted by the default
pilot mcts:100+plan. Two things in the second round's whole-pool run (EGG2.md; the host's LD-126 to LD-128) point at
that choice without proving anything about it: 精灵's training field went flat at g3 (g4 − g3 −3.2 ± 4.5) while the
pool put g5 49 CR over g3 (+19 to +78), so the field no longer measures what later generations add; and each
list's best value-net arm is still under the pool's mean (精灵 g5 −102 CR, 巫师 g3 −77; 精灵 g3 was −151). What is not
known is how much of a pilot's gain is specific to the default pilot across the table. By the ladder's average
conversion (1 point of win rate = 8 CR), 精灵's +15 points on the training field is about 120 CR and its g5 made
+116 in the pool, nearly all of it; 巫师's +21 points is about 170 CR and it made +91, a little over half.

Salem: 「接下来你做训练相关的我都默认批准」 (2026-12-08 07:30Z). I told him at 15:20Z that the next main direction is to
replace the training opponents with pilots trained on this line, and sent him the plan at 15:44Z (a document for him;
its steps and thresholds are the ones below, with the amendments at the end, which he is told of). He has not
answered; steps 0 and 1 run under the standing approval and stop on his word. Nothing here touches the simulator's
rules, the search, the value net's inputs, the ladder directory or the pool; no net is installed anywhere (A12);
players' strategies and pool games stay out of training. The pool run that judges step 1 is the host's step and is
not under the standing approval (S49): it needs Salem's own word before it starts; without it, step 1 is reported
on the other three measures and left undecided. His word is asked once for the whole of it (the first judging,
the replays that equal CPU may call for, the five more repeats the rules may call for) with the longest it can
take; a part he has not said yes to is not played and is read as written under "Every pool run" below.

**glory/FOREST-1 is a hero only.** S49 lets this tournament list into training because Salem named it to train its
own reference pilot. What the rule keeps out is its games in another pilot's training set: in step 1 an opponent's
games are the hero's training data, and that is more than S49 says. It does not keep the list out of the other
side's search, and no rule about seats could: whoever sits across from glory/FOREST-1 searches with its list known,
when it is the hero too (step 0's pass B is that; so was every gate of EGG2.md). So glory/FOREST-1 is never an
opponent here: the three lists 茄子 posted meet only each other, and glory/FOREST-1 meets those three. Whether it
may also be an opponent is put to Salem; nothing below waits for it.

## Step 0: the pilot field (no training)

- **Fields.** glory/FOREST-1 as the hero: `analysis/pilot/fields/league4.txt`, its three opponents egg/RUNE-1,
  egg/SWORD-1, egg/DRAGON-1 (100 pairs each). egg/RUNE-1, egg/SWORD-1 and egg/DRAGON-1 as heroes:
  `analysis/pilot/fields/league3-egg.txt`, two opponents each (150 pairs each). The deck codes are those of the
  training fields. The two readings below are over all four heroes' pairs; by opponent a cell has 100 or 150 pairs.
- **Two passes on the same pairs** (deals, seats, agent seeds), 300 pairs a hero:
  pass A, the opponents piloted by mcts:100+plan; pass B, each opponent piloted by its own pilot. In both, the
  hero's pilot (X) and mcts:100+plan (the baseline) each play the pair from both seats, as tools.herogate does.
- **Pilots: value net only** (`mcts:N+plan+setnet=NET+netmid+netany`), the arm that held equal CPU in the pool.
  glory/FOREST-1 g5, egg/SWORD-1 g3, egg/DRAGON-1 g3; egg/RUNE-1 g5 if its extension puts g5 at or above g3 on the
  unseen twelve (the paired difference of EGG2.md's Y2 is >= 0), else g3. The config is committed with that choice
  made, before pass A. **As it fell (2026-12-08 17:15Z): g5 − g3 on the unseen twelve is +0.0 ± 4.6, so g5**, at
  N 55 (its unseen-twelve gate, ratio 1.026).
- **N.** Each pilot starts at the N of its unseen-twelve gate (glory g5 50, egg/RUNE-1 g3 53 or g5's: EGG2.md;
  egg/SWORD-1 50, egg/DRAGON-1 42: /mnt/project-files/learning/results/egg-run-2026-12-07.md, the repo's
  EGG-UNSEEN.md has no result section). If its CPU per searched decision in pass A is over 1.08 of the baseline's,
  pass A is played once more at round(N / ratio) and that N is the pilot's from then on: as the hero in pass B and
  as an opponent in the others' pass B. Pass B's ratio is reported, not acted on.
- **Tools.** `analysis/process/pilot_field_gate.py` (herogate's pairs and report, with a spec for each opponent)
  and `analysis/process/pilot_field_run.py analysis/pilot/league4-step0.json W --allow-stale` (both passes, the
  rerun rule, each hero's opponents' specs written from pass A and checked, the summary). Salem's PC, the learning
  clone, all cores at low priority.
- **Stale models.** The egg/SWORD-1 and egg/DRAGON-1 nets were trained on rules 9d8cfc2f12731c1c, before S48. The
  host decoded the four lists: only glory/FOREST-1 runs 大游戏世界 (three), and none of the four has a source of
  好奇的老鼠 that S48 lists, so S48 cannot change a game of step 0. (The 1800-game check of 2026-12-07 covered those
  two lists against their training field and the unseen twelve only.) Salem chose 「用现有模型，记一笔旧规则」 for
  their pool run; they are used the same way here (`--allow-stale`, printed in every gate's output).
- **Seeds** (analysis/ladder/SEEDS.md): glory/FOREST-1 97533300-97533599, egg/RUNE-1 97593300-97593599,
  egg/SWORD-1 97313300-97313599, egg/DRAGON-1 97373300-97373599. Both passes and a rerun of pass A play the same
  deals on purpose.
- **Plumbing tests already played, none with a pilot of this line.** In the cloud container (Linux, 4 cores),
  before the registration was pushed, the two tools were checked with stand-in agents mcts:10 to 60 +plan on both
  sides: gate pairs 97533000-97533005, 97593000-97593005, 97313000-97313005, 97373000-97373005 (the first three of
  97533000 several times; once with egg/SWORD-1's opponent seat piloted by the November net net-pilot-sword-bot-g2,
  to see the stale guard stop it and `--allow-stale` let it through), and games 0 to 5 of the self-play shards
  97534000 and 97534002. A run without `--specs` gave herogate's games one for one on three pairs, and
  `pilot_league_play.py` without `--opp-specs` gave `scaledata play`'s records on twelve games. That was my mistake
  of order (seeds are registered before use): the host moved step 0 to the clean ranges above and wrote the tests
  into SEEDS.md; 97533006-97533299 and the like stay unused. Step 1's league self-play keeps 97534000 (training
  data, not a measurement; those twelve games are played again by the real agents).

### What is read, and what follows

1. **The baseline's fall from A to B**, all four heroes' pairs together: how much harder the trained opponents are
   than the default pilot. Under 3 points: these pilots are not harder opponents, steps 1 and 2 as designed have
   no point, stop and think again.
2. **The pilot's gain over the baseline, B against A.** B's gain under half of A's: much of what the nets learned
   only works against the default pilot, and step 1 is expected to pay. B's gain near A's: what they learned does
   not depend on who pilots the other deck; step 1 still runs once, with a lower prediction.

### Predictions (written before any game of a pilot; the fields changed after, the numbers stand)

- (Z1) The baseline's fall, pooled, is at least 3 points: 0.9; at least 8 points: 0.55. It is the opponents' own
  gain against a list they never trained against, seen from the other side; on the unseen twelve the four value
  nets made +9.5, +18.3 (EGG2.md), +11.5 and +24.5 (the results file above). (Written when glory/FOREST-1 was still
  an opponent; since the amendment its +9.5 does not bear on the fall. The probabilities stand as written.)
- (Z2) The pilots' pooled gain in pass A is at least +8 points: 0.7.
- (Z3) B's pooled gain over A's: under 0.5: 0.2; 0.5 to 0.9: 0.35; 0.9 or more: 0.45. A lower baseline leaves more
  room, which works against a shrinking gain.
- (Z4) At the unseen-twelve N, at least three of the four pilots are within 1.08 in pass A: 0.6.

### Result (Salem's PC, 2026-12-08 18:39Z to 18:51Z; 22 workers, below normal priority, exit 0)

Every pilot was within 1.08 at its first N (1.045, 1.026, 1.013, 1.066): no rerun, so the pilots are glory/FOREST-1
g5 N 50, egg/RUNE-1 g5 N 55, egg/SWORD-1 g3 N 50, egg/DRAGON-1 g3 N 42. Points of win rate, 95% over pairs.

| hero | pass A: pilot / default / paired | pass B: pilot / default / paired | the default's fall | gain, B − A | ratio A, B |
|---|---|---|---|---|---|
| glory/FOREST-1 | 47.5% / 43.0% / +4.5 ± 4.4 | 44.3% / 36.5% / +7.8 ± 4.7 | 6.5 ± 4.2 | +3.3 ± 5.7 | 1.045, 1.039 |
| egg/RUNE-1 | 64.0% / 46.0% / +18.0 ± 4.9 | 61.7% / 35.2% / +26.5 ± 5.0 | 10.8 ± 4.8 | +8.5 ± 6.5 | 1.026, 1.125 |
| egg/SWORD-1 | 86.3% / 78.5% / +7.8 ± 3.8 | 53.8% / 52.7% / +1.2 ± 4.9 | 25.8 ± 5.0 | −6.7 ± 6.1 | 1.013, 0.970 |
| egg/DRAGON-1 | 48.3% / 25.2% / +23.2 ± 5.0 | 34.0% / 16.2% / +17.8 ± 4.8 | 9.0 ± 3.8 | −5.3 ± 5.9 | 1.066, 1.046 |
| all 1200 pairs | +13.4 ± 2.3 | +13.3 ± 2.5 | **13.0 ± 2.3** | −0.0 ± 3.1 | |

- **Reading 1: the fall is 13.0 ± 2.3, over 3: step 1 runs.** By the opponent whose pilot changed, the default
  hero's fall is 7 to 24 points against egg/RUNE-1's pilot, 12 to 27 against egg/DRAGON-1's, 0.5 to 6 against
  egg/SWORD-1's (cells of 100 or 150 pairs).
- **Reading 2: B's gain over A's is 1.00**, the case "does not depend on who pilots the other deck": step 1 runs
  once, with a lower prediction. The four differ (+3.3, +8.5, −6.7, −5.3); generations, rules version and deck are
  confounded across them and nothing is read from that. egg/RUNE-1's pass B is at 1.125, reported and not acted on.
- Predictions: Z1 held (both), Z2 held (+13.4), Z3 fell in "0.9 or more" (0.45 given), Z4 held (four of four).
- Files on the PC: `runs/league/step0/` (A-*, B-*, summary.md, state.json, specs.txt, and specs-<key>.txt, each
  hero's opponents as its pass B read them). The pilots as opponents are committed as
  `analysis/pilot/fields/league-specs.txt`.

## Step 1: two more generations for glory/FOREST-1 and egg/RUNE-1, only the opponents changed

From g3, two more generations of 10 x 1000 self-play games each, the recipe otherwise as EGG2.md's extensions;
the 30 000 games of g1 to g3 stay in the training set, so the new games are four tenths of it. Three arms:

| arm | opponents in the two generations | their pilot | state |
|---|---|---|---|
| control | the six bot decks of the training field | mcts:100+plan | the g5 of EGG2.md |
| league | glory/FOREST-1: the three lists of 茄子; egg/RUNE-1: egg/SWORD-1 and egg/DRAGON-1 | their own pilots, frozen at step 0's nets and N | to train |
| decks only | the same lists as the league arm | mcts:100+plan | to train |

茄子's three lists are public ladder lists, which P-05 does not concern (EGG.md; S49), so they can stand on the
opponents' side of another list's search and training; glory/FOREST-1 is the one list here that P-05 concerns,
hence a hero only. The plan Salem was sent says which lists are opponents.
`analysis/process/pilot_league_win.py DECK ARM GEN W` (self-play by `pilot_league_play.py`); the league arm's
opponents come from `analysis/pilot/fields/league-specs.txt`, committed from step 0's result. The driver stops
unless every opponent of the hero has a line there equal to the pilot step 0 ended with and the file has no line
for a list that is no hero's opponent; the self-play reads a file the driver writes with this hero's opponents
alone (`runs/pilot-DECK-bot-g1/league/opp-specs.txt`).

**Seeds**, inside the two banks (glory/FOREST-1 97520000, egg/RUNE-1 97580000), to be entered in SEEDS.md by the
host before the first game: league arm g4 self-play +14000 (ten shards, +14000 to +14018), its gate +15000 to
+15299, its time match +15900 to +15923; g5 +16000, +17000 to +17299, +17900 to +17923; decks-only arm g4 +21000,
+22000 to +22299, +22900 to +22923; g5 +23000, +24000 to +24299, +24900 to +24923. In each gate the control's net
of the same generation plays the same deals at the arm's N. Replayed on purpose, with each arm's g5 in the
control's place: the unseen twelve's deals (+20000 to +20299) and step 0's pairs (97533300-97533599,
97593300-97593599), both passes.

**Measured** on the training field (the driver's gate), then by `analysis/process/pilot_league_after.py DECK ARM W`
for each arm's g5 on the unseen twelve and on the pilot field (pass A and pass B, the opponents' pilots being step
0's file), each at the control's N there (glory/FOREST-1 50, egg/RUNE-1 55) with no rerun and paired with the
control's file; and in the whole pool (the host's step, see the top). On Salem's PC, the learning clone, 22
workers at below-normal priority, one thing at a time, after the host's follow-up pool run has ended: first
`pilot_league_after.py DECK ARM W --check` for the four (the control's files must be there before five hours are
spent: `runs/pilot-DECK-bot-g1/logs/unseen-g5-nN.jsonl` is written by the PC's own after-scripts of EGG2.md, not by
a driver of this repository, so its name is checked on the PC and not assumed), then the four chains in the order
glory/FOREST-1 league, decks only, egg/RUNE-1 league, decks only (g4 then g5 each); then the four after-runs,
started apart from the training (the clone is pulled for them once the training has ended) and each only if the
one before ended with exit code 0; about 5.5 hours in all. In an after-run the default pilot's games must be the control's game for game, or it stops. The
second after-run of a list prints league − decks only on the three measures (W3 reads it).

**Models trained on other rules, now as training opponents.** In the league arm egg/SWORD-1 and egg/DRAGON-1 are
piloted by the nets trained on rules 9d8cfc2f12731c1c, before S48, as in step 0 and on the same ground (the host's
decoding: S48 cannot change a game among these four lists). Here their games are the hero's training data. Salem's
「用现有模型，记一笔旧规则」 was said for those two pilots' pool run; using them as training opponents is taken
under the standing approval for training steps and is in the plan he was sent as his to change (retrain the two on
the current rules first). The self-play prints each model's rules status in the arm's log; the after-run's pass B
needs `--allow-stale` for the same two and says so.

The pool decides, by Welch 95% intervals on the repeats, value net only, **each new arm at its control's pool N**
(glory/FOREST-1 50, LD-126; egg/RUNE-1 48, LD-129). This replaces "each arm at its own E-core N" of the first
registration: the nets are the same size, and the 24-pair E-core time match put two nets of one size at 48 and at
55 (EGG2.md), a difference the pool reads as about 0.07 of CPU. No E-core time match is run for the arms.

**Equal CPU in the pool** is asked of the two differences the four outcomes below read, for each list: league
minus decks only, and decks only minus the control. (League minus the control is read by W5 alone: its two ratios
are reported, and if they are more than 0.05 apart it is reported as not at equal CPU; nothing is replayed for it.)
Two arms are at equal CPU when their pool CPU ratios, each against its list's default arm, differ by 0.05 or
less: the host computes it from result.json at full precision (summary.md's two decimals are not used), and
exactly 0.05 is inside. EGG2.md's 1.03 to 1.13 for the follow-up arms is the same question with the other arm
already played and fixed (the value-net arms stood at 1.07 to 1.09: LD-129; EGG2.md's recommendation names 1.08 to
1.09); here the window moves with the other arm, so with glory/FOREST-1's control at 1.09 an arm at 1.14 is inside
here and outside there. Neither rule is changed.

When a difference is outside, for a list, in this order and on CPU ratios alone:
1. decks only against the control is checked; if outside, the one with the higher ratio is played once more (new
   repeats, on seeds the host registers) at an N lowered by round(excess / 0.010) simulations, the excess being
   its ratio minus the other's and 0.010 the value net's cost a simulation (EGG2.md);
2. league against decks only is checked, with decks only's run in use (its new one if step 1 made one); if
   outside, the one with the higher ratio is played once more in the same way, unless it was already replayed;
3. both differences are checked once more; one still outside whose higher arm has not been replayed has that arm
   played once more in the same way, and is checked a last time. An arm is replayed at most once, and its new run
   takes the place of its first in every difference it enters, so an arm never has two runs in use. A difference
   outside after step 3 is **not at equal CPU** for that list.

The control comes first because the two new arms are one run at one N with nets of one size and will most likely
stand together; if they stand above the control (a run of another day), step 1 brings decks only down to the
control and step 2 brings the league arm down to decks only, where league checked first (the text of the third
review) left league against decks only outside with the league arm never replayed. If they stand below the
control, either order replays the control and mends it. Step 3's replay is for the league arm alone standing low
(the control 1.09, decks only 1.09, league 1.03): step 2 brings decks only down to it, which puts decks only off
the control, and the control has not been replayed.

**Every pool run** of step 1 (the first judging, a replay of steps 1 to 3, the five more repeats) carries the
default arm (mcts:100+plan) of each list it has an arm of, played anew in that run, and each arm's CPU ratio is
against the default arm of its own run: the tool computes a ratio inside one run only. So the first judging is six
arms (the four new arms and the two default arms), and so is the run of five more repeats; at LD-129's speed
(about 323 games a minute, 6000 games an arm) each is about 1 hour 50 minutes, and a replay is its arm and its
list's default arm, about 40 minutes for one list. Every run is on LD-126's frozen pool (`--expect-hash
9644be4fdc624621`, the frozen file copied into the new directory where needed) under the same conditions (mask
0x3FC3FC, 15 processes): once period 5 opens a new directory would freeze another pool, with another mean, and a
run on another pool does not count. A part Salem has not said yes to is not played: a replay not played leaves its
difference not at equal CPU; five more repeats not played count as no gain.

A difference not at equal CPU is undecided and counts as no gain, **that difference alone, not its list**: in the
outcome that reads it, its list cannot be the one that passes the bar and does not stand against the other list
(it is read as "not wholly below 0"); in "neither" it is read as under +25; it never by itself calls for five more
repeats, since repeats do not mend a CPU gap. The same list's other difference, if at equal CPU, is read as any
other. (So glory/FOREST-1 with league minus decks only not at equal CPU, and decks only minus the control at equal
CPU and +40 (+10 to +70), is a list that passes the bar of "only the lists add", egg/RUNE-1's interval for that
difference permitting.)

Five more repeats, when the rules call for them, are another pool run (an evaluation directory is not appended
to): the four new arms, each at the N of its run in use, fixed here before any CR is seen; the controls keep the
repeats they have. Equal CPU is settled at the first judging and is not judged again: the new run's ratios are
reported beside it. Its CR is put together with the run in use, Welch on ten repeats for a new arm against the
control's five (or ten against ten between the two new arms). W4's "first judging" is the judging after the
replays of steps 1 to 3 and before any five more repeats; a difference that ends not at equal CPU falls in
whichever outcome these readings give.

The four outcomes:

- **trained opponents add**: the league arm minus the decks-only arm is at least +25 CR with the interval's lower
  end above 0, for at least one of the two lists and the other's interval not wholly below 0. Then the next lists
  train against trained opponents, and step 2 (the lists in turn, every pilot updated each generation) is planned;
- **only the lists add**: not the above, but the decks-only arm minus the control passes that same bar. Then the
  next lists get real lists piloted by mcts:100+plan in their training field, and there is no step 2;
- **neither**, with both differences' upper ends under +25 for both lists: the direction is dropped;
- anything else: five more repeats for each new arm (above), judged once more by the same rules; still undecided
  counts as no gain.

My probability that "trained opponents add" passes was 0.25 before step 0 (0.35 was for the league arm against the
control, the looser rule of the first registration). After step 0 it is **0.2**: the opponents are much harder
(reading 1), but what the nets learned against the default pilot holds as well against them (reading 2), which
takes away the cheapest reason to expect a gain.

### Predictions for step 1 (written after step 0, before any game of step 1)

"Control" is the g5 of EGG2.md; differences are paired on the same deals unless they are the pool's.

- (W1) Training field, g5: league − control is at least 0 for both lists: 0.25; decks only − control at least 0
  for both: 0.25. The control's own g4 and g5 added nothing there (−3.2, −1.2; −1.0, +1.8), so the arms should
  sit near it, and two differences of ± 4.5 are both above 0 a quarter of the time.
- (W2) Unseen twelve, g5: league − control at least 0 for both lists: 0.25; under −5 for at least one: 0.3.
- (W3) Pilot field, pass B (the opponents the league arm trained against): league − control at least +3 for at
  least one list: 0.55; decks only − control at least +3 for at least one: 0.35; league − decks only at least 0
  for both: 0.4.
- (W4) Pool, at the first judging: "trained opponents add" 0.2; "only the lists add" 0.1; "neither" 0.3; five more
  repeats 0.4.
- (W5) Pool, at the first judging: the league arm is under its control by 25 CR or more with the interval's upper
  end under 0, for at least one list (two or three opponents taught something narrower): 0.15.

### Result on the three measures (Salem's PC, 2026-12-08 21:15Z to 2026-12-09 01:59Z; the pool is not played yet)

22 workers at below-normal priority (each driver logged 0x4000), the learning clone at 670d20ac (0014's scripts,
which are 0012's; pulled before the first game, tracked files unmodified), the four `--check` and two dry runs
passed first, no error, no restart, the fits on the GPU. The eight trainings took 26 to 42 minutes each, the four
after-runs 4 to 5 minutes each; 4 h 43 min in all. **One departure from the text above:** the after-runs were not
started apart from the training with a pull in between; one launcher (`C:\claude\learn\run-league-step1.cmd`) ran
the eight trainings and then the four after-runs in the registered order, each step only if the one before ended
with exit code 0. The pull that sentence wanted was for scripts not yet online when it was written; they were all
online, and pulled, before the training began.

Training field (the driver's gate, 300 pairs, the arm at its equal-CPU N after the one rerun; the control's net of
the same generation on the same deals at the same N):

| list | arm | gen | N | over mcts:100+plan (95%) | CPU ratio | control there | CPU ratio | arm − control |
|---|---|---|---|---|---|---|---|---|
| glory/FOREST-1 | league | g4 | 53 | +14.3 ± 4.8 | 1.094 | +11.8 ± 4.6 | 1.071 | +2.5 ± 4.2 |
| glory/FOREST-1 | league | g5 | 50 | +13.3 ± 4.8 | 1.047 | +15.2 ± 4.8 | 1.077 | −1.8 ± 4.4 |
| glory/FOREST-1 | decks only | g4 | 54 | +12.7 ± 4.4 | 1.073 | +12.7 ± 4.5 | 1.096 | +0.0 ± 4.5 |
| glory/FOREST-1 | decks only | g5 | 51 | +12.3 ± 4.2 | 1.074 | +17.7 ± 4.3 | 1.111 | −5.3 ± 4.4 |
| egg/RUNE-1 | league | g4 | 53 | +20.3 ± 4.9 | 1.093 | +17.5 ± 4.7 | 1.040 | +2.8 ± 4.7 |
| egg/RUNE-1 | league | g5 | 55 | +21.5 ± 4.6 | 1.079 | +23.8 ± 4.9 | 1.061 | −2.3 ± 4.7 |
| egg/RUNE-1 | decks only | g4 | 54 | +19.2 ± 4.7 | 1.049 | +19.3 ± 4.8 | 1.042 | −0.2 ± 4.7 |
| egg/RUNE-1 | decks only | g5 | 53 | +18.2 ± 4.5 | 1.096 | +18.7 ± 4.6 | 1.058 | −0.5 ± 4.3 |

Before the rerun (the time match's N): league g4 N 62 1.178, g5 N 59 1.183; decks g4 N 60 1.113, g5 N 62 1.224 for
glory/FOREST-1; league g4 N 62 1.178, g5 N 64 1.174; decks g4 N 60 1.114, g5 N 61 1.158 for egg/RUNE-1. The hero of
the self-play: g3 at N 66 (glory/FOREST-1) and N 68 (egg/RUNE-1) for g4, the arm's g4 at its time-match N for g5.

The after-runs: each arm's g5 at the control's N, 300 pairs, the default pilot's games the control's on every deal
(checked game by game in each of the twelve runs). Win rates; differences paired, 95%; the arm's CPU ratio in brackets.

| list (N) | measure | mcts:100+plan | control g5 | league g5 | decks only g5 | league − control | decks − control | league − decks |
|---|---|---|---|---|---|---|---|---|
| glory/FOREST-1 (50) | unseen twelve | 49.2% | 58.7% | 56.0% (1.057) | 60.7% (1.066) | −2.7 ± 4.8 | +2.0 ± 4.6 | −4.7 ± 4.9 |
| glory/FOREST-1 (50) | pilot field, pass A | 43.0% | 47.5% | 55.0% (1.023) | 58.8% (1.035) | +7.5 ± 4.5 | +11.3 ± 4.7 | −3.8 ± 4.6 |
| glory/FOREST-1 (50) | pilot field, pass B | 36.5% | 44.3% | 55.5% (1.040) | 54.2% (1.038) | +11.2 ± 4.7 | +9.8 ± 4.9 | +1.3 ± 4.8 |
| egg/RUNE-1 (55) | unseen twelve | 52.3% | 70.7% | 68.7% (1.062) | 77.7% (1.046) | −2.0 ± 4.6 | +7.0 ± 4.4 | −9.0 ± 4.2 |
| egg/RUNE-1 (55) | pilot field, pass A | 46.0% | 64.0% | 69.3% (1.072) | 75.3% (1.088) | +5.3 ± 4.2 | +11.3 ± 4.3 | −6.0 ± 4.1 |
| egg/RUNE-1 (55) | pilot field, pass B | 35.2% | 61.7% | 65.7% (1.130) | 68.7% (1.156) | +4.0 ± 4.7 | +7.0 ± 4.6 | −3.0 ± 4.4 |

- **Predictions.** W1: league − control at least 0 for both, no (−1.8, −2.3; 0.25 given); decks only − control at
  least 0 for both, no (−5.3, −0.5; 0.25). W2: league − control at least 0 for both, no (−2.7, −2.0; 0.25); under −5
  for at least one, no (0.3). W3: league − control at least +3 for at least one, yes for both (+11.2, +4.0; 0.55);
  decks only − control at least +3 for at least one, yes for both (+9.8, +7.0; I gave 0.35, too low); league −
  decks only at least 0 for both, no (+1.3, −3.0; 0.4). W4 and W5 are the pool's.
- **What the three measures show; none of them decides (the pool does).**
  - Nothing here says that opponents who pilot well add to the same lists piloted by mcts:100+plan. League − decks
    only is under 0 in five of the six cells and its interval is under 0 in two (egg/RUNE-1: unseen twelve −9.0 ± 4.2,
    pass A −6.0 ± 4.1); the one cell above 0 is +1.3 ± 4.8, on the pass whose opponents are the very pilots the
    league arm trained against.
  - Both new arms are over the control on the pilot field, on both passes and for both lists (+4.0 to +11.3). The
    pilot field's lists are the lists these arms trained against and the control never met, so this is "it has
    seen these lists" and not a gain carried elsewhere.
  - Carried elsewhere, on the unseen twelve: decks only is over the control for egg/RUNE-1 (+7.0 ± 4.4), level for
    glory/FOREST-1 (+2.0 ± 4.6); the league arm is level or a little under for both (−2.7, −2.0).
  - On the training field (the bot lists the arms' last two generations did not play) the arms are level with the
    control, but for glory/FOREST-1 decks only g5 (−5.3 ± 4.4, the control at 0.04 more CPU).
  - Eighteen paired differences are read here, each ± 4 to 5; one or two outside their interval by chance are to be
    expected. Why the league arm would be under the decks-only arm was not looked into (no game was read).
- **Models** (`analysis/scaling/models/` of the PC's learning clone; sha256): `net-pilot-gloryforest-bot-league-g5.npz`
  b0defff96e1ab920…, `net-pilot-gloryforest-bot-decks-g5.npz` ba8bd85916c19e00…, `net-pilot-eggrune-bot-league-g5.npz`
  17d84fa3ea179f18…, `net-pilot-eggrune-bot-decks-g5.npz` aa5f53d9b0e5eff6…; their g4: 1e7b282f7cdda504…,
  c3f73dcf9d25b94c…, ea890438fcc43e23…, ef17ea8c8a2b6031…. For the pool: glory/FOREST-1's two arms at N 50,
  egg/RUNE-1's two at N 48, as registered.
- **The pool** waits for Salem's word (asked 2026-12-08 20:31Z, the whole of it, not yet answered). Until then
  step 1 has no outcome.

### The pool, first judging (the host's run LD-132 on Salem's PC, 2026-12-09 08:27Z to 10:41Z)

Salem said yes to the whole of the pool part on the decision card (2026-12-09 08:09:54Z: the first judging, the
replays if CPU does not line up, the five more repeats if undecided). The efficiency cores, 15 processes at
below-normal priority, LD-126's frozen pool of 78; six arms of 5 repeats × 1200 games, the last 600 read. **The run
was cut at 09:12:33Z by Windows restarting the PC for an update** (a planned restart by the update service, read
from the System event log; no power loss, bugcheck or hardware event in seven days) and resumed at 09:43:50Z in
the same directory by the evaluator's own resume: the two arms of glory/FOREST-1 had ended before the cut,
its default arm was about two thirds played (98 games void at the shutdown, replaced in order by new games from the
registered range; 15 unfinished games replayed on their seeds), the three arms of egg/RUNE-1 are all after it. The
default arm's CPU a step after the restart is 1.012 of before; with the part before alone as the denominator every
difference of ratios below stays inside 0.05. The host's summary is `pilot-pool/egg3-2026-12-09/summary.md`; I was
given the aggregates only.

| list | arm | N | relative CR (95%) | over its default (95%) | CPU ratio |
|---|---|---|---|---|---|
| glory/FOREST-1 | default (this run) | 100 | −221 (−246 to −195) | | |
| glory/FOREST-1 | control g5 (LD-127) | 50 | −102 | | 1.0939 |
| glory/FOREST-1 | league g5 | 50 | −110 (−131 to −90) | +110 (+83 to +138) | 1.0903 |
| glory/FOREST-1 | decks only g5 | 50 | −91 (−114 to −68) | +130 (+101 to +158) | 1.0510 |
| egg/RUNE-1 | default (this run) | 100 | −159 (−167 to −151) | | |
| egg/RUNE-1 | control g5 (LD-130) | 48 | −51 | | 1.1169 |
| egg/RUNE-1 | league g5 | 48 | −26 (−43 to −8) | +133 (+116 to +150) | 1.0799 |
| egg/RUNE-1 | decks only g5 | 48 | −29 (−52 to −5) | +130 (+107 to +154) | 1.0872 |

- **Equal CPU** (full precision, the host's): decks only against the control 0.0429 and 0.0297 apart, league against
  decks only 0.0393 and 0.0073, league against the control 0.0036 and 0.0370 (glory/FOREST-1, egg/RUNE-1). All
  within 0.05: every difference is at equal CPU and nothing is replayed.
- **The differences** (Welch 95%, 5 repeats an arm; the controls are other days' runs, whose default arms this
  run's repeat: glory/FOREST-1 −3.0 and −7.5 from LD-127's and LD-130's, egg/RUNE-1 +9.6 and +3.3, each interval
  holding 0):

  | list | league − decks only | decks only − control | league − control |
  |---|---|---|---|
  | glory/FOREST-1 | −19.3 (−45.0 to +6.5) | +10.9 (−15.8 to +37.6) | −8.3 (−33.7 to +17.0) |
  | egg/RUNE-1 | +2.7 (−22.1 to +27.5) | +21.9 (−5.3 to +49.0) | +24.5 (+0.6 to +48.5) |

- **The outcome at the first judging: five more repeats.** "Trained opponents add": no list has league − decks only
  at +25 with its lower end above 0. "Only the lists add": neither has decks only − control there. "Neither" wants
  the four upper ends under +25, and three are over (+37.6, +27.5, +49.0). So the four new arms get five more
  repeats, each at the N it has (50, 50, 48, 48), in a run of six arms with the two default arms; equal CPU is not
  judged again; the CR is put together with this run's (ten repeats for a new arm against the control's five, ten
  against ten between the two new arms), and the same rules are read once more: still undecided counts as no gain.
- **Predictions.** W4: five more repeats (0.4 given, the largest of the four). W5: no; the league arm is not under
  its control by 25 CR for either list (−8.3, upper end +17.0; +24.5) (0.15 given).
- Written before any CR of the five more repeats was seen (the host registers and starts that run now).

## Amendments to the first registration (the host's review of 2026-12-08 16:20Z, written 16:35Z; no pilot had played)

- Step 0's seeds moved from +13000 to +13300 in each bank, and the plumbing tests are listed (above).
- glory/FOREST-1 a hero only; the three other heroes have two opponents each (above).
- Step 1's rule: the first registration judged the league arm against the control, which mixes "three more lists"
  with "opponents that play"; two arms both +30 over the control would have passed with nothing added by trained
  opponents. The rule now reads the two differences apart.
- The runner: a gate counts as finished by pilot_field_gate's own last line; a report without a CPU ratio stops the
  run; the priority class it set is logged; no pooled reading until every hero has both passes; "B over A" prints
  n/a when pass A shows no gain.
- The step-1 driver: the opponents' specs are checked against step 0's state; an arm's games live in a folder of
  their own; a dry run no longer writes the arm's log.
- egg/RUNE-1's pilot for step 0 is set by the rule written above, after its extension: g5 at N 55 (EGG2.md,
  "Extension, 巫师: result"; 17:56Z).

## Amendments after step 0 (the host's second review, 2026-12-08 18:36Z; before any game of step 1)

- The reason glory/FOREST-1 is a hero only is rewritten: the rule keeps its games out of others' training data, not
  its list out of others' search (above).
- The league arm's specs: the driver refuses a line for a list that is no hero's opponent, makes its checks in a
  dry run too, and hands the self-play a file with this hero's opponents alone. Before, one file served both heroes
  and a line for glory/FOREST-1 would have stopped egg/RUNE-1's self-play.
- The runner keeps each hero's config in its state and refuses a resume under another (step 0's state, written
  before, has none and is not compared).
- The pool N of the new arms is their control's, not an E-core time match's (above).
- Step 1's seeds, measures and predictions W1 to W5 are registered (above); `pilot_league_after.py` is new.

## Amendments before step 1's after-runs and pool run (the host's third review, 2026-12-08 19:32Z)

- `pilot_league_after.py`: a run with any testing option writes under runs/after-test/ and never beside the real
  files; every gate file has a .meta.json and a file with other settings, or none, stops the run; the default
  pilot's games differing from the control's stops the run (before, it was only counted); `--allow-stale` on pass
  B alone; the priority class is logged; league − decks only is printed.
- `pilot_league_win.py` logs the priority class it set; `pilot_field_run.py`'s recorded config has the label;
  `pilot_league_play.py` prints each model's rules status.
- Equal CPU in the pool is asked of league against decks only too, with what follows when it fails (above). The
  first text asked it only of each arm against its control, which left the two arms the rule reads up to 0.10
  apart, and said nothing of a failure.
- The run order starts with the four `--check`; the stale opponents' use in training is written out (above).

## Amendments before the after-runs and the pool run (the host's fourth review, 2026-12-08 20:00Z)

- `pilot_league_after.py`: league − decks only is printed only after the other arm's files pass the checks a run
  makes on its own (its .meta.json, all pairs shared, the default pilot's games the same game for game); before, a
  file with all its lines was enough, and a run that had failed its baseline check left such a file. The
  .meta.json holds the sha256 of every model named. The four after-runs are started so that a failure stops the
  rest (exit code 1), and apart from the training: they are pulled and started after it.
- Equal CPU in the pool is asked of the two differences the outcomes read, not of league against the control
  (W5 reports it only); the order of checks and replays, what a difference not at equal CPU means in each outcome,
  the N of five more repeats, where W4's first judging falls, the precision and who computes it, are written
  (above). The description of EGG2.md's 1.03 to 1.13 is corrected: it is an equal-CPU window too.

## Amendments before the pool run (the host's fifth review, 2026-12-08 20:14Z; text only)

- The order of the equal-CPU checks: decks only against the control first, then league against decks only. The
  order of the amendment before left the likeliest case (the two new arms together, both off the control) with
  league against decks only outside and no replay left for the league arm.
- "Not at equal CPU" is read for that difference alone, not for its list, with an example.
- Five more repeats are another pool run of the four new arms: equal CPU is not judged again, its ratios are
  reported, its CR is put together with the run in use.
- LD-129's range for the value-net arms is 1.07 to 1.09.

## Amendments before the pool run (the host's sixth review, 2026-12-08 20:28Z; text only)

- Step 3 may replay an arm not yet replayed (the league arm alone standing low was left unmended); the reason for
  the order is stated for the case it holds in, the two new arms both above the control.
- Every pool run carries its lists' default arms, on LD-126's frozen pool under the same conditions; the first
  judging and the five more repeats are six arms each, about 1 hour 50 minutes, not the 70 minutes for four arms
  of the plan Salem was sent (he is told).
- Salem's word is asked for the whole pool part at once, and what a part not played means is written.
- W5 is at the first judging, as W4.
