import argparse
import csv
import json
import math
from collections import defaultdict, deque
from pathlib import Path

from load_model import MODEL_LABEL, TIERS, number, score_row


FPS = 10
BASELINE_FIELDS = (
    "psv99", "sprint_count_full_all", "highdecel_count_full_all",
    "total_distance_full_all", "minutes_full_all",
)


class PlayerMotion:
    def __init__(self):
        self.positions = deque(maxlen=6)
        self.efforts = deque()
        self.totals = [0.0, 0.0, 0]
        self.speed = None
        self.hard_decel = False

    def update(self, frame, x, y, detected):
        while self.efforts and self.efforts[0][0] <= frame - 60 * FPS:
            for index, value in enumerate(self.efforts.popleft()[1:]):
                self.totals[index] -= value
        if not detected or (self.positions and frame != self.positions[-1][0] + 1):
            self.positions.clear()
            self.speed = None
            self.hard_decel = False
        if not detected:
            return None
        self.positions.append((frame, x, y))
        if len(self.positions) < self.positions.maxlen:
            return None
        _, first_x, first_y = self.positions[0]
        speed = math.hypot(x - first_x, y - first_y) * FPS / (len(self.positions) - 1)
        if speed > 13:
            self.positions.clear()
            self.speed = None
            self.hard_decel = False
            return None
        previous_speed, self.speed = self.speed, speed if self.speed is None else 0.3 * speed + 0.7 * self.speed
        if previous_speed is None:
            return None
        speed = self.speed
        acceleration = (speed - previous_speed) * FPS
        hard_decel = acceleration < -3.0
        distance = speed / FPS
        hsr = distance if speed > 5.5 else 0.0
        sprint = distance if speed > 7.0 else 0.0
        decel_event = int(hard_decel and not self.hard_decel)
        self.hard_decel = hard_decel
        self.efforts.append((frame, hsr, sprint, decel_event))
        for index, value in enumerate((hsr, sprint, decel_event)):
            self.totals[index] += value
        return {
            "speed": speed, "acceleration": acceleration, "distance_m": distance,
            "hsr_distance_m": hsr, "sprint_distance_m": sprint,
            "hard_decel_events": decel_event, "hsr_distance_60s": max(0, self.totals[0]),
            "sprint_distance_60s": max(0, self.totals[1]), "hard_decels_60s": self.totals[2],
        }


def read_baselines(path):
    result = {}
    with path.open(newline="") as source:
        for row in csv.DictReader(source):
            result[(int(row["player_id"]), int(row["team_id"]))] = {
                field: number(row[field]) if row[field] else None for field in BASELINE_FIELDS
            }
    return result


