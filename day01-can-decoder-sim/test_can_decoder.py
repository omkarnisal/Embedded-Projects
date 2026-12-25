"""Tests for the CAN decoder sim. Run: python3 -m unittest -v"""

import unittest

from can_decoder import decode, encode, simulate


class TestDecode(unittest.TestCase):
    def test_engine_frame(self):
        # rpm raw 0x2EE0 = 12000 * 0.25 = 3000 rpm; speed 0x3C = 60 km/h;
        # coolant 0x82 = 130 - 40 = 90 degC; throttle 0x7D = 125 * 0.4 = 50%
        data = bytes([0x2E, 0xE0, 0x3C, 0x82, 0x7D, 0x03])
        out = decode(0x0C8, data)
        self.assertEqual(out["rpm"], 3000.0)
        self.assertEqual(out["speed"], 60.0)
        self.assertEqual(out["coolant_temp"], 90.0)
        self.assertEqual(out["throttle"], 50.0)
        self.assertEqual(out["gear"], 3.0)

    def test_battery_signed_current(self):
        # charging current must come back negative (signed 16-bit)
        data = encode(0x1A4, {"pack_voltage": 360.0, "current": -25.0, "soc": 80.0})
        out = decode(0x1A4, data)
        self.assertEqual(out["pack_voltage"], 360.0)
        self.assertEqual(out["current"], -25.0)
        self.assertEqual(out["soc"], 80.0)

    def test_unknown_id_rejected(self):
        with self.assertRaises(ValueError):
            decode(0x7FF, bytes(8))

    def test_wrong_dlc_rejected(self):
        with self.assertRaises(ValueError):
            decode(0x0C8, bytes(4))

    def test_simulated_frames_all_decode(self):
        for tick in range(5):
            for can_id, data in simulate(tick * 0.5):
                values = decode(can_id, data)
                self.assertTrue(values)

    def test_roundtrip_tpms(self):
        values = {
            "pressure_fl": 233.41,
            "pressure_fr": 231.03,
            "pressure_rl": 228.29,
            "pressure_rr": 206.0,
        }
        out = decode(0x2F0, encode(0x2F0, values))
        for key, expected in values.items():
            self.assertAlmostEqual(out[key], expected, delta=1.4)


if __name__ == "__main__":
    unittest.main()
