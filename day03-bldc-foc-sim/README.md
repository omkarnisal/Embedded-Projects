# day 3 — BLDC FOC sim

Field-oriented control of a brushless motor, simulated the way drive
firmware actually runs it. Weekend EV build.

**Live:** https://omkarnisal.github.io/Embedded-Projects/day03-bldc-foc-sim/
— drag the throttle, drop a load on the shaft, watch the speed loop fight back.

## What's inside

- `foc_sim.py` — plant + controllers, no dependencies
  - Clarke / Park transforms and their inverses
  - d-q motor model (R, L, magnet flux, pole pairs, inertia, friction)
  - speed PI → `iq` reference, `id` reference = 0 (max torque per amp)
  - d/q current PIs with decoupling feed-forward, voltage vector clamped
    to the DC bus circle (what SVPWM can actually apply)
  - demo: spin to 3000 rpm, drop 0.12 N·m load at t=0.6 s, recover
- `index.html` — interactive dashboard running the same maths in JS
- `test_foc_sim.py` — 8 tests: transform round-trips, phase currents sum
  to zero, reaches target speed, `id` held at ~0, load dip + recovery,
  `iq` supplies exactly the load torque, phase voltage within the bus

## Run

```sh
python3 foc_sim.py                  # demo numbers
python3 foc_sim.py --csv out.csv    # full trace
python3 -m unittest -v
```

## Numbers from the demo

```
spin-up   t=0.30s rpm= 2997.9 id=-0.000A iq=+0.264A torque=0.024Nm load=0.00Nm
settled   t=0.55s rpm= 3000.0 id=-0.000A iq=+0.282A torque=0.025Nm load=0.00Nm
load hit  t=0.65s rpm= 2913.2 id=-0.000A iq=+1.995A torque=0.178Nm load=0.12Nm
recovered t=1.15s rpm= 3000.0 id=-0.000A iq=+1.626A torque=0.145Nm load=0.12Nm
```

Fun catch while building: on a 24 V bus this motor tops out near
2200 rpm — back-EMF (`we·λ`) eats the whole voltage budget. That's
exactly why real drives need field weakening (negative `id`) up top.
This sim runs a 48 V bus, EV-pack style, so 3000 rpm is comfortable.
