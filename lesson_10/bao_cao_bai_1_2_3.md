# Báo cáo thực hành Lesson 10 — Service Operation (Bài 1, 2, 3)

Báo cáo tổng hợp mã nguồn, lệnh chạy và kết quả kiểm thử thực tế cho 3 bài tập cuối trong `SOA-B10 - Service_Operation.pptx (1).pdf`.

---

## 1. Tổng kết kiểm thử tự động (`pytest`)

Chạy toàn bộ test suite cho cả 3 thư mục bằng lệnh:

```powershell
.\.venv\Scripts\python.exe -m pytest lesson_10\bai_1\tests lesson_10\bai_2\tests lesson_10\bai_3\tests -v
```

```text
lesson_10/bai_1/tests/test_app.py::test_healthz PASSED                   [ 12%]
lesson_10/bai_1/tests/test_app.py::test_readyz PASSED                    [ 25%]
lesson_10/bai_1/tests/test_app.py::test_create_item PASSED               [ 37%]
lesson_10/bai_2/tests/test_security.py::test_security_headers_present PASSED [ 50%]
lesson_10/bai_2/tests/test_security.py::test_jwt_missing_invalid_expired_returns_401 PASSED [ 62%]
lesson_10/bai_2/tests/test_security.py::test_input_validation_and_crud_and_bola PASSED [ 75%]
lesson_10/bai_2/tests/test_security.py::test_rate_limit_429 PASSED       [ 87%]
lesson_10/bai_3/tests/test_metrics.py::test_endpoints_and_prometheus_metrics PASSED [100%]

============================== 8 passed in 0.38s ==============================
```

---

## 2. Bài 1 — Dockerfile & GitHub Actions CI/CD (`bai_1/`)

- **Mã nguồn:**
  - [bai_1/app.py](bai_1/app.py): Flask API cung cấp `GET /healthz`, `GET /readyz`, `GET/POST /items`.
  - [bai_1/Dockerfile](bai_1/Dockerfile): Multi-stage build (`python:3.12-slim`), cài thư viện qua venv `/opt/venv`, chạy Gunicorn với user non-root `65532:65532`.
  - [bai_1/.github/workflows/ci.yml](bai_1/.github/workflows/ci.yml): Chạy job `test` (`pytest -q`), sau đó `publish` build Docker image tag theo `${{ github.sha }}` và push lên `ghcr.io`.
  - [bai_1/requirements.txt](bai_1/requirements.txt) & [bai_1/tests/test_app.py](bai_1/tests/test_app.py).

- **Kết quả chạy server thực tế (`127.0.0.1:8000`):**
  ```text
  GET /healthz -> HTTP 200 | {"status":"ok"}
  GET /readyz  -> HTTP 200 | {"status":"ready"}
  GET /items   -> HTTP 200 | [{"id":1,"name":"SOA Book"}]
  POST /items  -> HTTP 201 | {"id":2,"name":"Docker CI Item"}
  ```

- **Lưu ý triển khai:** Nếu muốn GitHub Actions tự động chạy trên repo hiện tại (`practice`), copy file `ci.yml` lên `.github/workflows/` ở gốc repo kèm `working-directory: lesson_10/bai_1`. (Máy hiện chưa cài Docker nên bước `docker build`/`push` kiểm tra qua cú pháp YAML và chạy trên GitHub Actions).

---

## 3. Bài 2 — 4 lớp bảo vệ Flask API (`bai_2/`)

