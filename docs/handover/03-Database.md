# 03. Cơ sở dữ liệu và migration

Mục 7.3, đề 02. PostgreSQL 17 lưu 12 bảng, 3 view nghiệp vụ và kiểu `outcome` sau migration 005. [Sơ đồ ERD](../Kien%20truc.md#erd-chính) giải thích quan hệ. [Các file SQL](../../migrations/) là đặc tả thực thi của kiểu, mặc định, khóa và ràng buộc.

## 1. Cài đặt và nâng cấp

| Thứ tự | Phạm vi |
|---|---|
| [001_excel.sql](../../migrations/001_excel.sql) | Khởi tạo `outcome` và 7 bảng lõi. Chỉ dùng khi khởi tạo mới. |
| [002_jobs.sql](../../migrations/002_jobs.sql) | Bổ sung nhà cung cấp, PO khai báo và `job_summary`. |
| [003_pdf.sql](../../migrations/003_pdf.sql) | Bản OCR, ảnh xem trước và nhật ký sửa. |
| [004_labels.sql](../../migrations/004_labels.sql) | Lịch sử nhãn chuẩn mã hàng. |
| [005_trash.sql](../../migrations/005_trash.sql) | Xóa mềm, lịch sử xóa/khôi phục và hai view dữ liệu đang hoạt động. |

**Máy mới.** Từ gốc repo làm theo [README](../../README.md#chạy-demo-trên-windows). Docker Compose gắn `migrations/` chỉ đọc tại `/docker-entrypoint-initdb.d`. Khi khởi tạo volume trống, PostgreSQL chạy các file theo thứ tự tên. Thay file SQL trên máy không tự nâng cấp volume đang có.

**Volume cũ đã có 001.** Sao lưu theo quy trình nội bộ và kiểm tra đúng volume trước khi nâng cấp. Giữ nguyên thông tin kết nối. Khi web không nhận yêu cầu ghi, chạy trong PowerShell từ gốc repo với các file SQL của phiên bản cần triển khai.

```powershell
docker compose up -d --wait db
if ($LASTEXITCODE -ne 0) { throw "Database chưa sẵn sàng" }
foreach ($file in '002_jobs.sql','003_pdf.sql','004_labels.sql','005_trash.sql') {
    docker compose exec -T db psql -U spox -d spox -v ON_ERROR_STOP=1 -f "/docker-entrypoint-initdb.d/$file"
    if ($LASTEXITCODE -ne 0) { throw "Dừng ở $file" }
}
docker compose up -d --build --wait web
docker compose ps
```

Mỗi file có giao dịch riêng. Nếu lỗi, các file đã hoàn tất vẫn có hiệu lực. Kiểm tra schema trước khi chạy lại. 002–005 dùng `IF NOT EXISTS` hoặc `CREATE OR REPLACE VIEW`, không tự sửa bảng cũ sai kiểu. Repo chưa có bảng theo dõi migration hay script hạ phiên bản. Không chạy lại 001 trên DB đã có bảng, không xóa volume để xử lý lỗi.

## 2. Từ điển dữ liệu

PK là khóa chính, FK là khóa ngoại. Dấu `?` chỉ cột cho phép SQL NULL, các cột khác bắt buộc. `id` đơn là `bigint GENERATED ALWAYS AS IDENTITY`. Mọi `created_at` là `timestamptz` mặc định `now()`. Các tọa độ `sheet_no, row_no, page_no` là `integer`, ứng dụng đếm từ 1. Các ID tham chiếu là `bigint`.

### Bộ và phiên bản

| Bảng | Cột và ý nghĩa |
|---|---|
| `jobs` | `id` PK, `label text` mã bộ dài 1–80 sau trim, `vendor text` bên bán mặc định rỗng, `declared_pos text[]` danh sách PO khai báo mặc định rỗng, `created_at`, `deleted_at timestamptz?` thời điểm xóa mềm. |
| `runs` | `id` PK, `job_id` FK tới jobs, `created_at`, `rules_version text` là `excel-v2` hoặc `pdf-v1`, `manifest jsonb` mô tả nguồn và phiên bản, `warnings jsonb` thống kê PL chưa ghép và Line xung đột. |

Ứng dụng khóa theo tên và kiểm tra trùng `label` không phân biệt hoa thường, kể cả bộ trong thùng rác. SQL chưa đặt UNIQUE trên tên. `manifest.revision.parent` là ID lần cha trong JSON, không có FK riêng. Khi lần chạy bắt nguồn từ PDF, `manifest.extraction_id` và `ocr_revision` chỉ về bản OCR đã xác nhận.

### Dữ liệu chụp tại từng lần chạy

Ba bảng sau có `run_id` FK tới `runs.id`. Dữ liệu tham chiếu được sao chép theo từng lần chạy để có thể tra cứu lại đúng phiên bản. Xem [ánh xạ từng trường](05-Mapping.md).

| Bảng và PK | Cột còn lại |
|---|---|
| `d365_lines(run_id, po, line_no)` | `po text` và `line_no text` trong khóa phải khác rỗng. `item text` là mã phục vụ tra cứu, `sources jsonb` là mảng các nguồn không rỗng, `conflicts text[]` liệt kê trường khác nhau. |
| `ecus_items(run_id, sheet_no, row_no)` | `part text` từ Part Number, `source jsonb` là bản ghi đầy đủ. Cho phép nhiều dòng cùng part. |
| `document_lines(run_id, sheet_no, row_no)` | `kind text` nhận invoice hoặc packing, `po text`, `item text`, `unit text`, `qty numeric?`, `unit_price numeric?`, `amount numeric?`, `source jsonb` chứa dữ liệu gốc, chuẩn hóa, công thức hoặc thông tin OCR và quy đổi nếu có. |

Các cột văn bản bắt buộc vẫn có thể chứa chuỗi rỗng nếu SQL không có CHECK khác. Dữ liệu số thiếu lưu NULL. Hệ thống không lưu toàn bộ tệp tải lên, cần giữ file nguồn ngoài repo theo quyền của đơn vị quản lý.

### Kết quả và quyết định

| Bảng | Cột và ràng buộc |
|---|---|
| `results` | PK `(run_id, sheet_no, row_no)`. `kind text` tự sinh cố định invoice. FK bốn cột gồm kind bảo đảm chỉ dòng hóa đơn mới có kết quả. `selected_po text?` và `selected_line text?` cùng NULL hoặc cùng có giá trị và cùng run tham chiếu PK D365. UNIQUE trên bộ ba đó ngăn dùng lại Line đã chọn. |
| `results`, phần giải thích | `status outcome` nhận MATCH, MISMATCH, MISSING, REVIEW hoặc NOT_FOUND. `checks jsonb` lưu kết luận từng trường, `evidence jsonb` giữ nguồn, ứng viên, gợi ý và quy đổi. |
| `reviews` | `id` PK, `(run_id, sheet_no, row_no)` FK tới results, `actor text` 1–80 ký tự, `decision text` nhận CONFIRM hoặc REOPEN, `note text` 1–500 ký tự, `created_at`. Mỗi thao tác tạo một sự kiện. |

### OCR, nhãn chuẩn và thùng rác

| Bảng | Cột và ý nghĩa |
|---|---|
| `extractions` | `id` PK, `job_id` FK tới jobs, `actor text` người quét, `created_at`, `original jsonb` trang OCR gốc, `working jsonb` trang làm việc, `revision integer` bắt đầu từ 0. `run_id bigint?` FK duy nhất tới lần xác nhận ban đầu, `confirmed_at timestamptz?`, `confirmed_by text?`, `deleted_at timestamptz?` chỉ được đặt khi chưa có run. |
| `extraction_pages` | PK `(extraction_id, page_no)`, `preview bytea` ảnh JPEG. Số trang logic dương. |
| `extraction_edits` | PK `(extraction_id, revision)`, `revision integer` là lần sửa, `actor text`, `note text`, `changes jsonb` các thay đổi theo trang, hàng và trường, `created_at`. |
| `item_labels` | PK `(extraction_id, page_no, row_no, version)`. Tọa độ và `version integer` dương. `item text?` là mã xác minh, NULL ghi nhận rút nhãn. `actor text`, `created_at`. Phiên bản nhãn độc lập với revision bản nháp. |
| `trash_events` | `id` PK, `job_id` FK tới jobs, `extraction_id bigint?` FK tới extractions, NULL khi tác động cả bộ. `action text` là DELETE hoặc RESTORE, `actor text`, `created_at`. |

Mỗi `extraction_id` ở các bảng con tham chiếu `extractions.id`. Xóa mềm chỉ thay đổi trạng thái bộ. Khôi phục bộ không tự khôi phục bản nháp đã xóa riêng.

Xóa vĩnh viễn sử dụng khóa hàng trên jobs và các khóa ngoại hiện có. Trong một giao dịch, hàm `purge` xóa nhật ký thùng rác của bộ, dữ liệu con của OCR rồi các bản trích xuất, review và kết quả, dòng chứng từ và bảng tham chiếu theo lần chạy, cuối cùng là runs và jobs. Không giữ nhật ký riêng sau khi xóa vĩnh viễn.

## 3. View và chỉ mục

- `active_runs` chỉ lấy lần chạy của bộ chưa xóa. `active_extractions` yêu cầu cả bộ và bản OCR chưa xóa.
- `job_summary` chọn run có ID lớn nhất mỗi bộ. API lọc thêm `jobs.deleted_at IS NULL`. `missing` gộp MISSING và NOT_FOUND. `pending` đếm dòng khác MATCH mà sự kiện cuối chưa phải CONFIRM. Bộ chưa có run là DRAFT, còn pending là REVIEW, còn lại DONE. DONE vẫn có thể chứa sai lệch đã xem.
- `history` hỗ trợ lấy run mới nhất, `candidates` và `parts` hỗ trợ tra PO/mã và Part Number, `by_status` hỗ trợ lọc kết quả, `review_history` và `job_extractions` hỗ trợ xem lịch sử. Khóa chính tự có chỉ mục riêng.

## 4. Kiểm tra sau triển khai

Lệnh chỉ đọc sau in tên và kiểu đối tượng trong schema, không in dữ liệu chứng từ. So tên bảng với danh sách trên, kiểm tra đủ ba view. Dùng `\d+ results` trong psql để kiểm tra hai FK ghép và UNIQUE.

```powershell
docker compose exec -T db psql -U spox -d spox -c "SELECT table_name, table_type FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name"
```

Truy vấn dưới đây chỉ trả số lần chạy có chênh lệch giữa số dòng Invoice và số kết quả. Kỳ vọng 0, kể cả DB rỗng. Đây là kiểm tra tính đầy đủ, không thay cho kiểm thử [quy tắc matching](06-Matching.md).

```sql
SELECT count(*) AS inconsistent_runs
FROM runs r
WHERE (SELECT count(*) FROM document_lines d
       WHERE d.run_id = r.id AND d.kind = 'invoice')
   <> (SELECT count(*) FROM results x WHERE x.run_id = r.id);
```
