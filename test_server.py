import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from server import MatchdayContext, ScoreRequest, WhatIfRequest, app, apply_context, score_gpu
from simulate_what_if import simulate


class BillableAccessTests(unittest.IsolatedAsyncioTestCase):
    async def check_access(self, peer, expected, *, host="localhost", headers=None):
        transport = httpx.ASGITransport(app=app, client=(peer, 12345))
        player = {"player_id": 43, "risk_score": 60}
        async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}") as client:
            for path, body, result in [
                ("/api/score-gpu", {"player_kinematics": []}, {"scores": []}),
                ("/api/what-if", {"player": player, "scenario": "sub_now"}, simulate(player, "sub_now")),
            ]:
                with self.subTest(path=path, peer=peer), patch("server.remote", return_value=result) as remote:
                    response = await client.post(path, json=body, headers=headers)
                    self.assertEqual(response.status_code, expected)
                    self.assertEqual(remote.call_count, int(expected == 200))

    async def test_only_direct_local_requests_by_default(self):
        with patch("server.TRUSTED_PROXY_IP", None):
            await self.check_access("127.0.0.1", 200, headers={"Origin": "http://localhost"})
            await self.check_access("192.0.2.1", 403)
            await self.check_access("127.0.0.1", 403, host="demo.example")
            await self.check_access("127.0.0.1", 403, headers={"Origin": "https://other.example"})
            await self.check_access("127.0.0.1", 403, headers={"X-Forwarded-For": "192.0.2.1"})

    async def test_trust_only_configured_proxy_peer(self):
        with patch("server.TRUSTED_PROXY_IP", "10.0.0.5"):
            await self.check_access("10.0.0.5", 200, host="demo.example", headers={"X-Forwarded-For": "192.0.2.1"})
            await self.check_access("192.0.2.1", 403, headers={"X-Forwarded-For": "10.0.0.5"})
            await self.check_access("10.0.0.5", 403, headers={"Sec-Fetch-Site": "cross-site"})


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
