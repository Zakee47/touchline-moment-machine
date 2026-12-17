import json
import math
import random
import sys


SCENARIOS = {
    "keep_on_10m": "Review workload and symptoms before deciding on another 10 minutes.",
    "sub_now": "This removes projected on-pitch load, not underlying injury risk.",
    "manage_load": "This models reduced high-speed work; review feasibility with staff.",
    "tough_tackle_risk": "If a suspected contact event occurs, confirm on video and have staff assess the player and symptoms.",
}
TRIALS = 512
HORIZON = 15


def simulate(player, scenario):
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    initial = float(player["risk_score"])
    if not math.isfinite(initial) or not 0 <= initial <= 100:
        raise ValueError("risk_score must be between 0 and 100")
    rng = random.Random(2017461)
    impact_rng = random.Random(406)
    baseline = [initial] + [0.0] * HORIZON
    alternative = baseline.copy()
    for _ in range(TRIALS):
        current = counterfactual = initial
        impact_minute = impact_rng.randint(1, 10) if scenario == "tough_tackle_risk" else None
        for minute in range(1, HORIZON + 1):
            effort = max(0.0, rng.gauss(6.0 + initial / 20, 3.5))
            scale = 0 if scenario == "sub_now" or (scenario == "keep_on_10m" and minute > 10) else (
                0.55 if scenario == "manage_load" else 1
            )
            current = min(100, current * 0.90 + effort)
            impulse = max(0, impact_rng.gauss(16 + initial * 0.16, 5)) if minute == impact_minute else 0
            counterfactual = min(100, counterfactual * (0.72 if scale == 0 else 0.90) + effort * scale + impulse)
            baseline[minute] += current / TRIALS
            alternative[minute] += counterfactual / TRIALS
    return {
        "scenario": scenario,
        "baseline_curve": [round(value, 1) for value in baseline],
        "counterfactual_curve": [round(value, 1) for value in alternative],
        "peak_risk_delta": round(max(baseline[1:]) - max(alternative[1:]), 1),
        "clinical_recommendation": SCENARIOS[scenario] + " Heuristic simulation only.",
    }


if __name__ == "__main__":
    print(json.dumps(simulate(json.loads(sys.argv[1]), sys.argv[2]), allow_nan=False))
