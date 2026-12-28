# day 5 — buck converter sim

12 V automotive rail → 5 V logic rail, the converter hiding inside basically
every ECU. Switched (cycle-by-cycle) model, not just the averaged equations:

- high-side switch chops Vin at 200 kHz, duty ≈ Vout/Vin
- inductor current ramps up during on-time, freewheels down during off-time
- output cap integrates the difference between inductor and load current
- PI voltage loop nudges duty once per switching period to hold 5.0 V
- CCM/DCM detection, inductor-current and output-voltage ripple formulas

## Run

```bash
python3 buck_sim.py          # duty, ripple, mode, load-step recovery
python3 -m unittest -v       # 9 tests
```

Demo: duty 0.417, ripple current 0.310 A, ripple voltage ~1.9 mV, CCM at 1 A.
Load doubles at 6 ms (5 Ω → 2.5 Ω) and Vout settles back to 5.003 V.

Live dashboard: `index.html` — sliders for Vin, load, inductance and
switching frequency, plus a double-the-load button.
