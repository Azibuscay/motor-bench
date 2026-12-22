"""Motor bench page. Start: uv run --env-file .env.local streamlit run app.py

With only DATABASE_URL_READONLY set, the page runs as a public demo: it reads
the saved tests, and a visitor's own tests stay in that browser session.
"""
import os

import altair as alt
import psycopg
import streamlit as st

from bench import LIMITS, capture_sim, judge, measure
from store import init, save

SETPOINT = 1500  # rpm
PUBLIC = "DATABASE_URL" not in os.environ and "DATABASE_URL_READONLY" in os.environ
COLORS = ["#22A9FF", "#9BD22D", "#F0EB8E", "#BD9AFF"]   # up to four tests
TARGET = "#FF9600"
MAX_OWN = 5      # own tests kept per visitor


def connect():
    url = os.environ["DATABASE_URL_READONLY" if PUBLIC else "DATABASE_URL"]
    conn = psycopg.connect(url, connect_timeout=15)
    conn.read_only = PUBLIC               # the database role is read-only as well
    return conn


@st.cache_data(ttl=600)                   # cleared after each saved test
def load_runs():
    with connect() as conn:
        if not PUBLIC:
            init(conn)
        return conn.execute(
            """SELECT id, created_at, source, firmware, kp, ki, setpoint_rpm,
                      rise_ms, overshoot_pct, error_pct, passed
               FROM run ORDER BY id DESC LIMIT 50""").fetchall()


@st.cache_data(max_entries=100)
def load_curve(run_id):
    with connect() as conn:
        return conn.execute("SELECT t_ms, rpm FROM sample WHERE run_id = %s "
                            "ORDER BY t_ms", (run_id,)).fetchall()


def run_test(name, kp, ki):
    """Simulate one test. Save it, or keep it in this session on the public page."""
    samples = capture_sim(kp, ki, SETPOINT)
    if not PUBLIC:
        with connect() as conn:
            init(conn)
            run_id, m = save(conn, "sim", name, kp, ki, SETPOINT, samples)
        load_runs.clear()
        return run_id, judge(m)
    m = measure(samples, SETPOINT)
    own = st.session_state.setdefault("own", {})
    run_id = min(own, default=0) - 1      # negative numbers: not in the database
    own[run_id] = ((run_id, None, "sim", name, kp, ki, SETPOINT, m["rise_ms"],
                    m["overshoot_pct"], m["error_pct"], judge(m)),
                   [(s.t_ms, s.rpm) for s in samples])
    if len(own) > MAX_OWN:
        del own[max(own)]
    return run_id, judge(m)


st.set_page_config(page_title="Motor bench", layout="wide")
st.title(":green[Motor bench]")
st.caption("SIMULATED motor under a 1 kHz PI speed controller. Saved tests come from "
           "Neon Postgres. " + ("Your own tests are not saved." if PUBLIC else
                                "Each new test is saved."))

with st.sidebar.form("new_test"):
    st.subheader("New test")
    name = st.text_input("Version name", "my tuning" if PUBLIC else "v0.6.0", max_chars=40)
    kp = st.number_input("Kp", 0.0, 0.02, 0.002, 0.0005, format="%.4f",
                         help="Reacts to the error now")
    ki = st.number_input("Ki", 0.0, 0.2, 0.015, 0.005, format="%.3f",
                         help="Reacts to the error added up over time")
    go = st.form_submit_button("Run test", type="primary", width="stretch")

try:
    if go and not name.strip():
        st.sidebar.error("Give the test a name.")
    elif go:
        new_id, ok = run_test(name.strip(), kp, ki)
        st.session_state["shown"] = [new_id]
        (st.sidebar.success if ok else st.sidebar.error)(
            f"{name.strip()}: {'PASS' if ok else 'FAIL'}")
    own = st.session_state.get("own", {})
    runs = [own[i][0] for i in sorted(own)] + load_runs()
except psycopg.Error:                     # never show the text: it can name the server
    st.error("Can't reach the database. Check the internet and reload the page.")
    st.stop()

if not runs:
    st.info("No tests yet. Press Run test on the left.")
    st.stop()

by_id = {r[0]: r for r in runs}


def label(i):
    return f"{i if i > 0 else 'yours'} · {by_id[i][3]}" + (f" ({-i})" if i < 0 else "")


def curve(i):
    return own[i][1] if i < 0 else load_curve(i)


st.session_state.setdefault("shown", [runs[0][0]])
shown = st.multiselect(
    "Tests to compare", list(by_id), key="shown", max_selections=4,
    format_func=lambda i: f"{label(i)} · {'PASS' if by_id[i][10] else 'FAIL'}")

curves = [{"ms": t, "rpm": rpm, "test": label(i)}
          for i in shown for t, rpm in curve(i)]
if curves:
    tests = [label(i) for i in shown]
    curves += [{"ms": t, "rpm": by_id[shown[0]][6], "test": "target"}
               for t in (0, max(c["ms"] for c in curves))]
    st.altair_chart(alt.Chart(alt.Data(values=curves)).mark_line().encode(
        x=alt.X("ms:Q", title="time, ms"),
        y=alt.Y("rpm:Q", title="speed, rpm"),
        color=alt.Color("test:N", title=None, legend=alt.Legend(orient="bottom"),
                        scale=alt.Scale(domain=tests + ["target"],
                                        range=COLORS[:len(tests)] + [TARGET])),
        tooltip=["test:N", "ms:Q", alt.Tooltip("rpm:Q", format=".0f")]),
        width="stretch")

st.dataframe(
    [{"Run": str(r[0]) if r[0] > 0 else "yours", "Result": "PASS" if r[10] else "FAIL", "Version": r[3],
      "Source": "simulated" if r[2] == "sim" else "STM32H743 board",
      "Kp": f"{r[4]:g}", "Ki": f"{r[5]:g}",
      f"Rise, ms (max {LIMITS['rise_ms']})": "not reached" if r[7] is None else f"{r[7]:.0f}",
      f"Overshoot, % (max {LIMITS['overshoot_pct']})": f"{r[8]:.1f}",
      f"Error, % (max {LIMITS['error_pct']})": f"{r[9]:.2f}"} for r in runs],
    hide_index=True, width="stretch")
