import os
import random
import time
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:5000/api/v1/gps/ingest")
API_TOKEN = os.getenv("API_TOKEN", "")
DEVICE_ID = os.getenv("DEVICE_ID", "demo-device-001")
BASE_LAT = float(os.getenv("BASE_LAT", "25.6866"))
BASE_LON = float(os.getenv("BASE_LON", "-100.3161"))
INTERVAL_SECONDS = float(os.getenv("INTERVAL_SECONDS", "2"))

if not API_TOKEN:
    raise RuntimeError("Missing API_TOKEN env var for gps_client.py")


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def jitter(value: float, delta: float = 0.00015) -> float:
    return value + random.uniform(-delta, delta)


def generate_payload() -> dict:
    speed = max(0.0, random.uniform(0.1, 4.0))
    course = random.uniform(0, 359.9)

    return {
        "device_id": DEVICE_ID,
        "sent_at": iso_now(),
        "location": {
            "lat": round(jitter(BASE_LAT), 7),
            "lon": round(jitter(BASE_LON), 7),
            "hacc_m": round(random.uniform(3.0, 12.0), 2),
            "alt_m": round(random.uniform(510, 530), 2),
            "vacc_m": round(random.uniform(5.0, 18.0), 2),
            "speed_mps": round(speed, 2),
            "course_deg": round(course, 1),
            "loc_ts": iso_now(),
        },
        "meta": {
            "source": "python-simulator",
            "note": "class-demo",
        },
    }


def main() -> None:
    headers = {
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json",
    }

    print(f"Sending GPS points to {API_URL} every {INTERVAL_SECONDS}s")
    print(f"device_id={DEVICE_ID}")

    while True:
        payload = generate_payload()
        try:
            response = requests.post(API_URL, json=payload, headers=headers, timeout=10)
            print(response.status_code, response.text)
        except requests.RequestException as exc:
            print(f"Request failed: {exc}")

        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