def track_match(tracking_path, match, baselines):
    timeline = {}
    next_tick = 0
    for period in match["match_periods"]:
        timeline[period["period"]] = next_tick, period["start_frame"]
        next_tick += period["end_frame"] - period["start_frame"] + 1
    roster = {
        p["id"]: {
            "id": p["id"], "name": p["short_name"], "team_id": p["team_id"],
            "number": p["number"], "role": p["player_role"]["name"],
            "starter": p["start_time"] == "00:00:00", "playing_time": p["playing_time"],
            "season_baselines": baselines.get((p["id"], p["team_id"])),
        }
        for p in match["players"]
    }
    motion = defaultdict(PlayerMotion)
    minutes = {}
    peaks = {}
    playback = []
    with tracking_path.open() as source:
        for line in source:
            record = json.loads(line)
            period = record["period"]
            if period not in timeline:
                continue
            frame = record["frame"]
            period_tick, start = timeline[period]
            t = (period_tick + frame - start) / FPS
            minute = int((frame - start) / FPS // 60) + (45 if period == 2 else 0)
            render = (frame - start) % 5 == 0
            player_rows = []
            for player in record["player_data"]:
                player_id, x, y = player["player_id"], player["x"], player["y"]
                if player_id not in roster or x is None or y is None:
                    continue
                stats = motion[period, player_id].update(frame, x, y, player["is_detected"])
                summary = minutes.setdefault((period, minute, player_id), {
                    "p": period, "minute": minute, "player_id": player_id,
                    "tracking_samples": 0, "kinematic_samples": 0,
                    "distance_m": 0.0, "hsr_distance_m": 0.0, "sprint_distance_m": 0.0,
                    "hard_decel_events": 0, "top_speed": 0.0, "peak_acceleration": 0.0,
                    "peak_deceleration": 0.0, "peak": None,
                })
                summary["tracking_samples"] += 1
                if stats is not None:
                    row = {"player_id": player_id, **(roster[player_id]["season_baselines"] or {}), **stats}
                    score = score_row(row)
                    summary["kinematic_samples"] += 1
                    for field in ("distance_m", "hsr_distance_m", "sprint_distance_m", "hard_decel_events"):
                        summary[field] += stats[field]
                    summary["top_speed"] = max(summary["top_speed"], stats["speed"])
                    summary["peak_acceleration"] = max(summary["peak_acceleration"], stats["acceleration"])
                    summary["peak_deceleration"] = min(summary["peak_deceleration"], stats["acceleration"])
                    if summary["peak"] is None or summary["peak"]["risk_score"] < score["risk_score"]:
                        summary["peak"] = score
                    peak_key = period, int(t)
                    if render and (peak_key not in peaks or peaks[peak_key]["risk_score"] < score["risk_score"]):
                        peaks[peak_key] = {
                            **score, "t": t, "p": period, "timestamp": record["timestamp"],
                            "player_name": roster[player_id]["name"],
                            "kinematics": {k: round(v, 3) if isinstance(v, float) else v for k, v in row.items()},
                        }
                if render:
                    sample = [player_id, round(x, 2), round(y, 2)]
                    if stats is None:
                        sample.extend([None, None, None])
                    else:
                        # Match SoccerTrack's layout: positions 6–7 are optional video coordinates.
                        metrics = [round(stats[k], 7) for k in (
                            "acceleration", "hsr_distance_60s", "sprint_distance_60s", "hard_decels_60s",
                        )]
                        sample.extend([round(stats["speed"], 7), score["risk_score"], score["tier"],
                                       None, None, metrics])
                    player_rows.append(sample)
            if render:
                ball = record["ball_data"]
                playback.append({"t": t, "p": period, "ball": [ball[k] for k in ("x", "y", "z")], "players": player_rows})
    moments = []
    for peak in sorted(peaks.values(), key=lambda row: (-row["risk_score"], row["t"])):
        if peak["risk_score"] > 0 and all(abs(previous["t"] - peak["t"]) >= 20 for previous in moments):
            moments.append(peak)
            if len(moments) == 5:
                break
    return playback, {
        "match": {k: match[k] for k in (
            "id", "date_time", "home_team_score", "away_team_score", "pitch_length", "pitch_width", "match_periods", "home_team_side",
        )},
        "teams": {"home": match["home_team"], "away": match["away_team"]},
        "players": list(roster.values()),
        "risk_model": MODEL_LABEL,
        "risk_tiers": [{"tier": tier, "label": label, "min": lower, "max": upper} for tier, label, lower, upper, _ in TIERS],
        "minute_stats": [
            {key: round(value, 3) if isinstance(value, float) else value for key, value in minutes[index].items()}
            for index in sorted(minutes)
        ],
        "key_moments": sorted(moments, key=lambda row: row["t"]),
    }


def main():
    parser = argparse.ArgumentParser(description="Generate compact 3D playback and a workload summary.")
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent / "data")
    parser.add_argument("--match-id", type=int, default=2017461)
    args = parser.parse_args()
    data = args.data
    match = json.loads((data / f"{args.match_id}_match.json").read_text())
    baselines = read_baselines(data / "aggregates/aus1league_physicalaggregates_20242025.csv")
    playback, summary = track_match(data / f"{args.match_id}_tracking_extrapolated.jsonl", match, baselines)
    for filename, value in (("playback_frames.json", playback), ("match_summary.json", summary)):
        with (data / filename).open("w") as target:
            json.dump(value, target, separators=(",", ":"), allow_nan=False)
    print(f"{len(playback)} playback frames, {len(summary['minute_stats'])} player-minutes, {len(summary['key_moments'])} key moments")
    for peak in summary["key_moments"]:
        print(f"{peak['timestamp']} p{peak['p']} {peak['player_name']}: {peak['risk_score']} ({peak['tier_label']})")


if __name__ == "__main__":
    main()
