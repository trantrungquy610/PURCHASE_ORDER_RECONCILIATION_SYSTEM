# SPOX · Đối chiếu Purchase Order

Đề tài 02 · SPOX chạy cục bộ với React, FastAPI và PostgreSQL 17. Nhập Excel hoặc quét PDF bằng RapidOCR, kiểm tra dữ liệu, đối chiếu theo PO và Line, xem gợi ý mã, xác nhận hệ số UOM và chạy lại theo phiên bản.

## Chạy demo trên Windows

Bật Docker Desktop ở chế độ Linux containers. Tại thư mục gốc, dùng PowerShell với Python 3.12.

```powershell
python tools/init_env.py
docker compose up -d --wait db
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U spox -d spox -f /docker-entrypoint-initdb.d/002_jobs.sql
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U spox -d spox -f /docker-entrypoint-initdb.d/003_pdf.sql
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U spox -d spox -f /docker-entrypoint-initdb.d/004_labels.sql
docker compose up -d --build --wait web
```

Mở [SPOX](http://127.0.0.1:8135). Khi khởi tạo volume trống, PostgreSQL tự chạy [migration 001](migrations/001_excel.sql), [002](migrations/002_jobs.sql), [003](migrations/003_pdf.sql) và [004](migrations/004_labels.sql). Lệnh psql ở trên bổ sung schema cho volume cũ và chạy lại được. Giữ nguyên mật khẩu trong `.env` cho các lần sau. Không chia sẻ file này. Dùng `docker compose stop` để dừng mà vẫn giữ dữ liệu. Không xóa volume nếu cần lịch sử.

Đăng nhập bằng `admin` và giá trị `APP_PASSWORD` trong `.env` do script tạo. Chạy lại script trên máy đã có database để bổ sung mật khẩu mà vẫn giữ mật khẩu PostgreSQL. CLI nhập liệu cũng yêu cầu mật khẩu này. Cookie HttpOnly có thời hạn 8 giờ. Đăng xuất hoặc khởi động lại web sẽ kết thúc phiên. Chỉ dùng một tiến trình web trên loopback. Không chia sẻ .env hoặc đưa bản demo lên mạng.

**Luồng PDF** · Trong **Bộ chứng từ**, mở bộ và chọn **Mở OCR và kiểm tra**. Chọn hai PDF hoặc mở bản nháp. Kiểm tra mọi trang trước khi gửi D365 và ECUS để đối chiếu. Xem [hướng dẫn OCR và kiểm thử](docs/PDF%20OCR.md).

**Luồng Excel**

1. Từ **Tổng quan**, bấm **Đối chiếu** để xem bộ hiện có. Hoặc chọn **Tạo bộ chứng từ**, nhập mã, nhà cung cấp và PO, rồi tải Invoice và PL chung hoặc riêng cùng D365 và ECUS. Xem [hướng dẫn quản lý bộ](docs/Quan%20ly%20bo.md).
2. Chọn **Nhập và đối chiếu** một lần rồi đợi. Lọc **Không tìm thấy** và mở dòng để xem khóa nào thiếu. So sánh với một dòng **Cần xem**. Mở phần nguồn để kiểm tra công thức và các ứng viên.
3. Mở phiên bản mới nhất, chọn dòng rồi vào **Điều chỉnh và chạy lại**. Xem [hướng dẫn Excel v2](docs/Excel%20v2.md). Dùng phiên bản nhập mới nếu thay workbook. Ghi nhận review tách biệt với điều chỉnh dữ liệu.

[Kiến trúc và ERD](docs/Kien%20truc.md) · [Mapping, thuật toán và API](docs/Excel%20v1.md) · [OpenAPI](docs/openapi.json)

## Kiểm thử và nhập qua CLI

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt httpx
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Khi mã bộ chưa tồn tại, chạy `.\.venv\Scripts\python.exe tools/import_excel.py assignment/original/265215`. Tên thư mục làm mã bộ. Nếu mã đã tồn tại, dùng trang chi tiết để thêm phiên bản. Để kiểm tra riêng frontend trên Node.js 22.20, chạy `npm ci` rồi `npm run build`.

Kiểm thử PostgreSQL trên Docker đang chạy bằng PowerShell. Test dùng dữ liệu giả lập và rollback các bản ghi thử.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding utf8 tests/integration_jobs.py | docker compose exec -T web python -
```

## Khảo sát nguồn và OCR

Xem [AGENTS.md](AGENTS.md) để biết quy ước phát triển. Báo cáo nội bộ `docs/Khao sat du lieu.md` được Git bỏ qua. Khi có bộ gốc trên máy, có thể chạy lại thống kê bằng PowerShell.

```powershell
python -m venv .venv-profile
.\.venv-profile\Scripts\python.exe -m pip install -r tools/requirements-profile.txt
.\.venv-profile\Scripts\python.exe tools/profile_inputs.py
```

## Bắt đầu trên Windows

Mở PowerShell tại thư mục chứa README. Máy hiện tại đã cài Graphify trong `.venv-graphify`. Chạy lần lượt để kiểm thử, cập nhật đồ thị và tra cứu hàm.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
python tools/graph.py
python tools/graph.py select_candidate
```

Trên máy mới, cài Python 3.12 rồi chuẩn bị môi trường trước khi chạy các lệnh trên.

```powershell
python -m venv .venv-graphify
.\.venv-graphify\Scripts\python.exe -m pip install -r tools/requirements-graphify.txt
winget install --id Obsidian.Obsidian --exact --source winget --scope user
```

Trong Obsidian chọn **Open folder as vault** → **Open** → thư mục `docs`. Mở [00 - Bat dau](docs/00%20-%20Bat%20dau.md) hoặc đọc [hướng dẫn hai công cụ](docs/Cong%20cu.md).

## Cấu trúc dự án

```text
assignment/original/          Tài liệu gốc, chỉ đọc, bỏ qua trong Git
src/
  frontend/                   React + TypeScript + CSS
  backend/
    api/                      FastAPI, phiên bản và review
    extraction/               Phân loại, OCR và đọc bảng
    mapping/                  Nhập D365, ECUS và chuẩn hóa
    reconciliation/           Chọn dòng, so sánh, giải thích kết quả
  graphify-out/               Đồ thị sinh tự động, bỏ qua trong Git
migrations/                   Phiên bản schema PostgreSQL
tests/                        Kiểm thử quy tắc nghiệp vụ
tools/                        Graphify CLI và script tạo đồ thị
docs/                         Vault Obsidian, thiết kế và kế hoạch
```

Giữ file gốc ngoài `src/`. Ứng dụng lưu dữ liệu đã đọc và công thức theo cột trong volume PostgreSQL, không lưu lại toàn bộ file upload.

## Quản lý bài làm

- Dùng Git và commit theo từng phần chạy được. Chạy `git status --short --ignored` để kiểm tra trước khi thêm file. Không đẩy dữ liệu, bản trích xuất, đồ thị hoặc khóa API lên remote.
- Đề bài yêu cầu dữ liệu thật khi demo. Các mã trong unit test chỉ dùng để kiểm tra logic. Giữ nguyên file nguồn, tránh dịch vụ AI bên ngoài khi chưa có phép. Kiểm tra quyền đồng bộ vì thư mục nằm trong OneDrive.
- Công cụ AI đã dùng gồm OpenAI Codex để thiết kế, viết mã, tài liệu và kiểm thử, RapidOCR để nhận diện chữ trong PDF cục bộ trên web và trong khảo sát. Graphify chạy phân tích cú pháp cục bộ.
