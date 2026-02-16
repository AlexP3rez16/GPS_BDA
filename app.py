import os
from datetime import datetime, timezone
from typing import Any, Optional

from flask import Flask, jsonify, render_template, request

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - allows import before deps are installed
    def load_dotenv(*_args, **_kwargs):
        return False

load_dotenv()

app = Flask(__name__)


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code



def get_env(name: str, default: Optional[str] = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value



def get_db_conn():
    from psycopg import connect
    from psycopg.rows import dict_row

    db_url = get_env("DATABASE_URL")
    return connect(db_url, row_factory=dict_row)



def parse_iso8601(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise APIError(f"{field_name} must be a non-empty ISO-8601 string", 400)

    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"

    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise APIError(f"{field_name} must be valid ISO-8601", 400) from exc

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt



def parse_float(value: Any, field_name: str, required: bool = False) -> Optional[float]:
    if value is None:
        if required:
            raise APIError(f"{field_name} is required", 400)
        return None

    if isinstance(value, bool):
        raise APIError(f"{field_name} must be a number", 400)

    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise APIError(f"{field_name} must be a number", 400) from exc



def normalize_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise APIError("Request body must be a JSON object", 400)

    device_id = payload.get("device_id")
    if not isinstance(device_id, str) or not device_id.strip():
        raise APIError("device_id must be a non-empty string", 400)

    sent_at = parse_iso8601(payload.get("sent_at"), "sent_at")

    location = payload.get("location")
    if not isinstance(location, dict):
        raise APIError("location must be an object", 400)

    lat = parse_float(location.get("lat"), "location.lat", required=True)
    lon = parse_float(location.get("lon"), "location.lon", required=True)

    if lat is None or not (-90 <= lat <= 90):
        raise APIError("location.lat must be between -90 and 90", 400)
    if lon is None or not (-180 <= lon <= 180):
        raise APIError("location.lon must be between -180 and 180", 400)

    loc_ts = parse_iso8601(location.get("loc_ts"), "location.loc_ts")

    return {
        "device_id": device_id.strip(),
        "sent_at": sent_at,
        "loc_ts": loc_ts,
        "lat": lat,
        "lon": lon,
        "hacc_m": parse_float(location.get("hacc_m"), "location.hacc_m"),
        "alt_m": parse_float(location.get("alt_m"), "location.alt_m"),
        "vacc_m": parse_float(location.get("vacc_m"), "location.vacc_m"),
        "speed_mps": parse_float(location.get("speed_mps"), "location.speed_mps"),
        "course_deg": parse_float(location.get("course_deg"), "location.course_deg"),
        "raw": payload,
    }



def require_auth() -> None:
    expected = get_env("API_TOKEN")
    auth_header = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        raise APIError("Unauthorized", 401)

    token = auth_header[len("Bearer ") :].strip()
    if token != expected:
        raise APIError("Unauthorized", 401)



def row_to_response(row: dict[str, Any]) -> dict[str, Any]:
    def to_iso(value: Any) -> Any:
        if isinstance(value, datetime):
            return value.isoformat()
        return value

    return {
        "id": row["id"],
        "device_id": row["device_id"],
        "received_at": to_iso(row["received_at"]),
        "sent_at": to_iso(row["sent_at"]),
        "loc_ts": to_iso(row["loc_ts"]),
        "lat": row["lat"],
        "lon": row["lon"],
        "hacc_m": row["hacc_m"],
        "alt_m": row["alt_m"],
        "vacc_m": row["vacc_m"],
        "speed_mps": row["speed_mps"],
        "course_deg": row["course_deg"],
        "raw": row["raw"],
    }


@app.errorhandler(APIError)
def handle_api_error(err: APIError):
    return jsonify({"ok": False, "error": err.message}), err.status_code


@app.errorhandler(404)
def handle_not_found(_err):
    return jsonify({"ok": False, "error": "Not Found"}), 404


@app.errorhandler(405)
def handle_method_not_allowed(_err):
    return jsonify({"ok": False, "error": "Method Not Allowed"}), 405


@app.errorhandler(500)
def handle_internal_error(_err):
    return jsonify({"ok": False, "error": "Internal Server Error"}), 500


@app.get("/health")
def health():
    return jsonify({"ok": True})


@app.get("/demo")
def demo_page():
    return render_template("demo.html")


@app.post("/api/v1/gps/ingest")
def ingest_gps():
    require_auth()
    normalized = normalize_payload(request.get_json(silent=True))
    from psycopg.types.json import Jsonb

    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO gps_points (
                    device_id,
                    received_at,
                    sent_at,
                    loc_ts,
                    lat,
                    lon,
                    hacc_m,
                    alt_m,
                    vacc_m,
                    speed_mps,
                    course_deg,
                    raw
                ) VALUES (
                    %(device_id)s,
                    NOW(),
                    %(sent_at)s,
                    %(loc_ts)s,
                    %(lat)s,
                    %(lon)s,
                    %(hacc_m)s,
                    %(alt_m)s,
                    %(vacc_m)s,
                    %(speed_mps)s,
                    %(course_deg)s,
                    %(raw)s
                )
                RETURNING id, received_at;
                """,
                {
                    **normalized,
                    "raw": Jsonb(normalized["raw"]),
                },
            )
            created = cur.fetchone()
            conn.commit()

    return (
        jsonify(
            {
                "ok": True,
                "id": created["id"],
                "received_at": created["received_at"].isoformat(),
            }
        ),
        201,
    )


@app.get("/api/v1/gps/latest")
def latest_gps():
    require_auth()

    device_id = request.args.get("device_id", "").strip()
    if not device_id:
        raise APIError("device_id query param is required", 400)

    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    device_id,
                    received_at,
                    sent_at,
                    loc_ts,
                    lat,
                    lon,
                    hacc_m,
                    alt_m,
                    vacc_m,
                    speed_mps,
                    course_deg,
                    raw
                FROM gps_points
                WHERE device_id = %s
                ORDER BY loc_ts DESC
                LIMIT 1;
                """,
                (device_id,),
            )
            row = cur.fetchone()

    if row is None:
        raise APIError("No GPS records found for device_id", 404)

    return jsonify({"ok": True, "item": row_to_response(row)})


@app.get("/api/v1/gps/range")
def range_gps():
    require_auth()

    device_id = request.args.get("device_id", "").strip()
    from_raw = request.args.get("from")
    to_raw = request.args.get("to")
    limit_raw = request.args.get("limit", "500")

    if not device_id:
        raise APIError("device_id query param is required", 400)
    if from_raw is None:
        raise APIError("from query param is required", 400)
    if to_raw is None:
        raise APIError("to query param is required", 400)

    from_ts = parse_iso8601(from_raw, "from")
    to_ts = parse_iso8601(to_raw, "to")

    if from_ts > to_ts:
        raise APIError("from must be less than or equal to to", 400)

    try:
        limit = int(limit_raw)
    except ValueError as exc:
        raise APIError("limit must be an integer", 400) from exc

    if limit < 1 or limit > 5000:
        raise APIError("limit must be between 1 and 5000", 400)

    with get_db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    device_id,
                    received_at,
                    sent_at,
                    loc_ts,
                    lat,
                    lon,
                    hacc_m,
                    alt_m,
                    vacc_m,
                    speed_mps,
                    course_deg,
                    raw
                FROM gps_points
                WHERE device_id = %s
                  AND loc_ts >= %s
                  AND loc_ts <= %s
                ORDER BY loc_ts ASC
                LIMIT %s;
                """,
                (device_id, from_ts, to_ts, limit),
            )
            rows = cur.fetchall()

    return jsonify({"ok": True, "items": [row_to_response(row) for row in rows]})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
