"""Bike lean-angle estimation from a cheap IMU: gyro vs accel vs fused.

A cornering bike leans up to ~40 degrees. Two ways to measure that lean:

- Gyroscope: integrate roll rate. Smooth and fast, but any bias (a small
  constant offset, typical for MEMS gyros) integrates into drift that
  grows forever.
- Accelerometer: angle of the gravity vector. Never drifts, but engine/
  road vibration makes it noisy, and in a corner the centripetal
  acceleration tilts the measured "gravity" so it under-reads the lean.

A complementary filter trusts the gyro short-term and the accel
long-term:  angle = alpha * (angle + gyro*dt) + (1-alpha) * accel_angle

Catch: mid-corner the accel angle is a lie (it under-reads), so a plain
complementary filter gets dragged down exactly when lean matters most.
The fix used in practice: gate the accel correction off while cornering.
You can detect cornering from the accelerometer itself - in a steady
corner it feels more than 1 g (specific force = g / cos(lean)), so when
|accel| is well above 1 g, trust the gyro alone; when it is back near
1 g (upright, straight), let the accel pull the drift back out.
Production cornering-ABS adds wheel speed + a Kalman filter on top.
"""
import math
import random

DT = 0.01  # 100 Hz IMU


def true_lean(t):
    """One corner: lean in, hold, lean out. Degrees."""
    if t < 2.0:
        return 0.0
    if t < 4.0:  # roll in 0 -> 40 deg (smoothstep)
        x = (t - 2.0) / 2.0
        return 40.0 * x * x * (3 - 2 * x)
    if t < 8.0:
        return 40.0
    if t < 10.0:  # roll out
        x = (t - 8.0) / 2.0
        return 40.0 * (1 - x * x * (3 - 2 * x))
    return 0.0


def simulate(duration=12.0, gyro_bias=1.5, accel_noise=4.0,
             gyro_noise=0.3, alpha=0.98, seed=7):
    """Return per-sample dicts. Angles in degrees, gyro in deg/s.

    gyro_bias: constant MEMS offset (deg/s) -> integration drift.
    accel_noise: vibration sigma on accel angle (deg).
    In a steady corner the accelerometer under-reads: it senses gravity
    plus centripetal accel, so its angle is pulled toward the bike's
    own vertical. Modelled as reading only ~55% of true lean at speed.
    """
    rng = random.Random(seed)
    rows = []
    gyro_only = 0.0
    fused = 0.0
    prev_true = true_lean(0.0)
    steps = int(duration / DT)
    for i in range(steps + 1):
        t = i * DT
        lean = true_lean(t)
        true_rate = (lean - prev_true) / DT if i else 0.0
        prev_true = lean

        gyro = true_rate + gyro_bias + rng.gauss(0, gyro_noise)
        corner_factor = 0.55 if lean > 5 else 1.0
        accel_angle = lean * corner_factor + rng.gauss(0, accel_noise)
        # specific force magnitude in g: 1 upright, 1/cos(lean) cornering
        accel_g = 1.0 / math.cos(math.radians(lean)) + rng.gauss(0, 0.02)

        if i:
            gyro_only += gyro * DT
            predicted = fused + gyro * DT
            if abs(accel_g - 1.0) < 0.15:  # near 1 g: accel angle is honest
                fused = alpha * predicted + (1 - alpha) * accel_angle
            else:  # cornering: accel angle lies, gyro only
                fused = predicted

        rows.append(dict(t=round(t, 2), true=lean, gyro_rate=gyro,
                         accel=accel_angle, accel_g=accel_g, gyro_only=gyro_only,
                         fused=fused))
    return rows


def rms(rows, key):
    return math.sqrt(sum((r[key] - r["true"]) ** 2 for r in rows) / len(rows))


def main():
    rows = simulate()
    print("bike lean angle sim: one 40 deg corner, 12 s @ 100 Hz")
    print("gyro bias +1.5 deg/s, accel vibration sigma 4 deg, alpha=0.98")
    for key, label in [("accel", "accelerometer only"),
                       ("gyro_only", "gyro only (integrated)"),
                       ("fused", "complementary filter")]:
        print(f"  {label:26s} RMS error {rms(rows, key):5.2f} deg   "
              f"final {rows[-1][key]:6.2f} deg (true 0)")
    print("gyro alone drifts ~18 deg by the end; accel never drifts but "
          "is noisy and under-reads mid-corner; fused stays close.")


if __name__ == "__main__":
    main()
