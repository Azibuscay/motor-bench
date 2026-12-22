"""Build site/index.html from the newest runs. No database access from the page."""
import html
import os
from pathlib import Path

import psycopg

W, H = 720, 260


def curve(points, setpoint, t_max):
    top = setpoint * 1.6
    xy = " ".join(f"{t / t_max * W:.1f},{H - min(max(r, 0), top) / top * H:.1f}"
                  for t, r in points)
    y = H - setpoint / top * H
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Step response">'
            f'<line x1="0" x2="{W}" y1="{y:.1f}" y2="{y:.1f}" stroke="#999" '
            f'stroke-dasharray="6"/><polyline points="{xy}" fill="none" '
            f'stroke="#0b6" stroke-width="2"/></svg>')


def build(conn, limit=10):
    parts = []
    for (rid, at, src, fw, kp, ki, sp, rise, over, err, ok) in conn.execute(
        """SELECT id, created_at, source, firmware, kp, ki, setpoint_rpm,
                  rise_ms, overshoot_pct, error_pct, passed
           FROM run ORDER BY id DESC LIMIT %s""", (limit,)).fetchall():
        pts = conn.execute("SELECT t_ms, rpm FROM sample WHERE run_id = %s "
                           "ORDER BY t_ms", (rid,)).fetchall()
        rise_txt = "not reached" if rise is None else f"{rise:.0f} ms"
        origin = "SIMULATED" if src == "sim" else "STM32H743 board"
        parts.append(
            f"<section><h2>{'PASS' if ok else 'FAIL'}: {html.escape(fw)}</h2>"
            f"<p>{origin}, {at:%Y-%m-%d}, Kp {kp:g}, Ki {ki:g}, step to {sp:g} rpm</p>"
            f"{curve(pts, sp, max(t for t, _ in pts) or 1)}"
            f"<p>Rise {rise_txt} · overshoot {over:.1f} % · "
            f"steady-state error {err:.2f} %</p></section>")
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width">'
            "<title>Motor bench</title><style>body{font:16px system-ui;"
            "max-width:760px;margin:2rem auto;padding:0 1rem}svg{width:100%}"
            "</style><h1>Motor bench</h1><p>Step-response tests of a motor speed "
            "controller, stored in Postgres.</p>" + "".join(parts) + "</html>")


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        page = build(conn)
    Path("site").mkdir(exist_ok=True)
    Path("site/index.html").write_text(page, encoding="utf-8")
