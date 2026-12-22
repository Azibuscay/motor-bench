"""Save bench runs to Postgres.  Usage: store.py FIRMWARE KP KI"""
import os
import sys
from pathlib import Path

import psycopg

from bench import capture_sim, judge, measure


def init(conn):
    conn.execute(Path(__file__).with_name("schema.sql").read_text())


def save(conn, source, firmware, kp, ki, setpoint, samples):
    m = measure(samples, setpoint)
    with conn.transaction():                  # a run is stored whole or not at all
        (run_id,) = conn.execute(
            """INSERT INTO run (source, firmware, kp, ki, setpoint_rpm,
                                rise_ms, overshoot_pct, error_pct, passed)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (source, firmware, kp, ki, setpoint,
             m["rise_ms"], m["overshoot_pct"], m["error_pct"], judge(m)),
        ).fetchone()
        with conn.cursor().copy(
            "COPY sample (run_id, t_ms, rpm, duty) FROM STDIN") as copy:
            for s in samples:
                copy.write_row((run_id, s.t_ms, s.rpm, s.duty))
    return run_id, m


if __name__ == "__main__":
    firmware, kp, ki = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        init(conn)
        run_id, m = save(conn, "sim", firmware, kp, ki, 1500,
                         capture_sim(kp, ki, 1500))
        print(f"run {run_id}: {'PASS' if judge(m) else 'FAIL'} {m}")
