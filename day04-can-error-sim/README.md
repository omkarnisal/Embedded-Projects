# day 4 — CAN error handling / bus-off sim

Day 1 decoded raw CAN frames. This one models the other half of CAN: what
happens when a node's frames keep failing, and how the bus protects itself
from one broken ECU.

Every CAN node keeps two counters (ISO 11898-1 fault confinement):

- **TEC** — transmit error counter. `+8` per failed transmission, `-1` per
  successful one.
- **REC** — receive error counter. `+1` per bad frame received (`+8` if a
  dominant bit shows up during the error flag), `-1` per good frame
  (dropping straight to 127 if it was above that).

And three states driven by those counters:

| State | Condition | Behaviour |
|---|---|---|
| error-active | TEC < 128 and REC < 128 | normal node, active error flags |
| error-passive | TEC ≥ 128 or REC ≥ 128 | passive error flags, waits before re-sending |
| bus-off | TEC ≥ 256 | logically disconnected; rejoins only after 128×11 recessive bits |

So a node with a dead transceiver needs 32 straight failed transmissions
(32 × 8 = 256) to get itself thrown off the bus — and a flaky node that
fails 1 frame in 9 never gets confined, because successes pull TEC back
down. That asymmetry (+8 / −1) is the whole design: fast to confine a
truly broken node, forgiving of occasional glitches.

## Run it

```sh
python3 can_error_sim.py          # demo: node fails its way to bus-off, then recovers
python3 -m unittest -v            # 9 tests
```

Or open `index.html` (live page) and break the node yourself: send failing
frames, watch TEC climb past 128 and 256, then let the bus go quiet so it
can rejoin.

Teaching model, honestly labelled: counter/state behaviour is the real
spec rules; bit timing, arbitration and the full error taxonomy (bit /
stuff / CRC / form / ACK errors) are out of scope.
