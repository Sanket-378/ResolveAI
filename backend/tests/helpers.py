from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def authenticated_client() -> TestClient:
    client = TestClient(app)
    result = client.post("/api/auth/register", json={"full_name": "Test Employee", "email": f"test-{uuid4().hex}@example.test", "password": "correct horse battery staple"})
    assert result.status_code == 200, result.text
    csrf = client.cookies.get("resolveai_csrf")
    assert csrf
    client.headers.update({"X-CSRF-Token": csrf})
    return client
