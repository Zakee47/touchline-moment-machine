"""Build the paired replay from the opening SoccerTrack drone clip (LGPL-3.0)."""
import ast
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from load_model import score_row


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/soccertrack"
FPS = 29.97
WINDOW = 15


def read_tracks():
    with (SOURCE / "D_20220220_1_0000_0030.csv").open() as file:
        reader = csv.reader(file)
        teams, ids, attrs, _ = [next(reader) for _ in range(4)]
        rows = np.array(list(reader), dtype=float)
    assert attrs[1:5] == ["bb_height", "bb_left", "bb_top", "bb_width"]
    assert np.array_equal(rows[:, 0], np.arange(1, 901)) and teams[-1] == "BALL"
    players = []
    for team, track in zip(teams[1:-4:4], ids[1:-4:4]):
        side = "White" if team == "0" else "Blue"
        players.append(dict(id=100 * (int(team) + 1) + int(track), number=int(track),
                            team_id=int(team), name=f"{side} {track}", role="Track ID · not shirt number"))
    boxes = rows[:, 1:].reshape(len(rows), -1, 4)
    pixels = boxes[:, :, [1, 2]] + boxes[:, :, [3, 0]] / 2
    keypoints = json.loads((SOURCE / "drone_keypoints.json").read_text())
    image = np.array(list(keypoints.values()))
    pitch = np.array([ast.literal_eval(pair) for pair in keypoints])
    transform, _ = cv2.findHomography(image, pitch, cv2.RANSAC, 1)
    # Both axes point away from the camera's image axes in the supplied calibration.
    positions = [52.5, 34] - cv2.perspectiveTransform(pixels, transform)
    return players, positions, pixels / [3840, 2160]


def build():
    players, positions, pixels = read_tracks()
    speed = np.full(positions.shape[:2], np.nan)
    speed[WINDOW:] = np.linalg.norm(positions[WINDOW:] - positions[:-WINDOW], axis=2) * FPS / WINDOW
    accel = np.full_like(speed, np.nan)
    accel[WINDOW:] = (speed[WINDOW:] - speed[:-WINDOW]) * FPS / WINDOW
    assert np.nanmax(speed[:, :-1]) < 13
    # The clip is shorter than a minute; all effort totals start at kickoff.
    high = np.cumsum(np.where(speed > 5.5, speed / FPS, 0), axis=0)
    sprint = np.cumsum(np.where(speed > 7, speed / FPS, 0), axis=0)
    braking = accel < -3
    stops = np.cumsum(braking & ~np.roll(braking, 1, axis=0), axis=0)
    frames, candidates = [], []
    for i, points in enumerate(positions):
        t = i / FPS
        frame = dict(t=t, p=1, players=[], ball=[*points[-1].round(3), None])
        for j, player in enumerate(players):
            pid = player["id"]
            v = round(float(speed[i, j]), 3) if i >= WINDOW else None
            stats = None
            if i >= 2 * WINDOW:
                stats = [round(float(a[i, j]), 3) for a in (accel, high, sprint)] + [int(stops[i, j])]
                row = dict(player_id=pid, speed=v, acceleration=stats[0], hsr_distance_60s=stats[1],
                           sprint_distance_60s=stats[2], hard_decels_60s=stats[3])
                score = score_row(row)
                stats.append(score["anatomical_strain"])
                if 1.5 <= t < 29:
                    candidates.append(dict(**score, t=t, timestamp=f"00:00:{int(t):02}",
                                           player_name=player["name"], kinematics=row))
            frame["players"].append([pid, *points[j].round(3), v, score["risk_score"] if stats else None,
                                     score["tier"] if stats else None, *pixels[i, j].round(6), stats])
        frames.append(frame)
    moments = []
    for event in sorted(candidates, key=lambda e: -e["risk_score"]):
        if all(abs(m["t"] - event["t"]) >= 3.5 for m in moments):
            moments.append(event)
        if len(moments) == 5:
            break
    summary = dict(players=players, match={}, minute_stats=[], teams={"home": {"id": 0}, "away": {"id": 1}},
                   key_moments=sorted(moments, key=lambda e: e["t"]), fps=FPS)
    return dict(summary=summary, frames=frames)


if __name__ == "__main__":
    data = build()
    (ROOT / "web/public/soccertrack/clip.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
    for m in data["summary"]["key_moments"]:
        print(m["timestamp"], m["player_name"], m["risk_score"], m["kinematics"])
