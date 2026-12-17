import json
import tempfile
import unittest
from pathlib import Path

from load_model import impact_features, risk_tier, score_row
from preprocess_match import PlayerMotion, track_match
from simulate_what_if import HORIZON, simulate


class LoadTests(unittest.TestCase):
    def test_impact_features_keep_missing_inputs_distinct_and_validate_values(self):
        self.assertEqual(impact_features({}), (0, 0, 0, False, None))
        self.assertEqual(impact_features({"acceleration": -6, "cut_acceleration": 3.5, "nearest_opponent_m": 1.5}),
                         (1, 0.5, 0.5, True, 1.5))
        with self.assertRaisesRegex(ValueError, "Opponent distance"):
            impact_features({"nearest_opponent_m": -1})

    def test_tier_limits(self):
        self.assertEqual([risk_tier(score)[0] for score in (0, 34, 35, 59, 60, 79, 80, 100)], [1, 1, 2, 2, 3, 3, 4, 4])

    def test_acute_load_fuses_anatomical_scores(self):
        result = score_row({"player_id": 42, "speed": 8, "acceleration": 5, "hsr_distance_60s": 150, "sprint_distance_60s": 80})
        self.assertEqual(result["risk_score"], max(result["anatomical_strain"].values()))
        self.assertEqual(result["tier"], 4)

    def test_missing_optional_features_default_to_zero(self):
        self.assertEqual(score_row({"player_id": 42})["risk_score"], 0)

    def test_bad_input_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            score_row({"player_id": 42, "speed": float("nan")})


class PreprocessTests(unittest.TestCase):
    def test_kinematics_warm_up_and_reject_gaps(self):
        motion = PlayerMotion()
        for frame in range(6):
            self.assertIsNone(motion.update(frame, 0.8 * frame, 0, True))
        stats = motion.update(6, 4.8, 0, True)
        self.assertAlmostEqual(stats["speed"], 8)
        self.assertAlmostEqual(stats["sprint_distance_m"], 0.8)
        self.assertIsNone(motion.update(7, 8, 0, False))
        self.assertIsNone(motion.update(9, 20, 0, True))

    def test_playback_and_summary(self):
        match = {
            "id": 1, "date_time": "2025-01-01", "home_team_score": 0, "away_team_score": 0,
            "pitch_length": 105, "pitch_width": 68, "home_team_side": ["left_to_right"],
            "home_team": {"id": 10}, "away_team": {"id": 20},
            "match_periods": [{"period": 1, "start_frame": 0, "end_frame": 10}],
            "players": [{
                "id": 42, "number": 8, "short_name": "Player", "team_id": 10,
                "start_time": "00:00:00", "player_role": {"name": "Midfielder"}, "playing_time": {},
            }],
        }
        frames = [{
            "frame": n, "timestamp": f"00:00:0{n / 10:.2f}", "period": 1, "ball_data": {"x": 0, "y": 0, "z": 0},
            "player_data": [{"player_id": 42, "x": n * 0.8, "y": 0, "is_detected": True}],
        } for n in range(11)]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tracking.jsonl"
            path.write_text("\n".join(json.dumps(frame) for frame in frames))
            playback, summary = track_match(path, match, {(42, 10): {"psv99": 28.8}})
            self.assertEqual([frame["t"] for frame in playback], [0.0, 0.5, 1.0])
            self.assertEqual(playback[0]["players"][0][3:], [None, None, None])
            self.assertEqual(playback[-1]["players"][0][:4], [42, 8.0, 0, 8.0])
            sample = playback[-1]["players"][0]
            self.assertEqual(sample[8], [0, 4, 4, 0])
            accel, hsr, sprint, brakes = sample[8]
            rescored = score_row(dict(player_id=42, psv99=28.8, speed=sample[3], acceleration=accel,
                                      hsr_distance_60s=hsr, sprint_distance_60s=sprint, hard_decels_60s=brakes))
            self.assertEqual(sample[4], rescored["risk_score"])
            self.assertEqual(summary["players"][0]["season_baselines"], {"psv99": 28.8})
            self.assertEqual(summary["minute_stats"][0]["kinematic_samples"], 5)
            self.assertEqual(summary["key_moments"][0]["player_id"], 42)
            path.write_text("")
            playback, summary = track_match(path, match, {})
            self.assertEqual((playback, summary["key_moments"], summary["minute_stats"]), ([], [], []))
            path.write_text("not-json")
            with self.assertRaises(json.JSONDecodeError):
                track_match(path, match, {})


class SimulationTests(unittest.TestCase):
    def test_tough_tackle_increases_projected_peak_without_changing_baseline(self):
        result = simulate({"risk_score": 85}, "tough_tackle_risk")
        control = simulate({"risk_score": 85}, "manage_load")
        self.assertEqual(result["baseline_curve"], control["baseline_curve"])
        self.assertEqual(result["counterfactual_curve"][0], 85)
        self.assertLess(result["peak_risk_delta"], 0)

    def test_scenario_interventions(self):
        continued, managed, subbed = (simulate({"risk_score": 78}, case) for case in ("keep_on_10m", "manage_load", "sub_now"))
        baseline = continued["baseline_curve"]
        self.assertEqual(len(baseline), HORIZON + 1)
        self.assertEqual(baseline[:11], continued["counterfactual_curve"][:11])
        self.assertLess(continued["counterfactual_curve"][-1], baseline[-1])
        self.assertLess(managed["counterfactual_curve"][1], baseline[1])
        self.assertLess(subbed["counterfactual_curve"][1], managed["counterfactual_curve"][1])
        self.assertGreater(subbed["peak_risk_delta"], 0)

    def test_empty_payload_rejected(self):
        with self.assertRaises(KeyError):
            simulate({}, "sub_now")

    def test_bad_input_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown scenario"):
            simulate({"risk_score": 50}, "invalid")
        with self.assertRaisesRegex(ValueError, "between 0 and 100"):
            simulate({"risk_score": 110}, "sub_now")


if __name__ == "__main__":
    unittest.main()
