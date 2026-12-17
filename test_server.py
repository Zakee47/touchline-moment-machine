import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from server import MatchdayContext, ScoreRequest, WhatIfRequest, apply_context, score_gpu
from simulate_what_if import simulate


class ServerTests(unittest.TestCase):
    def test_score_accepts_empty_and_normal_requests(self):
        with patch("server.remote", return_value={"scores": []}) as remote:
            self.assertEqual(score_gpu(ScoreRequest(player_kinematics=[])), {"scores": []})
            remote.assert_called_with("score_window_gpu", [])
            rows = [{"player_id": 43, "speed": 7}]
            score_gpu(ScoreRequest(player_kinematics=rows))
            remote.assert_called_with("score_window_gpu", rows)

    def test_invalid_input_stays_local(self):
        with patch("server.remote") as remote, self.assertRaises(HTTPException) as error:
            score_gpu(ScoreRequest(player_kinematics=[{"player_id": 43, "speed": "not numeric"}]))
        self.assertEqual(error.exception.status_code, 422)
        remote.assert_not_called()
        with self.assertRaises(ValidationError):
            WhatIfRequest(player={"player_id": 43, "risk_score": 101}, scenario="sub_now")

    def test_context_changes_only_future_projection(self):
        result = simulate({"risk_score": 60}, "manage_load")
        unchanged = apply_context(result, MatchdayContext())
        self.assertEqual(unchanged["baseline_curve"], result["baseline_curve"])
        clinical = apply_context(result, MatchdayContext(clinical_profile="prior_hamstring_bamic2"))
        self.assertEqual(clinical["baseline_curve"], result["baseline_curve"])
        self.assertIn("Synthetic prior hamstring", clinical["clinical_recommendation"])
        changed = apply_context(result, MatchdayContext(pitch_condition="wet_cold", days_since_match="<=3"))
        self.assertEqual(changed["baseline_curve"][0], 60)
        self.assertGreater(changed["baseline_curve"][-1], result["baseline_curve"][-1])
        self.assertTrue(all(0 <= value <= 100 for value in changed["baseline_curve"]))
