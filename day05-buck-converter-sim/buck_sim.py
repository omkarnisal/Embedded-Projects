"""Buck converter sim: switched model + PI voltage loop.

12 V automotive rail -> 5 V logic rail is the default story: a high-side
switch chops Vin, the inductor smooths current, the cap smooths voltage,
and a PI loop nudges duty cycle to hold Vout when Vin or load moves.
"""
from dataclasses import dataclass

@dataclass
class Buck:
    vin: float = 12.0        # V
    vref: float = 5.0        # V target
    inductance: float = 47e-6   # H
    capacitance: float = 100e-6 # F
    r_load: float = 5.0      # ohm (1 A at 5 V)
    f_sw: float = 200e3      # Hz
    r_series: float = 0.05   # ohm: switch + inductor DCR lumped

    def duty_ideal(self):
        return self.vref / self.vin

    def ripple_current(self, duty=None):
        d = self.duty_ideal() if duty is None else duty
        return (self.vin - self.vref) * d / (self.inductance * self.f_sw)

    def ripple_voltage(self):
        return self.ripple_current() / (8 * self.capacitance * self.f_sw)

    def mode(self):
        """CCM if average inductor current beats half the ripple."""
        i_avg = self.vref / self.r_load
        return "CCM" if i_avg > self.ripple_current() / 2 else "DCM"

    def simulate(self, t_end=0.01, kp=0.02, ki=60.0, load_step=None):
        """Cycle-by-cycle switched sim. load_step=(t, new_r_load)."""
        dt = 1.0 / (self.f_sw * 20)  # 20 steps per switching period
        period = 1.0 / self.f_sw
        i_l, v_out, integ, duty = 0.0, 0.0, 0.0, self.duty_ideal()
        r_load = self.r_load
        hist, t = [], 0.0
        while t < t_end:
            if load_step and t >= load_step[0]:
                r_load = load_step[1]
            # PI updates once per switching period
            if abs(t % period) < dt:
                err = self.vref - v_out
                integ += err * period
                duty = min(0.95, max(0.02, self.duty_ideal() + kp * err + ki * integ))
            switch_on = (t % period) < duty * period
            v_sw = self.vin if switch_on else 0.0
            # diode/freewheel: current can't go negative in DCM
            di = (v_sw - v_out - i_l * self.r_series) / self.inductance * dt
            i_l = max(0.0, i_l + di) if not switch_on else i_l + di
            dv = (i_l - v_out / r_load) / self.capacitance * dt
            v_out += dv
            hist.append((t, v_out, i_l, duty))
            t += dt
        return hist

if __name__ == "__main__":
    b = Buck()
    print(f"duty ideal {b.duty_ideal():.3f}  ripple I {b.ripple_current():.3f} A  "
          f"ripple V {b.ripple_voltage()*1000:.1f} mV  mode {b.mode()}")
    h = b.simulate(load_step=(0.006, 2.5))  # load doubles mid-run
    tail = [v for t, v, i, d in h if t > 0.009]
    print(f"settled Vout after load step: {sum(tail)/len(tail):.3f} V "
          f"(min {min(tail):.3f}, max {max(tail):.3f})")
