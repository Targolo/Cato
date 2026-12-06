"""Integration tests: run against both services started by `make up`.

Standard library only, so they need nothing but pytest.
"""

import json
import os
import re
import time
import urllib.request

NOW_TIME_URL = os.environ.get("NOW_TIME_SERVICE_URL", "http://localhost:8080")
EPOCH_URL = os.environ.get("EPOCH_SERVICE_URL", "http://localhost:8081")

# Containers and the test share the host clock; allow a little drift.
CLOCK_TOLERANCE_SECONDS = 5


def test_now_time_service_gets_current_epoch_from_epoch_service() -> None:
    before = time.time()
    with urllib.request.urlopen(f"{NOW_TIME_URL}/now", timeout=10) as response:
        status = response.status
        body = json.load(response)
    after = time.time()

    assert status == 200
    match = re.fullmatch(r"now is (-?\d+)", body["message"])
    assert match, f"unexpected message: {body}"
    # A current epoch can only come from a working call to epoch-service:
    # now-time-service does not compute it itself.
    epoch = int(match.group(1))
    assert before - CLOCK_TOLERANCE_SECONDS <= epoch <= after + CLOCK_TOLERANCE_SECONDS


def test_epoch_service_container_answers_spec_example() -> None:
    request = urllib.request.Request(
        f"{EPOCH_URL}/epoch",
        data=json.dumps({"date": "2026-06-15T10:00:00Z"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        assert response.status == 200
        assert json.load(response) == {"epoch": 1781517600}
