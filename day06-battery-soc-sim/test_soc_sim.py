import unittest
from soc_sim import ocv_from_soc, soc_from_ocv, Cell, run


class TestSocSim(unittest.TestCase):
    def test_ocv_endpoints(self):
        self.assertAlmostEqual(ocv_from_soc(0), 3.00)
        self.assertAlmostEqual(ocv_from_soc(100), 4.20)

    def test_ocv_roundtrip(self):
        for soc in (5, 25, 50, 75, 95):
            self.assertAlmostEqual(soc_from_ocv(ocv_from_soc(soc)), soc, delta=0.5)

    def test_flat_middle_amplifies_voltage_error(self):
        # 20 mV error near 50% (flat) moves SOC more than near 95% (steep)
        mid = abs(soc_from_ocv(ocv_from_soc(50) + 0.02) - 50)
        top = abs(soc_from_ocv(ocv_from_soc(95) + 0.02) - 95)
        self.assertGreater(mid, top)

    def test_discharge_lowers_soc_and_voltage_sags(self):
        c = Cell(soc=80)
        v = c.step(100.0, 360.0)  # 10 Ah of 50 Ah = 20%
        self.assertAlmostEqual(c.soc, 60.0, delta=0.1)
        self.assertLess(v, ocv_from_soc(60))  # IR sag under load

    def test_regen_raises_soc(self):
        c = Cell(soc=50)
        c.step(-50.0, 360.0)
        self.assertGreater(c.soc, 50)

    def test_unbiased_coulomb_tracks_truth(self):
        rows = run(sensor_bias_a=0.0)
        self.assertAlmostEqual(rows[-1]["coulomb"], rows[-1]["true_soc"], delta=0.5)

    def test_biased_coulomb_drifts(self):
        rows = run(sensor_bias_a=2.0)
        drift = rows[-1]["true_soc"] - rows[-1]["coulomb"]
        self.assertGreater(drift, 1.5)  # reads low, keeps drifting

    def test_fused_recovers_at_rest(self):
        rows = run(sensor_bias_a=2.0)
        err_fused = abs(rows[-1]["fused"] - rows[-1]["true_soc"])
        err_coulomb = abs(rows[-1]["coulomb"] - rows[-1]["true_soc"])
        self.assertLess(err_fused, err_coulomb)
        self.assertLess(err_fused, 1.0)

    def test_bigger_bias_bigger_drift(self):
        small = run(sensor_bias_a=1.0)[-1]
        big = run(sensor_bias_a=4.0)[-1]
        self.assertGreater(small["true_soc"] - small["coulomb"], 0)
        self.assertGreater(big["true_soc"] - big["coulomb"],
                           small["true_soc"] - small["coulomb"])


if __name__ == "__main__":
    unittest.main()
