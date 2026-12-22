import os

import psycopg
import pytest

from bench import Sample, capture_sim, judge, measure
from report import build
from store import init, save

GOOD = (0.002, 0.015)
BAD = (0.0005, 0.05)         # too little Kp for this Ki: overshoots


def test_measure_known_ramp():
    ramp = [Sample(t, min(t, 100), 0) for t in range(0, 1001, 10)]
    assert measure(ramp, 100) == {"rise_ms": 80, "overshoot_pct": 0, "error_pct": 0}


def test_good_gains_pass():
    assert judge(measure(capture_sim(*GOOD, 1500), 1500))


def test_bad_gains_are_caught():
    m = measure(capture_sim(*BAD, 1500), 1500)
    assert m["overshoot_pct"] > 10 and not judge(m)


def test_dead_motor_fails():
    m = measure([Sample(t, 0, 1) for t in range(100)], 1500)
    assert m["rise_ms"] is None and not judge(m)


@pytest.fixture
def conn():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    with psycopg.connect(url) as c:
        init(c)
        yield c
        c.rollback()         # leave the test database as it was


def test_round_trip_and_page(conn):
    samples = capture_sim(*GOOD, 1500)
    run_id, _ = save(conn, "sim", "<v1>", *GOOD, 1500, samples)
    (n,) = conn.execute("SELECT count(*) FROM sample WHERE run_id=%s",
                        (run_id,)).fetchone()
    assert n == len(samples)
    page = build(conn, 1)
    assert "PASS: &lt;v1&gt;" in page and "SIMULATED" in page


def test_failed_save_leaves_nothing(conn):
    s = Sample(0, 1, 0)
    before = conn.execute("SELECT count(*) FROM run").fetchone()
    with pytest.raises(psycopg.errors.UniqueViolation):
        save(conn, "sim", "dup", *GOOD, 1500, [s, s])
    assert conn.execute("SELECT count(*) FROM run").fetchone() == before
