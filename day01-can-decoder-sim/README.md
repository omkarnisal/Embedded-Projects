# Day 1 — CAN frame decoder sim

Cars talk on a CAN bus. ECUs broadcast raw frames — an ID plus hex bytes, no
labels:

```
0x0C8  2E E0 3C 82 7D 03
```

A decoder knows the signal layout for each ID: which bytes mean what, and how
to scale them. That frame above is really:

```
rpm=3000  speed=60 km/h  coolant_temp=90 degC  throttle=50%  gear=3
```

This is a tiny, dependency-free Python sim of that idea, with three invented
frames modelled on typical automotive ones:

| ID | Frame | Signals |
|---|---|---|
| `0x0C8` | engine | rpm, speed, coolant temp, throttle, gear |
| `0x1A4` | battery | pack voltage, current (signed), SOC |
| `0x2F0` | tpms | tyre pressures FL/FR/RL/RR |

## Run

```bash
python3 can_decoder.py           # simulated bus traffic, decoded live
python3 can_decoder.py --once    # one tick
python3 -m unittest -v           # tests
```

Example output:

```
0x0C8 engine   [1A 90 12 50 72 01]  ->  rpm=1700 rpm  speed=18 km/h  coolant_temp=40 degC  throttle=45.6 %  gear=1
0x1A4 battery  [8A AC 01 4A A4]     ->  pack_voltage=355 V  current=33 A  soc=82 %
0x2F0 tpms     [AA A8 A6 96]        ->  pressure_fl=233.41 kPa  ...  pressure_rr=205.95 kPa
```

## How it works

- Each signal is defined by start byte, length, scale, offset, unit and
  signedness — the same fields you'd find in a DBC file.
- `decode(can_id, data)` extracts and scales every signal; unknown IDs and
  wrong DLC (data length) are rejected.
- `encode()` does the inverse, which is how the simulator fakes bus traffic:
  it generates plausible rpm/speed/temperature curves, packs them into raw
  frames, and the decoder reads them back — like sniffing a real bus.
- One TPMS tyre is deliberately soft (206 kPa vs ~230) — spot it in the output.

Next ideas: parse a real `.dbc`, add bit-level (not just byte-level) signals,
or log frames to CSV and plot rpm vs speed.
