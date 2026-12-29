"""Battery SOC estimator sim — the core BMS problem.

A BMS never measures SOC directly. It guesses:
  1. Coulomb counting: integrate current over time. Fast, smooth — but any
     current-sensor bias integrates forever, so the estimate drifts.
  2. Open-circuit voltage (OCV): rest voltage maps to SOC via a lookup table.
     No drift, but only valid at rest, and flat in the middle for many cells.

Real BMS fuse both. This sim runs a true cell + a biased current sensor and
compares three estimators: coulomb-only, OCV-only, and fused (coulomb
counting with slow OCV correction that strengthens at rest).
"""
from dataclasses import dataclass, field

# NMC/graphite cell OCV table: (SOC %, volts per cell), rested.
OCV_TABLE = [
    (0, 3.00), (5, 3.30), (10, 3.50), (20, 3.60), (30, 3.65),
    (40, 3.70), (50, 3.75), (60, 3.82), (70, 3.90), (80, 3.98),
    (90, 4.08), (100, 4.20),
]


def ocv_from_soc(soc: float) -> float:
    soc = max(0.0, min(100.0, soc))
    for (s0, v0), (s1, v1) in zip(OCV_TABLE, OCV_TABLE[1:]):
        if s0 <= soc <= s1:
            return v0 + (v1 - v0) * (soc - s0) / (s1 - s0)
    return OCV_TABLE[-1][1]


def soc_from_ocv(volts: float) -> float:
    """Inverse lookup. Note the flat middle: small voltage error = big SOC error."""
    volts = max(OCV_TABLE[0][1], min(OCV_TABLE[-1][1], volts))
    for (s0, v0), (s1, v1) in zip(OCV_TABLE, OCV_TABLE[1:]):
        if v0 <= volts <= v1:
            return s0 + (s1 - s0) * (volts - v0) / (v1 - v0)
    return 100.0


@dataclass
class Cell:
    capacity_ah: float = 50.0      # pack-level Ah
    r0_ohm: float = 0.002          # pack internal resistance
    soc: float = 80.0              # true SOC %

    def step(self, current_a: float, dt_s: float) -> float:
        """Discharge positive. Returns terminal voltage (per-cell equivalent)."""
        self.soc = max(0.0, min(100.0,
                        self.soc - current_a * dt_s / 3600.0 / self.capacity_ah * 100.0))
        return ocv_from_soc(self.soc) - current_a * self.r0_ohm


@dataclass
class Estimators:
    capacity_ah: float = 50.0
    soc_coulomb: float = 80.0
    soc_fused: float = 80.0
    history: list = field(default_factory=list)

    def step(self, measured_a: float, terminal_v: float, dt_s: float) -> dict:
        d_soc = measured_a * dt_s / 3600.0 / self.capacity_ah * 100.0
        self.soc_coulomb = max(0.0, min(100.0, self.soc_coulomb - d_soc))
        self.soc_fused = max(0.0, min(100.0, self.soc_fused - d_soc))

        # OCV estimate: undo the IR drop with measured current, then lookup.
        ocv_est = terminal_v + measured_a * 0.002
        soc_ocv = soc_from_ocv(ocv_est)

        # Fusion gain: trust OCV strongly at rest, barely under load
        # (IR estimate + polarisation make loaded voltage unreliable).
        # threshold must sit above sensor bias (2 A here) or rest is never
        # detected — real BMS also use vehicle state / contactor status
        gain = 0.02 if abs(measured_a) < 5.0 else 0.0002
        self.soc_fused += gain * (soc_ocv - self.soc_fused)
        return {"coulomb": self.soc_coulomb, "ocv": soc_ocv, "fused": self.soc_fused}


def drive_cycle(t_s: float) -> float:
    """Fake EV load in amps: cruise, accel bursts, regen, then parked (rest)."""
    if t_s < 600:   return 40.0    # cruise
    if t_s < 700:   return 120.0   # acceleration
    if t_s < 800:   return -30.0   # regen braking
    if t_s < 1500:  return 55.0    # cruise again
    return 0.0                     # parked: OCV recalibration window


def run(duration_s=2100, dt_s=1.0, sensor_bias_a=2.0, sensor_gain=1.0,
        start_soc=80.0):
    cell = Cell(soc=start_soc)
    est = Estimators(soc_coulomb=start_soc, soc_fused=start_soc)
    rows = []
    t = 0.0
    while t <= duration_s:
        true_a = drive_cycle(t)
        v = cell.step(true_a, dt_s)
        measured_a = true_a * sensor_gain + sensor_bias_a  # biased sensor
        e = est.step(measured_a, v, dt_s)
        rows.append({"t": t, "true_soc": cell.soc, "current_a": true_a,
                     "voltage": v, **e})
        t += dt_s
    return rows


if __name__ == "__main__":
    rows = run()
    for label, t in [("start", 0), ("after cruise+accel+regen", 800),
                     ("before parking", 1500), ("after 10 min rest", 2100)]:
        r = rows[t]
        print(f"{label:28s} true {r['true_soc']:5.1f}%  "
              f"coulomb {r['coulomb']:5.1f}%  ocv {r['ocv']:5.1f}%  fused {r['fused']:5.1f}%")
    print("\nsensor bias was +2 A the whole time — coulomb counting alone "
          "drifts ~2.3% in 35 min and never comes back. fused corrects at rest.")
