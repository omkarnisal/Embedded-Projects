"""BLDC field-oriented control (FOC) simulator.

Models a surface-magnet BLDC/PMSM in the rotating d-q frame and closes
two loops around it, the way a real drive firmware does:

  speed PI  ->  iq reference (torque current), id reference = 0
  current PIs (d and q) with decoupling feed-forward -> vd, vq
  inverse Park / Clarke -> three phase voltages (what SVPWM would apply)

Plant (per-unit-ish SI, small EV/drone-class motor):
  did/dt = (vd - R*id + we*L*iq) / L
  diq/dt = (vq - R*iq - we*L*id - we*lambda) / L
  torque = 1.5 * pole_pairs * lambda * iq
  J*dwm/dt = torque - load - B*wm

Run:  python3 foc_sim.py            # demo: spin to 3000 rpm, add load
      python3 foc_sim.py --csv out.csv
"""
import argparse, csv, math
from dataclasses import dataclass, field

def clarke(a, b, c):
    """abc -> alpha-beta (amplitude invariant)."""
    alpha = (2*a - b - c) / 3
    beta = (b - c) / math.sqrt(3)
    return alpha, beta

def park(alpha, beta, theta):
    """alpha-beta -> d-q, theta = electrical rotor angle."""
    d = alpha*math.cos(theta) + beta*math.sin(theta)
    q = -alpha*math.sin(theta) + beta*math.cos(theta)
    return d, q

def inv_park(d, q, theta):
    alpha = d*math.cos(theta) - q*math.sin(theta)
    beta = d*math.sin(theta) + q*math.cos(theta)
    return alpha, beta

def inv_clarke(alpha, beta):
    a = alpha
    b = -0.5*alpha + (math.sqrt(3)/2)*beta
    c = -0.5*alpha - (math.sqrt(3)/2)*beta
    return a, b, c

class PI:
    def __init__(self, kp, ki, out_min, out_max):
        self.kp, self.ki = kp, ki
        self.lo, self.hi = out_min, out_max
        self.integral = 0.0
    def step(self, error, dt):
        self.integral += error * dt
        out = self.kp*error + self.ki*self.integral
        clamped = max(self.lo, min(self.hi, out))
        if clamped != out:  # anti-windup: undo this step's integration
            self.integral -= error * dt
        return clamped

@dataclass
class Motor:
    R: float = 0.35          # ohm, phase resistance
    L: float = 0.00045       # H, phase inductance (Ld = Lq, surface magnet)
    lam: float = 0.0085      # Wb, magnet flux linkage
    pole_pairs: int = 7
    J: float = 0.00012       # kg m^2 rotor + prop/load inertia
    B: float = 0.00008       # N m s viscous friction
    vbus: float = 48.0       # V DC bus (EV pack; at 24 V back-EMF caps it ~2200 rpm)
    @property
    def kt(self):            # N m per amp of iq
        return 1.5 * self.pole_pairs * self.lam

@dataclass
class FOCDrive:
    motor: Motor = field(default_factory=Motor)
    id: float = 0.0; iq: float = 0.0
    wm: float = 0.0          # mechanical rad/s
    theta: float = 0.0       # electrical angle
    iq_ref: float = 0.0
    def __post_init__(self):
        m = self.motor
        bw_i = 2*math.pi*800            # current loop bandwidth, rad/s
        self.pi_d = PI(m.L*bw_i, m.R*bw_i, -m.vbus, m.vbus)
        self.pi_q = PI(m.L*bw_i, m.R*bw_i, -m.vbus, m.vbus)
        self.pi_speed = PI(0.006, 0.25, -18.0, 18.0)  # rpm error -> amps
    @property
    def rpm(self):
        return self.wm * 60 / (2*math.pi)
    def step(self, target_rpm, load_torque, dt):
        m = self.motor
        we = m.pole_pairs * self.wm
        # outer loop (run every step here; firmware would decimate it)
        self.iq_ref = self.pi_speed.step(target_rpm - self.rpm, dt)
        # inner current loops, id_ref = 0 (max torque per amp, no field weakening)
        vd = self.pi_d.step(0.0 - self.id, dt) - we*m.L*self.iq
        vq = self.pi_q.step(self.iq_ref - self.iq, dt) + we*m.L*self.id + we*m.lam
        # voltage limit: scale vector into the bus circle
        vmag = math.hypot(vd, vq); vmax = m.vbus/math.sqrt(3)
        if vmag > vmax:
            vd, vq = vd*vmax/vmag, vq*vmax/vmag
        # plant
        self.id += dt*(vd - m.R*self.id + we*m.L*self.iq)/m.L
        self.iq += dt*(vq - m.R*self.iq - we*m.L*self.id - we*m.lam)/m.L
        torque = m.kt*self.iq
        self.wm += dt*(torque - load_torque - m.B*self.wm)/m.J
        self.theta = (self.theta + dt*m.pole_pairs*self.wm) % (2*math.pi)
        va, vb, vc = inv_clarke(*inv_park(vd, vq, self.theta))
        ia, ib, ic = inv_clarke(*inv_park(self.id, self.iq, self.theta))
        return dict(rpm=self.rpm, id=self.id, iq=self.iq, iq_ref=self.iq_ref,
                    torque=torque, va=va, vb=vb, vc=vc, ia=ia, ib=ib, ic=ic)

def simulate(target_rpm=3000.0, seconds=1.2, load_step_at=0.6,
             load_torque=0.12, dt=50e-6, sample_every=100):
    """Spin up, then drop a load torque on the shaft mid-run."""
    drive = FOCDrive(); rows = []
    steps = int(seconds/dt)
    for k in range(steps):
        t = k*dt
        load = load_torque if t >= load_step_at else 0.0
        out = drive.step(target_rpm, load, dt)
        if k % sample_every == 0:
            rows.append(dict(t=round(t, 4), load=load, **{k2: round(v, 4) for k2, v in out.items()}))
    return rows

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--csv")
    ap.add_argument("--rpm", type=float, default=3000.0)
    args = ap.parse_args()
    rows = simulate(target_rpm=args.rpm)
    for label, t in [("spin-up ", 0.3), ("settled ", 0.55), ("load hit", 0.65), ("recovered", 1.15)]:
        r = min(rows, key=lambda r: abs(r["t"]-t))
        print(f"{label} t={r['t']:.2f}s rpm={r['rpm']:7.1f} id={r['id']:+.3f}A "
              f"iq={r['iq']:+.3f}A torque={r['torque']:.3f}Nm load={r['load']:.2f}Nm")
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        print("wrote", args.csv, len(rows), "rows")
