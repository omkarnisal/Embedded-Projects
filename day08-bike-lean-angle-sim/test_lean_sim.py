import unittest
from lean_sim import simulate, true_lean, rms, DT


class LeanSimTest(unittest.TestCase):
    def test_profile_shape(self):
        self.assertEqual(true_lean(0), 0.0)
        self.assertAlmostEqual(true_lean(6), 40.0)
        self.assertEqual(true_lean(11), 0.0)
        self.assertTrue(0 < true_lean(3) < 40)

    def test_gyro_bias_drifts(self):
        rows = simulate()
        # +1.5 deg/s over 12 s = ~18 deg of drift, true lean back to 0
        self.assertGreater(rows[-1]["gyro_only"], 12.0)

    def test_no_bias_no_drift(self):
        rows = simulate(gyro_bias=0.0, gyro_noise=0.0)
        self.assertAlmostEqual(rows[-1]["gyro_only"], 0.0, delta=1.0)

    def test_fused_beats_both(self):
        rows = simulate()
        self.assertLess(rms(rows, "fused"), rms(rows, "gyro_only"))
        self.assertLess(rms(rows, "fused"), rms(rows, "accel"))

    def test_fused_returns_to_zero(self):
        rows = simulate()
        self.assertAlmostEqual(rows[-1]["fused"], 0.0, delta=3.0)

    def test_accel_underreads_in_corner(self):
        rows = simulate(accel_noise=0.0)
        mid = [r for r in rows if 5.0 < r["t"] < 7.0]
        avg = sum(r["accel"] for r in mid) / len(mid)
        self.assertLess(avg, 30.0)  # true 40, accel sees ~22

    def test_higher_alpha_less_noise_more_drift(self):
        lo = simulate(alpha=0.90)
        hi = simulate(alpha=0.995)
        self.assertGreater(abs(hi[-1]["fused"]), abs(lo[-1]["fused"]))

    def test_sample_count(self):
        rows = simulate(duration=12.0)
        self.assertEqual(len(rows), int(12.0 / DT) + 1)

    def test_deterministic_seed(self):
        a = simulate(seed=3)
        b = simulate(seed=3)
        self.assertEqual(a[-1]["fused"], b[-1]["fused"])


if __name__ == "__main__":
    unittest.main()
