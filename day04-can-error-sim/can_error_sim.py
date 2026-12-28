"""CAN error confinement sim (ISO 11898-1 fault confinement, simplified).

Day 4 of building in public. Day 1 decoded CAN frames; this one models what
happens when frames keep failing: every node keeps two counters -- TEC
(transmit error counter) and REC (receive error counter) -- and the bus
slowly confines a faulty node so it cannot disturb everyone else.

States
------
error-active : TEC < 128 and REC < 128. Normal node, sends active error
               flags (6 dominant bits) when it spots a bad frame.
error-passive: TEC >= 128 or REC >= 128. Still on the bus, but its error
               flags are passive (recessive) and it waits extra time
               (suspend transmission) before sending again.
bus-off      : TEC >= 256. Node is logically disconnected: it cannot send
               or acknowledge anything. It only rejoins after seeing
               128 occurrences of 11 consecutive recessive bits (i.e. the
               bus looks healthy/idle for long enough), then TEC=REC=0.

Counter rules modelled here (the core of the spec's rules):
  tx error          TEC += 8
  rx error          REC += 1   (dominant bit during error flag: REC += 8)
  successful tx     TEC -= 1   (floor 0)
  successful rx     REC -= 1   (if REC > 0; if REC was >127 it drops to 127)

This is a teaching model, not a full controller: no bit timing, no CRC /
stuff / ACK error taxonomy beyond labels, no arbitration. The counter and
state machine behaviour is the real thing.
"""
from dataclasses import dataclass, field

ERROR_ACTIVE = "error-active"
ERROR_PASSIVE = "error-passive"
BUS_OFF = "bus-off"

PASSIVE_LIMIT = 128
BUS_OFF_LIMIT = 256
RECOVERY_GROUPS = 128        # 128 x 11 recessive bits to leave bus-off
RECOVERY_BITS_PER_GROUP = 11


@dataclass
class CanNode:
    name: str
    tec: int = 0
    rec: int = 0
    recovery_groups_seen: int = 0
    frames_sent: int = 0
    frames_received: int = 0
    errors: int = 0
    history: list = field(default_factory=list)  # (event, tec, rec, state)

    @property
    def state(self) -> str:
        if self.tec >= BUS_OFF_LIMIT:
            return BUS_OFF
        if self.tec >= PASSIVE_LIMIT or self.rec >= PASSIVE_LIMIT:
            return ERROR_PASSIVE
        return ERROR_ACTIVE

    def _log(self, event: str) -> str:
        self.history.append((event, self.tec, self.rec, self.state))
        return self.state

    def transmit(self, ok: bool = True) -> str:
        """Node tries to send a frame. Bus-off nodes cannot send at all."""
        if self.state == BUS_OFF:
            return self._log("tx-blocked (bus-off)")
        if ok:
            self.frames_sent += 1
            self.tec = max(0, self.tec - 1)
            return self._log("tx-ok")
        self.errors += 1
        self.tec += 8
        return self._log("tx-error")

    def receive(self, ok: bool = True, dominant_during_error_flag: bool = False) -> str:
        if self.state == BUS_OFF:
            return self._log("rx-ignored (bus-off)")
        if ok:
            self.frames_received += 1
            if self.rec > 127:
                self.rec = 127
            elif self.rec > 0:
                self.rec -= 1
            return self._log("rx-ok")
        self.errors += 1
        self.rec += 8 if dominant_during_error_flag else 1
        return self._log("rx-error")

    def observe_recessive_bits(self, bits: int) -> str:
        """Feed idle/recessive bits; only matters while bus-off.

        Recovery needs 128 groups of 11 consecutive recessive bits. A
        dominant bit (bus activity / another error) would reset the
        current group in real hardware; here callers pass clean counts.
        """
        if self.state != BUS_OFF:
            return self._log("recessive (not bus-off)")
        self.recovery_groups_seen += bits // RECOVERY_BITS_PER_GROUP
        if self.recovery_groups_seen >= RECOVERY_GROUPS:
            self.tec = 0
            self.rec = 0
            self.recovery_groups_seen = 0
            return self._log("recovered from bus-off")
        return self._log(f"recovering {self.recovery_groups_seen}/{RECOVERY_GROUPS}")


def demo() -> None:
    """A node with a broken transceiver keeps failing to transmit."""
    ecu = CanNode("powertrain-ecu")
    print(f"{ecu.name}: start {ecu.state} tec={ecu.tec} rec={ecu.rec}")
    step = 0
    while ecu.state != BUS_OFF:
        step += 1
        before = ecu.state
        ecu.transmit(ok=False)
        if ecu.state != before or step in (1, 10, 20):
            print(f"  tx error #{step:2d}: tec={ecu.tec:3d} -> {ecu.state}")
    print(f"bus-off after {step} failed transmissions; tx now blocked: "
          f"{ecu.transmit(ok=True)}")
    # Bus goes quiet: 128 x 11 recessive bits and the node rejoins clean.
    ecu.observe_recessive_bits(RECOVERY_GROUPS * RECOVERY_BITS_PER_GROUP)
    print(f"after {RECOVERY_GROUPS}x{RECOVERY_BITS_PER_GROUP} recessive bits: "
          f"{ecu.state} tec={ecu.tec} rec={ecu.rec}")
    # Healthy again: successful frames keep counters at zero.
    for _ in range(5):
        ecu.transmit(ok=True)
        ecu.receive(ok=True)
    print(f"5 good tx/rx later: {ecu.state} tec={ecu.tec} rec={ecu.rec} "
          f"sent={ecu.frames_sent} received={ecu.frames_received}")


if __name__ == "__main__":
    demo()
