from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

import jwt
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app_secure import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test_posts.db"),
            "RATELIMIT_STORAGE_URI": "memory://",
            "FORCE_HTTPS": False,
        }
    )
    return app.test_client()


def get_token(client, username="alice", password="secret123"):
    resp = client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 200
    return resp.get_json()["access_token"]


def test_security_headers_present(client):
    resp = client.get("/posts")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "default-src 'none'" in resp.headers.get("Content-Security-Policy", "")
    assert "no-store" in resp.headers.get("Cache-Control", "")


def test_jwt_missing_invalid_expired_returns_401(client):
    # Thieu token
    assert client.post("/posts", json={"title": "T", "content": "C"}).status_code == 401
    # Token sai chu ky
    assert (
        client.post(
            "/posts",
            headers={"Authorization": "Bearer invalid.jwt.token"},
            json={"title": "T", "content": "C"},
        ).status_code
        == 401
    )
    # Token het han
    expired = jwt.encode(
        {
            "sub": "alice",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
        },
        "dev-secret-key-for-lesson10-bai2-32bytes!",
        algorithm="HS256",
    )
    assert (
        client.post(
            "/posts",
            headers={"Authorization": f"Bearer {expired}"},
            json={"title": "T", "content": "C"},
        ).status_code
        == 401
    )


def test_input_validation_and_crud_and_bola(client):
    alice_token = get_token(client, "alice")
    bob_token = get_token(client, "bob")

    # Input validation -> 400
    bad = client.post(
        "/posts",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"title": "", "content": "ok"},
    )
    assert bad.status_code == 400

    # Tao post hop le -> 201
    created = client.post(
        "/posts",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"title": "API Security", "content": "4 layers of defense"},
    )
    assert created.status_code == 201
    pid = created.get_json()["id"]

    # Bob xoa bai cua Alice -> 403 Forbidden (BOLA)
    forbidden = client.delete(
        f"/posts/{pid}", headers={"Authorization": f"Bearer {bob_token}"}
    )
    assert forbidden.status_code == 403

    # Alice xoa bai cua minh -> 204
    deleted = client.delete(
        f"/posts/{pid}", headers={"Authorization": f"Bearer {alice_token}"}
    )
    assert deleted.status_code == 204


def test_rate_limit_429(client):
    token = get_token(client, "alice")
    headers = {"Authorization": f"Bearer {token}"}
    statuses = []
    for i in range(11):
        r = client.post(
            "/posts",
            headers=headers,
            json={"title": f"Post {i}", "content": "Rate limit check"},
        )
        statuses.append(r.status_code)
    assert statuses[:10] == [201] * 10
    assert statuses[10] == 429