- **Mã nguồn:** [bai_2/app_secure.py](bai_2/app_secure.py), [bai_2/requirements.txt](bai_2/requirements.txt), [bai_2/tests/test_security.py](bai_2/tests/test_security.py).
- **4 lớp bảo vệ đã cài đặt:**
  1. **Secrets qua Environment:** Đọc `JWT_SECRET`, `DATABASE_PATH`, `RATELIMIT_STORAGE_URI`, `FORCE_HTTPS`; tắt `DEBUG = False`.
  2. **Security Headers (`Flask-Talisman`):** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: default-src 'none'`, `Cache-Control: no-store`.
  3. **Rate Limiting (`Flask-Limiter`):** Giới hạn `5/minute` cho `POST /auth/login` (theo IP) và `10/minute` cho `POST /posts` (theo JWT `sub` hoặc IP), trả `429` kèm `Retry-After`.
  4. **JWT Auth + Input Validation + SQLite Parameterized Query + BOLA:** Kiểm tra chữ ký HS256/`exp`/`sub`, validate chiều dài `title`/`content` (`1..100` / `1..500`), truy vấn tham số `?`, chặn xóa bài người khác (`403 Forbidden`).

- **Kết quả chạy server thực tế (`127.0.0.1:5000`):**
  ```text
  GET /posts -> HTTP 200
    Headers: X-Content-Type-Options: nosniff | X-Frame-Options: DENY | Content-Security-Policy: default-src 'none' | Cache-Control: no-store | X-RateLimit-Limit: 50 | X-RateLimit-Remaining: 48
    Body: []

  POST /posts (thiếu token) -> HTTP 401 | {"err":"missing token"}
  POST /auth/login (alice)  -> HTTP 200 | token_type=Bearer
  POST /posts (title rỗng)  -> HTTP 400 | {"err":"invalid title (1..100 chars)"}
  POST /posts (hợp lệ)      -> HTTP 201 | {"content":"4 layers active","id":1,"owner":"alice","title":"Secure API"}
  DELETE /posts/1 (bob xóa bài alice) -> HTTP 403 | {"err":"forbidden"}
  POST /posts vượt 10 req/phút -> HTTP 429 | {"error":"too many requests"} | Retry-After=60
  ```

---

## 4. Bài 3 — Monitoring với Prometheus & Grafana RED (`bai_3/`)

- **Mã nguồn:**
  - [bai_3/app.py](bai_3/app.py): Flask API tích hợp `PrometheusMetrics(app)` lộ endpoint `/metrics` cùng `/orders`, `/health`, `/slow`, `/error`.
  - [bai_3/prometheus.yml](bai_3/prometheus.yml): Scrape `app:8000/metrics` mỗi `10s`, nạp `rules/alert.yml`.
  - [bai_3/rules/alert.yml](bai_3/rules/alert.yml): 2 alert rules (`ApiP95High` khi `p95 > 1s` trong `5m`, và `ApiHigh5xxErrorRate` khi `5xx > 5%`).
  - [bai_3/docker-compose.yml](bai_3/docker-compose.yml) & [bai_3/grafana/dashboards/red_dashboard.json](bai_3/grafana/dashboards/red_dashboard.json): Stack `app` + `prometheus` + `grafana` cấu hình sẵn 4 panel RED (*Rate*, *Errors 5xx %*, *Duration p95*, *Requests by Endpoint & Status*).

- **Kết quả chạy server thực tế (`127.0.0.1:8000`) & output `/metrics`:**
  ```text
  GET /health  -> HTTP 200 (2.4 ms)   | ok
  POST /orders -> HTTP 201 (3.7 ms)   | {"id":42,"status":"created"}
  GET /slow    -> HTTP 200 (253.8 ms) | {"status":"slow_ok"}
  GET /error   -> HTTP 500 (3.8 ms)   | {"error":"simulated internal error"}
  GET /metrics -> HTTP 200 (9311 bytes)

  Trích xuất RED metrics thực tế từ /metrics:
    flask_http_request_duration_seconds_count{method="GET",path="/health",status="200"} 2.0
    flask_http_request_duration_seconds_sum{method="GET",path="/health",status="200"} 0.00010669988114386797
    flask_http_request_duration_seconds_count{method="POST",path="/orders",status="201"} 1.0
    flask_http_request_duration_seconds_sum{method="POST",path="/orders",status="201"} 6.869994103908539e-05
    flask_http_request_duration_seconds_count{method="GET",path="/slow",status="200"} 1.0
    flask_http_request_duration_seconds_sum{method="GET",path="/slow",status="200"} 0.25089999998454005
    flask_http_request_duration_seconds_count{method="GET",path="/error",status="500"} 1.0
    flask_http_request_duration_seconds_sum{method="GET",path="/error",status="500"} 6.0399994254112244e-05
    flask_http_request_total{method="GET",status="200"} 3.0
    flask_http_request_total{method="POST",status="201"} 1.0
    flask_http_request_total{method="GET",status="500"} 1.0
  ```

- **Lưu ý triển khai:** Máy hiện chưa cài Docker Desktop nên mới chạy và kiểm chứng trực tiếp Flask `/metrics` server; khi chuyển sang máy có Docker, chạy `docker compose up -d --build` trong `bai_3/` rồi truy cập Grafana (`http://127.0.0.1:3000`, `admin`/`admin`) để xem dashboard **Flask API - RED Dashboard** và xuất ảnh PNG.
