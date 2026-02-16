CREATE TABLE IF NOT EXISTS gps_points (
    id BIGSERIAL PRIMARY KEY,
    device_id TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sent_at TIMESTAMPTZ NOT NULL,
    loc_ts TIMESTAMPTZ NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    hacc_m DOUBLE PRECISION,
    alt_m DOUBLE PRECISION,
    vacc_m DOUBLE PRECISION,
    speed_mps DOUBLE PRECISION,
    course_deg DOUBLE PRECISION,
    raw JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_gps_points_device_loc_ts_desc
    ON gps_points (device_id, loc_ts DESC);

CREATE INDEX IF NOT EXISTS idx_gps_points_raw_gin
    ON gps_points USING GIN (raw);
