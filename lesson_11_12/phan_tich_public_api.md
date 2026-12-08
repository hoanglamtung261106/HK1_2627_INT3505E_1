# Bài tập về nhà Buổi 11 & 12 — Phân tích API Design Patterns trên GitHub REST API

**API được chọn:** **GitHub REST API** (`https://api.github.com`)  
**Tài liệu đối chiếu:** 5 họ API Design Patterns & Anti-patterns (Slide Buổi 11–12).

---

## 1. Các Design Patterns mà GitHub REST API sử dụng

### Họ 1: CRUD lõi (Standard Methods, Partial Update, Custom Methods)
- **Standard Methods:** Nhất quán trên hầu hết tài nguyên:
  - `GET /users/{username}` (đọc 1 user), `GET /repos/{owner}/{repo}/issues` (liệt kê), `POST /repos/{owner}/{repo}/issues` (tạo mới $\rightarrow$ `201 Created`), `DELETE /repos/{owner}/{repo}/issues/{issue_number}/lock` (xóa).
- **Partial Update (`PATCH`):**
  - Dùng `PATCH /repos/{owner}/{repo}/issues/{issue_number}` với JSON chỉ chứa trường cần sửa (ví dụ `{"state": "closed"}`), tránh bẫy ghi đè mất dữ liệu của `PUT`.
- **Custom Methods (hành vi không phải đọc–ghi thuần):**
  - Ví dụ: `POST /repos/{owner}/{repo}/merges` (thực hiện merge branch), `POST /repos/{owner}/{repo}/dispatches` (kích hoạt workflow event).

### Họ 2: Truy vấn & Batch (Filtering, Pagination)
- **Filtering qua Query Params:**
  - `GET /repos/{owner}/{repo}/issues?state=open&labels=bug&sort=created&direction=desc` — giới hạn các trường được phép lọc thay vì mở endpoint riêng cho từng biến thể.
- **Pagination (Link Header / Cursor & Page):**
  - Trả về danh sách có giới hạn (`per_page`, tối đa 100) kèm header `Link: <...>; rel="next", <...>; rel="last"` giúp client duyệt trang an toàn, tránh trả hàng triệu bản ghi trong 1 response.

### Họ 3: Quan hệ tài nguyên (Reference, Nested, Association Resource)
- **Tham chiếu (Reference) & Nhúng gọn:**
  - Trong payload của một Issue, trường `user` chỉ nhúng gọn thông tin cơ bản (`login`, `id`, `avatar_url`) thay vì toàn bộ profile user.
- **Tổ chức lồng nhau (Nested):**
  - `GET /repos/{owner}/{repo}/issues/{issue_number}/comments` thể hiện rõ quan hệ sở hữu cha–con giữa Issue và Comment.
- **Tài nguyên liên kết (Association Resource):**
  - `GET /orgs/{org}/memberships/{username}` và `PUT /orgs/{org}/memberships/{username}` biểu diễn quan hệ nhiều–nhiều giữa User và Organization kèm metadata riêng (`role: "admin" | "member"`, `state: "active" | "pending"`).

### Họ 4: Bất đồng bộ & Sự kiện (Long-running Operation, Webhook)
- **Long-running Operation (`202 Accepted`):**
  - Khi tạo bản export dữ liệu organization (`POST /orgs/{org}/migrations`), server trả ngay `202 Accepted` kèm `id` của migration để client poll trạng thái (`GET /orgs/{org}/migrations/{migration_id}`) thay vì giữ kết nối HTTP hàng chục phút.
- **Webhook (Event-driven Push):**
  - Hỗ trợ đăng ký webhook cho các sự kiện (`push`, `pull_request`, `issues`). Server chủ động `POST` payload sang URL của client khi sự kiện xảy ra.

### Họ 5: Bền vững (Resilience & Deduplication)
- **Chống trùng & Xác thực Webhook:**
  - Mỗi lần gửi webhook đính kèm header `X-GitHub-Delivery` (UUID duy nhất của delivery) để receiver lưu lại và bỏ qua nếu nhận trùng, cùng chữ ký HMAC `X-Hub-Signature-256` để xác thực nguồn gửi.
- **Rate Limit & Backoff:**
  - Trả header `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` và `Retry-After` khi trả về `403` / `429`, giúp client áp dụng exponential backoff đúng chuẩn.

---

## 2. Anti-patterns tồn tại trong GitHub REST API

Dù thiết kế rất tốt, GitHub REST API vẫn còn một số anti-pattern (đối chiếu Slide trang 38):

### Anti-pattern 1: Hierarchies quá sâu (Deep Nesting)
- **Ví dụ thực tế:**
  - `GET /orgs/{org}/teams/{team_slug}/repos/{owner}/{repo}`
  - `GET /repos/{owner}/{repo}/actions/runs/{run_id}/attempts/{attempt_number}/jobs`
- **Vấn đề:** Đường dẫn lồng quá nhiều cấp (3–4 cấp tài nguyên) làm URL dài, khó nhớ, và tăng sự phụ thuộc cứng vào cấu trúc phân cấp (nếu đổi tên `team_slug` hoặc chuyển repo sang org khác, mọi URL lồng bên dưới đều gãy).
- **Cách cải thiện:** Làm phẳng (flatten) các tài nguyên có ID độc lập toàn cục, ví dụ `GET /jobs/{job_id}` hoặc `GET /teams/{team_id}/repos`.

### Anti-pattern 2: Dùng `PUT` không body cho thao tác bật/tắt (Toggle)
- **Ví dụ thực tế:**
  - `PUT /user/starred/{owner}/{repo}` (star một repo, body rỗng, trả `204 No Content`).
- **Vấn đề:** Theo ngữ nghĩa REST chuẩn, `PUT` dùng để *thay thế toàn bộ biểu diễn* của một tài nguyên. Dùng `PUT` với body rỗng để bật/tắt trạng thái "star" gây nhập nhằng giữa cập nhật tài nguyên và hành động nghiệp vụ.
- **Cách cải thiện:** Dùng tài nguyên liên kết `POST /users/{id}/stars` hoặc custom method rõ nghĩa như `POST /repos/{owner}/{repo}:star`.
