CREATE TABLE IF NOT EXISTS run (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  created_at    timestamptz NOT NULL DEFAULT now(),
  source        text NOT NULL CHECK (source IN ('sim', 'h743')),
  firmware      text NOT NULL,
  kp            real NOT NULL,
  ki            real NOT NULL,
  setpoint_rpm  real NOT NULL CHECK (setpoint_rpm > 0),
  rise_ms       real,              -- NULL: never reached 90 % of the set-point
  overshoot_pct real NOT NULL,
  error_pct     real NOT NULL,
  passed        boolean NOT NULL
);
CREATE TABLE IF NOT EXISTS sample (
  run_id bigint  NOT NULL REFERENCES run(id) ON DELETE CASCADE,
  t_ms   integer NOT NULL,
  rpm    real    NOT NULL,
  duty   real    NOT NULL,
  PRIMARY KEY (run_id, t_ms)
);
