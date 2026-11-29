import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.security import request_limiter


@pytest.fixture(autouse=True)
def reset_process_local_limits():
    with request_limiter._lock:
        request_limiter._events.clear()
    yield

