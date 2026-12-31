# day 8 — bike lean angle filter sim

Estimating motorcycle lean angle from a cheap IMU, the way cornering ABS
and lean-sensitive traction control start:

- **Gyro only**: integrate roll rate. Smooth, but a +1.5 deg/s MEMS bias
  integrates to ~18 deg of drift over one 12 s corner sequence.
- **Accelerometer only**: angle of the gravity vector. Never drifts, but
  vibration makes it noisy (±4 deg) and mid-corner it under-reads badly —
  centripetal acceleration tilts its idea of "down" toward the bike.
- **Complementary filter**: `angle = α·(angle + gyro·dt) + (1−α)·accel`,
  with the accel correction **gated off while cornering**. Cornering is
  detectable from the accelerometer itself: in a steady corner it feels
  g/cos(lean) > 1 g, so when |accel| is well above 1 g, trust the gyro
  alone; back near 1 g (upright), let the accel pull the drift out.

Result on the demo corner (40 deg, 100 Hz): accel-only RMS error
12.7 deg, gyro-only 10.4 deg, gated fused **3.1 deg**, ending within
~1 deg of true upright. Turn the gate off in the dashboard and watch the
fused estimate get dragged down mid-corner — that failure is the point.

## Run

```bash
python3 lean_sim.py          # prints RMS error for all three estimators
python3 -m unittest -v       # 9 tests
```

Live dashboard: https://omkarnisal.github.io/Embedded-Projects/day08-bike-lean-angle-sim/
(sliders for gyro bias, vibration noise, alpha; gate on/off toggle)
