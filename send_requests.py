"""
Sends monthly POST requests for each session defined in sessions.json.
Configuration: copy .env.example to .env and fill in ENDPOINT_URL and API_KEY.
"""

import json
import logging
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv
import os

load_dotenv()

ENDPOINT_URL = os.getenv("ENDPOINT_URL")
API_KEY = os.getenv("API_KEY")
SESSIONS_FILE = Path(__file__).parent / "sessions.json"
LOG_FILE = Path(__file__).parent / "requests.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


def build_payload(session: dict) -> dict:
    session_id = session["SessionId"]
    target_date = datetime.now(timezone.utc) - timedelta(days=5)
    now_utc = target_date.isoformat(timespec="milliseconds").replace("+00:00", "Z")

    message = {**session["Message"], "Time": now_utc, "SessionId": session_id}

    game_reference = message.get("GameReference")
    if game_reference:
        message["GameReference"] = re.sub(
            r"^\d{8}", target_date.strftime("%Y%m%d"), game_reference
        )

    return {
        "Context": {
            **session["Context"],
            "SessionId": session_id,
        },
        "Message": message,
    }


def send(session: dict) -> bool:
    session_id = session["SessionId"]
    payload = build_payload(session)

    try:
        response = requests.post(
            ENDPOINT_URL,
            json=payload,
            headers={
                "x-api-key": API_KEY,
                "Content-Type": "application/json",
            },
            timeout=30,
        )
        response.raise_for_status()
        log.info("OK  session=%s  status=%d", session_id, response.status_code)
        return True
    except requests.HTTPError as exc:
        log.error("HTTP error  session=%s  status=%d  body=%s",
                  session_id, exc.response.status_code, exc.response.text[:500])
    except requests.RequestException as exc:
        log.error("Request failed  session=%s  error=%s", session_id, exc)
    return False


def main():
    if not ENDPOINT_URL or not API_KEY:
        log.error("ENDPOINT_URL and API_KEY must be set in .env")
        sys.exit(1)

    sessions = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
    log.info("Starting run — %d session(s) to process", len(sessions))

    ok = sum(send(s) for s in sessions)
    failed = len(sessions) - ok
    log.info("Done — %d succeeded, %d failed", ok, failed)

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
