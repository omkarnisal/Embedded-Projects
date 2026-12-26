import math, unittest
from foc_sim import clarke, park, inv_park, inv_clarke, simulate, Motor

class TestTransforms(unittest.TestCase):
    def test_clarke_park_roundtrip(self):
        a, b, c = 1.2, -0.4, -0.8
        alpha, beta = clarke(a, b, c)
        a2, b2, c2 = inv_clarke(alpha, beta)
        for x, y in [(a, a2), (b, b2), (c, c2)]:
            self.assertAlmostEqual(x, y, places=9)
    def test_park_aligns_with_rotor(self):
        # current vector pointing along rotor flux -> all d, no q
        theta = 0.7
        d, q = park(math.cos(theta), math.sin(theta), theta)
        self.assertAlmostEqual(d, 1.0, places=9)
        self.assertAlmostEqual(q, 0.0, places=9)
    def test_phase_currents_sum_zero(self):
        rows = simulate(seconds=0.3)
        for r in rows[::20]:
            self.assertAlmostEqual(r["ia"]+r["ib"]+r["ic"], 0.0, places=3)

class TestDrive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = simulate(target_rpm=3000.0)
    def at(self, t):
        return min(self.rows, key=lambda r: abs(r["t"]-t))
    def test_reaches_target_speed(self):
        self.assertAlmostEqual(self.at(0.55)["rpm"], 3000, delta=60)
    def test_id_held_at_zero(self):
        # FOC signature: flux current ~0, all current makes torque
        for r in self.rows:
            if r["t"] > 0.2:
                self.assertLess(abs(r["id"]), 0.15)
    def test_load_causes_dip_then_recovers(self):
        dip = min(r["rpm"] for r in self.rows if 0.6 < r["t"] < 0.85)
        self.assertLess(dip, 2950)                       # load actually bites
        self.assertAlmostEqual(self.at(1.15)["rpm"], 3000, delta=60)  # PI recovers
    def test_iq_supplies_load_torque(self):
        r = self.at(1.15)
        expected_iq = (0.12 + Motor().B*r["rpm"]*2*math.pi/60) / Motor().kt
        self.assertAlmostEqual(r["iq"], expected_iq, delta=0.25)
    def test_voltage_within_bus(self):
        vmax = Motor().vbus/math.sqrt(3)
        for r in self.rows:
            self.assertLessEqual(max(abs(r["va"]), abs(r["vb"]), abs(r["vc"])), vmax+0.01)

if __name__ == "__main__":
    unittest.main()
