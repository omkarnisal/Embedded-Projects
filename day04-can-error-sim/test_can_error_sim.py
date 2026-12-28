import unittest

from can_error_sim import (
    BUS_OFF, ERROR_ACTIVE, ERROR_PASSIVE, CanNode,
    RECOVERY_BITS_PER_GROUP, RECOVERY_GROUPS,
)


class TestErrorConfinement(unittest.TestCase):
    def test_starts_error_active(self):
        n = CanNode("ecu")
        self.assertEqual(n.state, ERROR_ACTIVE)
        self.assertEqual((n.tec, n.rec), (0, 0))

    def test_tx_error_adds_eight_success_subtracts_one(self):
        n = CanNode("ecu")
        n.transmit(ok=False)
        self.assertEqual(n.tec, 8)
        n.transmit(ok=True)
        self.assertEqual(n.tec, 7)

    def test_tec_never_below_zero(self):
        n = CanNode("ecu")
        for _ in range(5):
            n.transmit(ok=True)
        self.assertEqual(n.tec, 0)

    def test_error_passive_at_128(self):
        n = CanNode("ecu")
        for _ in range(16):          # 16 * 8 = 128
            n.transmit(ok=False)
        self.assertEqual(n.tec, 128)
        self.assertEqual(n.state, ERROR_PASSIVE)

    def test_bus_off_at_256_and_tx_blocked(self):
        n = CanNode("ecu")
        for _ in range(32):          # 32 * 8 = 256
            n.transmit(ok=False)
        self.assertEqual(n.state, BUS_OFF)
        sent = n.frames_sent
        n.transmit(ok=True)          # cannot send while bus-off
        self.assertEqual(n.frames_sent, sent)
        self.assertEqual(n.tec, 256)

    def test_rx_errors_and_recovery_of_rec(self):
        n = CanNode("ecu")
        for _ in range(130):
            n.receive(ok=False)
        self.assertEqual(n.rec, 130)
        self.assertEqual(n.state, ERROR_PASSIVE)
        n.receive(ok=True)           # REC > 127 drops straight to 127
        self.assertEqual(n.rec, 127)
        self.assertEqual(n.state, ERROR_ACTIVE)

    def test_dominant_bit_during_error_flag_adds_eight_to_rec(self):
        n = CanNode("ecu")
        n.receive(ok=False, dominant_during_error_flag=True)
        self.assertEqual(n.rec, 8)

    def test_bus_off_recovery_needs_full_128x11(self):
        n = CanNode("ecu")
        for _ in range(32):
            n.transmit(ok=False)
        self.assertEqual(n.state, BUS_OFF)
        n.observe_recessive_bits(127 * RECOVERY_BITS_PER_GROUP)
        self.assertEqual(n.state, BUS_OFF)      # not enough yet
        n.observe_recessive_bits(RECOVERY_BITS_PER_GROUP)
        self.assertEqual(n.state, ERROR_ACTIVE)
        self.assertEqual((n.tec, n.rec), (0, 0))
        self.assertEqual(RECOVERY_GROUPS, 128)

    def test_flaky_node_recovers_before_bus_off(self):
        # 1 failure in 9 transmissions: +8 then -8, TEC stays bounded.
        n = CanNode("ecu")
        for _ in range(50):
            n.transmit(ok=False)
            for _ in range(8):
                n.transmit(ok=True)
        self.assertEqual(n.state, ERROR_ACTIVE)
        self.assertLess(n.tec, 128)


if __name__ == "__main__":
    unittest.main()
