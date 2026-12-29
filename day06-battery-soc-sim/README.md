# Day 6 — Battery SOC estimator sim

The core BMS problem: SOC is never measured, it's estimated.

- **Coulomb counting** — integrate current. Smooth, but sensor bias
  integrates forever and the estimate drifts.
- **Open-circuit voltage** — rested voltage → SOC lookup (NMC table).
  No drift, but only valid at rest and flat in the middle.
- **Fused** — coulomb counting with slow OCV correction, gain raised at
  rest (rest threshold must sit above sensor bias, or rest is never
  detected — real BMS also use vehicle/contactor state).

Sim: 50 Ah pack, drive cycle (cruise → accel → regen → cruise → parked),
+2 A sensor bias. After 35 min: true 40.3%, coulomb-only 37.9% (drifted
2.3% and still going), fused 41.0% after correcting at rest.

Run: `python3 soc_sim.py` · Tests: `python3 -m unittest` (9 tests)
Dashboard: `index.html` — drag the sensor bias and watch it drift.
