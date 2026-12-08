"""Native UI mirror gate. Both sides use Session.start's spec resolver and agent interface."""
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, variance

from ladder import runner

# Decklists selected before seeing any UI results. Keep IDs stable if the live pool moves on.
MEMBERS = ()  # host: the (member id, receipt id) pairs removed (player data)
EXAMPLES = ("rhino", "ramp")


def ui_rows():
    from svsim.cards.decks import build, to_hash
    from svsim.ui.session import DECKS, _deck, level_spec

    from svsim.ui.league_coach import roster
    by_receipt = {row["receipt"]: row["deck"] for row, _ in roster()}
    chosen = []
    def add(name, code, key):
        chosen.append({"ids": [name], "deck": code, "ui_deck_key": key,
                       "strategy": level_spec("normal-frozen", key, key, ai_cards=runner.load_deck(code))})
    for mid, receipt in MEMBERS:
        code = by_receipt[receipt]
        key, _, _ = _deck({"code": code})
        add(mid, code, key)
    for key in EXAMPLES:
        add(key, to_hash(build(DECKS[key][1])), key)
    return chosen


def _play(job):
    from svsim.core.engine import legal_actions, apply, new_game
    from svsim.tools.arena import make_agent

    game_start = time.perf_counter()
    seed = job["seed"]
    cards = [runner.load_deck(deck) for deck in job["decks"]]
    state = new_game(*cards, seed=seed, first=job.get("first", 0))
    if any(spec.startswith("coach:") for spec in job["strategies"]):
        from svsim.ui.league_coach import new_agent
        agents = [new_agent(spec, seed, state) for spec in job["strategies"]]
    else:
        agents = [make_agent(spec, seed) for spec in job["strategies"]]
    trackers = [a.tracker for a in agents if getattr(a, "tracker", None) is not None]
    cpu, wall, decisions = [0, 0], [0, 0], [0, 0]
    while not state.over:
        side = state.active
        actions = legal_actions(state)
        t0 = time.thread_time_ns()
        w0 = time.perf_counter_ns()
        action = agents[side].act(state, actions)
        cpu[side] += time.thread_time_ns() - t0
        wall[side] += time.perf_counter_ns() - w0
        decisions[side] += 1
        if action not in actions:
            raise ValueError(f"illegal action {action!r} in {job['id']}")
        for tracker in trackers:
            tracker.before(state)
        apply(state, action)
        for tracker in trackers:
            tracker.after(state)
    winner = state.winner if state.winner in (0, 1) else None
    return {**job, "result": "normal" if winner is not None else "draw",
            "winner": winner, "decisions": decisions, "game_elapsed_s": time.perf_counter() - game_start,
            "steps": [(i, t, wall[i] // 1000) for i, t in enumerate(cpu)], "cpu_unit": "thread_ns"}


def play_ui_jobs(jobs, log_path, workers):
    # Workers run the same offline engine and factory as the page's CPython server.
    with log_path.open("x", encoding="utf-8") as output, ProcessPoolExecutor(max_workers=workers, initializer=runner._limit, initargs=(None,)) as pool:
        for result in pool.map(_play, jobs, chunksize=1):
            output.write(json.dumps(result, separators=(",", ":")) + "\n")
            output.flush()


def add_intervals(report, path):
    # Approximate paired SE for description; the primary gate uses a distribution-free lower bound.
    rows = report["opponents"]
    if any(r["anomalies"] or r["complete_pairs"] != report["requested_pairs"] for r in rows):
        return  # Descriptive intervals cannot count partial pairs or engine/strategy failures.
    overall_variance = 0.0
    weight_squares = 0.0
    data = {}
    totals = [[0, 0, 0], [0, 0, 0]]
    durations = []
    for line in path.read_text(encoding="utf-8").splitlines():
        game = json.loads(line)
        if "decisions" in game:
            durations.append(game["game_elapsed_s"])
            for seat, cpu_ns, wall_us in game["steps"]:
                role = int(seat != game["labels"]["candidate_seat"])
                totals[role][0] += game["decisions"][seat]
                totals[role][1] += cpu_ns
                totals[role][2] += wall_us
        key = (game["labels"]["opponent"], game["seed"])
        data[key] = data.get(key, 0) + (.5 if game["winner"] is None else float(game["winner"] == game["labels"]["candidate_seat"])) / 2
    def bounds(rate, v):
        width = 1.96 * math.sqrt(v)
        return [max(0., rate - width), min(1., rate + width)]
    for row in rows:
        scores = [s for (mid,_),s in data.items() if mid == row["opponent"]]
        if len(scores) < 2:
            return
        v = variance(scores) / len(scores)
        row["paired_95_approx"] = bounds(row["score"], v)
        radius = math.sqrt(math.log(40) / (2 * len(scores)))
        row["paired_95_distribution_free"] = [max(0., row["score"] - radius), min(1., row["score"] + radius)]
        overall_variance += v / len(rows)**2
        weight_squares += 1 / (len(scores) * len(rows)**2)
    rate = mean(row["score"] for row in rows)
    radius = math.sqrt(math.log(40) * weight_squares / 2)
    report["equal_weight"] = {
        "score": rate, "paired_95_approx": bounds(rate, overall_variance),
        "paired_95_distribution_free": [max(0., rate - radius), min(1., rate + radius)]
    }
    if durations:
        report["timing"] = {"mean_game_wall_s": mean(durations)}
        for role, (count, cpu_ns, wall_us) in zip(("candidate", "opponent"), totals):
            report["timing"][role] = {"decisions": count, "mean_cpu_ms": cpu_ns / count / 1e6,
                                       "mean_wall_ms": wall_us / count / 1e3}
