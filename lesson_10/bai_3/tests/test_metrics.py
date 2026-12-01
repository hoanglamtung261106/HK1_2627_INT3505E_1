import importlib.util
from pathlib import Path

_app_path = Path(__file__).resolve().parent.parent / "app.py"
_spec = importlib.util.spec_from_file_location("bai3_app", _app_path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
app = _mod.app


def test_endpoints_and_prometheus_metrics():
    client = app.test_client()

    assert client.get("/health").status_code == 200
    assert client.post("/orders").status_code == 201
    assert client.get("/error").status_code == 500

    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    text = metrics_resp.get_data(as_text=True)

    assert "flask_http_request_duration_seconds_bucket" in text
    assert "flask_http_request_total" in text
    assert 'status="201"' in text
    assert 'status="500"' in text
