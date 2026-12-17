import math


MODEL_LABEL = "Heuristic workload flag, not an injury probability or diagnosis"
TIERS = (
    (1, "Nominal", 0, 34, "Continue routine workload monitoring."),
    (2, "Elevated", 35, 59, "Monitor repeated intense efforts and check player feedback."),
    (3, "High", 60, 79, "Review recent efforts and player feedback with staff."),
    (4, "Critical Red-Zone", 80, 100, "Prioritize staff review; verify tracking and check for symptoms."),
)
ANATOMY_WEIGHTS = {
    "hamstring": (0.35, 0.20, 0.05, 0.15, 0.20, 0.05),
    "calf": (0.25, 0.30, 0.05, 0.25, 0.10, 0.05),
    "knee_acl": (0.20, 0.05, 0.40, 0.05, 0.05, 0.25),
}


def number(value, default=0.0):
    if value is None or value == "":
        return default
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Kinematics and baselines must be finite")
    return value


def load_features(row):
    def unit(value):
        return max(0.0, min(1.0, value))

    speed = number(row.get("speed"))
    accel = number(row.get("acceleration"))
    psv = number(row.get("psv99"), 28.8) / 3.6
    minutes = max(number(row.get("minutes_full_all"), 90), 1)
    high_decel_rate = number(row.get("highdecel_count_full_all"), 15) / minutes
    sprint_rate = number(row.get("sprint_count_full_all"), 9) / minutes
    distance_rate = number(row.get("total_distance_full_all"), 9600) / minutes
    return (
        unit(speed / max(5.5, psv)),
        unit(accel / 5.0),
        unit(-accel / 5.0),
        unit(number(row.get("hsr_distance_60s")) / max(50, distance_rate * 0.8)),
        unit(number(row.get("sprint_distance_60s")) / max(18, sprint_rate * 220)),
        unit(number(row.get("hard_decels_60s")) / max(2, high_decel_rate * 14)),
    )


def impact_features(row):
    acceleration = row.get("acceleration")
    lateral = row.get("cut_acceleration")
    distance = row.get("nearest_opponent_m")
    distance = None if distance is None else number(distance)
    if distance is not None and distance < 0:
        raise ValueError("Opponent distance must be nonnegative")
    lateral = None if lateral is None else number(lateral)
    if lateral is not None and lateral < 0:
        raise ValueError("Cut acceleration must be nonnegative")
    return (
        max(0, min(1, -number(acceleration) / 6)),
        max(0, min(1, number(lateral) / 7)),
        0 if distance is None else max(0, min(1, 1 - distance / 3)),
        acceleration is not None or lateral is not None,
        distance,
    )


def risk_tier(score):
    return next(tier for tier in reversed(TIERS) if score >= tier[2])


def format_score(player_id, anatomical_scores):
    anatomy = {key: int(value * 100 + 0.5) for key, value in zip(ANATOMY_WEIGHTS, anatomical_scores)}
    score = max(anatomy.values())
    tier, label, _, _, alert = risk_tier(score)
    return {
        "player_id": player_id,
        "risk_score": score,
        "tier": tier,
        "tier_label": label,
        "anatomical_strain": anatomy,
        "clinical_alert": alert,
    }


def score_row(row):
    features = load_features(row)
    return format_score(
        row["player_id"],
        [sum(f * w for f, w in zip(features, weights)) for weights in ANATOMY_WEIGHTS.values()],
    )
