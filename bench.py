"""Motor bench: capture a step response, measure it, judge it."""
import random
from dataclasses import dataclass

LIMITS = {"rise_ms": 300, "overshoot_pct": 10, "error_pct": 2}


@dataclass(frozen=True)
class Sample:
    t_ms: int
    rpm: float
    duty: float


def capture_sim(kp, ki, setpoint, ms=2000, seed=1):
    """Simulated DC motor (first-order, 150 ms) under a 1 kHz PI loop."""
    rng = random.Random(seed)
    dt, tau, gain = 0.001, 0.150, 3000.0      # s, s, rpm at 100 % duty
    rpm = integral = 0.0
    out = []
    for t in range(ms):
        measured = rpm + rng.gauss(0, 2)      # encoder noise, rpm
        error = setpoint - measured
        raw = kp * error + ki * (integral + error * dt)
        duty = min(1.0, max(0.0, raw))
        if raw == duty:                       # anti-windup: hold when saturated
            integral += error * dt
        rpm += (gain * duty - rpm) * dt / tau
        if t % 10 == 0:                       # log at 100 Hz
            out.append(Sample(t, measured, duty))
    return out


def measure(samples, setpoint):
    """Rise time 10-90 %, overshoot and steady-state error (last 20 %)."""
    if not samples:
        raise ValueError("no samples captured")

    def first(level):
        return next((s.t_ms for s in samples if s.rpm >= level * setpoint), None)

    t10, t90 = first(0.1), first(0.9)
    tail = samples[-max(1, len(samples) // 5):]
    mean = sum(s.rpm for s in tail) / len(tail)
    return {
        "rise_ms": None if t90 is None else t90 - t10,
        "overshoot_pct": max(0.0, (max(s.rpm for s in samples) / setpoint - 1) * 100),
        "error_pct": abs(mean / setpoint - 1) * 100,
    }


def judge(m):
    return m["rise_ms"] is not None and all(m[k] <= v for k, v in LIMITS.items())
