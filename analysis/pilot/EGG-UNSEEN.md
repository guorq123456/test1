# The two X-list pilots against decks they never trained against (registered 2026-12-07 ~10:30Z, before any game)

EGG.md's result (Salem's PC, 2026-12-07; the record is with the learning-plan thread): at equal CPU on the training
field, the final arm (g3 + prior) is +36.8 ± 4.6 for 龙族 (59.5% against the baseline's 22.7%) and +22.2 ± 4.1 for
皇家护卫 (80.2% against 58.0%). The training field is six bot decks played by mcts:100+plan, which the pilot met in
every generation. This step asks what is left of the gain against decks it never met.

- **Field.** `analysis/pilot/fields/unseen/egg-SWORD-1.txt` and `egg-DRAGON-1.txt`: the files of 2026-11-08
  (PAGE-INSTALL.md, A4) with the hero's line replaced by the X list; the opponents are the bot's 12 lists outside the
  frozen seven, played by mcts:100+plan. None of them was in either pilot's training field.
- **Arms**, each 300 pairs on the same deals against the baseline mcts:100+plan (`svsim.tools.herogate`, 25 pairs an
  opponent), each with one equal-CPU rerun at round(N / ratio) when its in-gate ratio is over 1.08, as the drivers do:
  - final: `mcts:N+plan+setnet=<g3>+netmid+netany+puct=<prior>:2:1`, N = 38 (皇家护卫), 32 (龙族), the equal-CPU N of
    the training field;
  - g3 alone: `mcts:N+plan+setnet=<g3>+netmid+netany`, N = 55 (皇家护卫), 46 (龙族).
  The prior over g3 is the paired difference of the two arms' equal-CPU rows (`analysis/pilot/paired.py`).
- **Seeds.** Inside each deck's bank, clear of everything the chain used or reserves: 皇家护卫 97320000-97320299,
  龙族 97380000-97380299 (pair k plays deal seed + k; both arms and their reruns play the same deals).
- **Machine.** Salem's PC, the clone the pilots were trained in, 22 workers, one deck after the other so the CPU
  ratio is not shared between two gates.
- **Not measured here.** The ladder's information condition (默认猜测) and the period-5 frozen pool, whose members
  play their own strategies; those need the host's tools and are a separate step. No puzzle counts.

## Predictions (before any game)

Precedent, 2026-11-08, five bot heroes, training field → unseen 12: 皇家护卫 +9.2 → +7.0, 巫师 +28.3 → +28.0,
超越者 +12.6 → +4.5, 主教 +15.5 → +2.5, 梦魇 +17.7 → +1.5. The hero whose list the hand-set play could not pilot
(巫师, baseline 27%) kept all of its gain; the others kept between a tenth and three quarters.

- (U1) 龙族, final arm at equal CPU: at least +10: 0.8; at least +20: 0.55. (Its baseline is 22%: most of the gain
  should be the deck's own plan, which does not depend on the opponent.)
- (U2) 皇家护卫, final arm at equal CPU: at least +5: 0.7; at least +10: 0.45.
- (U3) The gain is smaller than on the training field: 龙族 0.75, 皇家护卫 0.8.
- (U4) The prior over g3 on these deals is at least 0 for both: 0.65.

A final arm under +5 on either deck means that deck's pilot learned its six opponents more than its own deck; the
next step for it is then the opponents of training (pool members in place of six bot decks), not more generations.
