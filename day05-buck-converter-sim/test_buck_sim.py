import unittest
from buck_sim import Buck

class TestBuck(unittest.TestCase):
    def test_duty_ideal(self):
        self.assertAlmostEqual(Buck(vin=12, vref=5).duty_ideal(), 5/12, places=6)
    def test_duty_scales_with_vin(self):
        self.assertLess(Buck(vin=24).duty_ideal(), Buck(vin=12).duty_ideal())
    def test_ripple_current_formula(self):
        b = Buck()
        expect = (12-5)*(5/12)/(47e-6*200e3)
        self.assertAlmostEqual(b.ripple_current(), expect, places=6)
    def test_bigger_inductor_less_ripple(self):
        self.assertLess(Buck(inductance=100e-6).ripple_current(),
                        Buck(inductance=22e-6).ripple_current())
    def test_higher_fsw_less_ripple(self):
        self.assertLess(Buck(f_sw=400e3).ripple_voltage(),
                        Buck(f_sw=100e3).ripple_voltage())
    def test_ccm_at_full_load(self):
        self.assertEqual(Buck(r_load=5).mode(), "CCM")
    def test_dcm_at_light_load(self):
        self.assertEqual(Buck(r_load=500).mode(), "DCM")
    def test_closed_loop_settles_at_vref(self):
        h = Buck().simulate(t_end=0.008)
        tail = [v for t, v, i, d in h if t > 0.007]
        self.assertAlmostEqual(sum(tail)/len(tail), 5.0, delta=0.15)
    def test_recovers_from_load_step(self):
        h = Buck().simulate(load_step=(0.006, 2.5))
        tail = [v for t, v, i, d in h if t > 0.009]
        self.assertAlmostEqual(sum(tail)/len(tail), 5.0, delta=0.15)

if __name__ == "__main__":
    unittest.main()
