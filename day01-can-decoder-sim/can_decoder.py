"""Tiny CAN frame decoder simulator.

Cars talk on a CAN bus: ECUs broadcast raw frames like ``0x0C8  12 34 56 ...``
— just an ID and hex bytes, no labels. A decoder knows the signal layout for
each ID (which bytes mean what, and how to scale them) and turns raw hex into
readable values like rpm / speed / temperature.

This is a small, dependency-free sim of that idea with three made-up frames:

    0x0C8  engine   rpm, vehicle speed, coolant temp, throttle
    0x1A4  battery  pack voltage, current (signed), state of charge
    0x2F0  tpms     tyre pressures FL / FR / RL / RR

Run it:  python3 can_decoder.py           # simulated live-ish stream
         python3 can_decoder.py --once    # decode one frame of each type
"""

from __future__ import annotations

import argparse
import math
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    name: str
    start_byte: int
    length: int = 1
    scale: float = 1.0
    offset: float = 0.0
    unit: str = ""
    signed: bool = False

    def extract(self, data: bytes) -> float:
        chunk = data[self.start_byte : self.start_byte + self.length]
        raw = int.from_bytes(chunk, "big", signed=self.signed)
        return raw * self.scale + self.offset


@dataclass(frozen=True)
class FrameDef:
    can_id: int
    name: str
    dlc: int
    signals: tuple[Signal, ...]


# Signal layouts (invented for this sim, modelled on typical automotive ones).
FRAMES: dict[int, FrameDef] = {
    0x0C8: FrameDef(
        0x0C8,
        "engine",
        dlc=6,
        signals=(
            Signal("rpm", 0, 2, scale=0.25, unit="rpm"),
            Signal("speed", 2, 1, scale=1.0, unit="km/h"),
            Signal("coolant_temp", 3, 1, scale=1.0, offset=-40, unit="degC"),
            Signal("throttle", 4, 1, scale=0.4, unit="%"),
            Signal("gear", 5, 1, scale=1.0, unit=""),
        ),
    ),
    0x1A4: FrameDef(
        0x1A4,
        "battery",
        dlc=5,
        signals=(
            Signal("pack_voltage", 0, 2, scale=0.01, unit="V"),
            Signal("current", 2, 2, scale=0.1, unit="A", signed=True),
            Signal("soc", 4, 1, scale=0.5, unit="%"),
        ),
    ),
    0x2F0: FrameDef(
        0x2F0,
        "tpms",
        dlc=4,
        signals=(
            Signal("pressure_fl", 0, 1, scale=1.373, unit="kPa"),
            Signal("pressure_fr", 1, 1, scale=1.373, unit="kPa"),
            Signal("pressure_rl", 2, 1, scale=1.373, unit="kPa"),
            Signal("pressure_rr", 3, 1, scale=1.373, unit="kPa"),
        ),
    ),
}


def decode(can_id: int, data: bytes) -> dict[str, float]:
    """Decode one raw CAN frame into {signal_name: physical_value}."""
    frame = FRAMES.get(can_id)
    if frame is None:
        raise ValueError(f"unknown CAN id 0x{can_id:03X} (no signal layout)")
    if len(data) != frame.dlc:
        raise ValueError(
            f"0x{can_id:03X} ({frame.name}) expects {frame.dlc} bytes, "
            f"got {len(data)}"
        )
    return {sig.name: round(sig.extract(data), 2) for sig in frame.signals}


def encode(can_id: int, values: dict[str, float]) -> bytes:
    """Inverse of decode(): pack physical values back into raw bytes."""
    frame = FRAMES[can_id]
    data = bytearray(frame.dlc)
    for sig in frame.signals:
        raw = round((values[sig.name] - sig.offset) / sig.scale)
        data[sig.start_byte : sig.start_byte + sig.length] = raw.to_bytes(
            sig.length, "big", signed=sig.signed
        )
    return bytes(data)


def simulate(t: float) -> list[tuple[int, bytes]]:
    """Fake one tick of bus traffic at time t (seconds)."""
    rpm = 900 + 1600 * (0.5 + 0.5 * math.sin(t / 3.0))
    speed = max(0.0, (rpm - 900) / 45.0)
    engine = encode(
        0x0C8,
        {
            "rpm": rpm,
            "speed": speed,
            "coolant_temp": min(92.0, 40 + t * 0.8),
            "throttle": 18 + 55 * (0.5 + 0.5 * math.sin(t / 3.0)),
            "gear": 1 + int(speed // 25),
        },
    )
    battery = encode(
        0x1A4,
        {
            "pack_voltage": 355 + 8 * math.sin(t / 5.0),
            "current": -12 + 90 * (0.5 + 0.5 * math.sin(t / 3.0)),
            "soc": max(5.0, 82 - t * 0.05),
        },
    )
    tpms = encode(
        0x2F0,
        {
            "pressure_fl": 233,
            "pressure_fr": 231,
            "pressure_rl": 228,
            "pressure_rr": 206,  # one tyre slowly going soft
        },
    )
    return [(0x0C8, engine), (0x1A4, battery), (0x2F0, tpms)]


def format_frame(can_id: int, data: bytes) -> str:
    name = FRAMES[can_id].name
    hex_bytes = " ".join(f"{b:02X}" for b in data)
    decoded = decode(can_id, data)
    parts = []
    for sig in FRAMES[can_id].signals:
        value = decoded[sig.name]
        shown = f"{value:g}" + (f" {sig.unit}" if sig.unit else "")
        parts.append(f"{sig.name}={shown}")
    return f"0x{can_id:03X} {name:<8} [{hex_bytes}]  ->  " + "  ".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="one tick, then exit")
    parser.add_argument("--ticks", type=int, default=8, help="ticks to simulate")
    args = parser.parse_args()

    ticks = 1 if args.once else args.ticks
    for tick in range(ticks):
        for can_id, data in simulate(tick * 0.5):
            print(format_frame(can_id, data))
        if tick < ticks - 1:
            print("-" * 72)
            time.sleep(0.4)


if __name__ == "__main__":
    main()
