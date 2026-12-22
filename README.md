# Motor bench

A test bench for a motor speed controller. It runs a step response, measures it,
gives PASS or FAIL, and stores every run in Postgres.

**The motor is simulated.** The next step is the same test on an STM32H743 board.

## Try it

**Live page:** https://azibuscay-motor-bench.streamlit.app (if it is asleep, press the wake-up button and wait a little)

Change Kp or Ki on the left and press **Run test**. Then choose several tests under
**Tests to compare**. On the public page your own tests are not saved.

| Check | Limit |
| --- | --- |
| Rise time, 10-90 % | 300 ms |
| Overshoot | 10 % |
| Steady-state error | 2 % |

These are demo limits. A real machine would set its own.

## Design

`simulator -> bench.py (measure, judge) -> store.py -> Neon Postgres -> app.py (Streamlit)`

- **1 kHz PI loop with anti-windup**, on a first-order motor model with encoder noise.
- **One transaction per run**, so a half-saved run can't look like a valid one.
- **The public page has a read-only database login** for two tables (`reader_role.sql`).
- **Database tests run on a temporary Neon branch**, never on the real data.

The model leaves out friction, load, dead time and the current limit.

## Run it yourself

Needs [uv](https://docs.astral.sh/uv/) and a Postgres database.

```bash
export DATABASE_URL="..."          # your own database
uv run store.py v0.1.0 0.002 0.015 # PASS
uv run streamlit run app.py
uv run pytest                      # tests that need a database are skipped without one
```
