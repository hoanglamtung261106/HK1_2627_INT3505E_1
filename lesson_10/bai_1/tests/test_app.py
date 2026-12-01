import importlib.util
from pathlib import Path

_app_path = Path(__file__).resolve().parent.parent / "app.py"
_spec = importlib.util.spec_from_file_location("bai1_app", _app_path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
app = _mod.app


def test_healthz():
    client = app.test_client()
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_readyz():
    client = app.test_client()
    resp = client.get("/readyz")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ready"}


def test_create_item():
    client = app.test_client()
    resp = client.post("/items", json={"name": "Clean Architecture"})
    assert resp.status_code == 201
    assert resp.get_json()["name"] == "Clean Architecture"
