import unittest

from physics import CONDITIONS, THRESHOLD, simulate, summarize


class ContactDemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {name: simulate(name)[1] for name in CONDITIONS}

    def test_only_fatigued_run_alerts_before_solved_contact(self):
        fresh, fatigued = [summarize(s) for s in self.runs.values()]
        self.assertIsNotNone(fresh["impact_s"])
        self.assertIsNone(fresh["alert_s"])
        self.assertGreater(fatigued["warning_lead_s"], 0)
        before = [p for p in self.runs["fatigued"]
                  if fatigued["alert_s"] <= p["t_s"] < fatigued["impact_s"]]
        self.assertGreaterEqual(before[0]["alert_score"], THRESHOLD)
        self.assertEqual(before[0]["pad_contact_normal_N"], 0)

    def test_contact_generates_load_spike_and_ankle_load(self):
        for name, samples in self.runs.items():
            with self.subTest(name=name):
                summary = summarize(samples)
                planted_load = next(p["right_foot_ground_contact_N"] for p in samples if p["t_s"] == .45)
                self.assertGreater(planted_load, 0)
                self.assertGreater(summary["impact_window_peak_abs_right_foot_ground_contact_N"],
                                   2 * planted_load)
                self.assertGreater(summary["impact_window_peak_abs_pad_contact_normal_N"], 500)
                self.assertGreater(summary["impact_window_peak_abs_right_knee_external_valgus_moment_Nm"], 10)

    def test_eccentric_proxy_only_counts_lengthening_under_tension(self):
        for samples in self.runs.values():
            self.assertTrue(any(p["right_hamstring_eccentric_proxy_Nm"] > 0 for p in samples))
            for p in samples:
                speed = p["right_knee_flexion_velocity_rad_s"]
                expected = p["right_hamstring_actuator_torque_Nm"] if speed < 0 else 0
                self.assertEqual(p["right_hamstring_eccentric_proxy_Nm"], expected)
                self.assertAlmostEqual(p["right_hamstring_absorbed_power_proxy_W"], expected * -speed)


if __name__ == "__main__":
    unittest.main()
