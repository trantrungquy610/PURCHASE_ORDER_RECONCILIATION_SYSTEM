# Kiến trúc SPOX · Excel và PDF

[[00 - Bat dau|Trang chính]] · [[Excel v1|Mô hình dữ liệu, mapping và API]] · [[Doi chieu|Yêu cầu nghiệp vụ]]

## Phạm vi đang chạy

React + TypeScript biên dịch bằng Vite, FastAPI phục vụ giao diện và API cùng origin. PostgreSQL 17 chỉ nằm trong mạng Docker Compose. Cổng web gắn với 127.0.0.1. [[Excel v2]] bổ sung chỉnh sửa và quy đổi. [[Quan ly bo]] mô tả xác thực, Dashboard và Job theo [migration 002](../migrations/002_jobs.sql). [[PDF OCR]] mô tả phân loại, nhận dạng và xác nhận theo [migration 003](../migrations/003_pdf.sql). Ứng dụng dành cho demo nội bộ một người dùng.

```mermaid
flowchart LR
  UI[React] -->|3 hoặc 4 XLSX| API[FastAPI]
  UI -->|2 PDF| API
  API --> OCR[OpenCV và RapidOCR]
  OCR --> Draft[Bản nháp và ảnh trang]
  Draft -->|Kiểm tra cùng D365 và ECUS| I
  Draft -->|Lưu ảnh và dữ liệu| DB
  DB -->|Ảnh và nhãn độc lập| M[Exact Match và CER]
  M --> UI
  API --> X[Đọc nhãn và công thức]
  X --> I[Chỉ mục D365 và ECUS]
  I --> R[Đối chiếu từng dòng]
  R -->|Xem trước PDF| UI
  R -->|Nhập Excel hoặc xác nhận PDF| T[Ghi nguyên tử]
  T --> DB[(PostgreSQL)]
  UI -->|Xác nhận hoặc mở lại| API
  API -->|Đọc phiên bản và ghi review| DB
```

Trong `src/backend`, extraction/excel.py đảm nhiệm cấu trúc nguồn, mapping/indexes.py xử lý xung đột và chỉ mục, reconciliation/engine.py tính trạng thái thuần, api/main.py điều phối và ghi dữ liệu. selection.py là ví dụ chọn dòng ban đầu, không phải bộ xử lý chính. Giao diện nằm trong `src/frontend`.

## ERD chính

```mermaid
erDiagram
    jobs ||--o{ runs : versions
    jobs ||--o{ extractions : drafts
    jobs ||--o{ trash_events : lifecycle
    extractions o|--o{ trash_events : draft_events
    extractions ||--|{ extraction_pages : previews
    extractions ||--o{ extraction_edits : corrections
    extractions ||--o{ item_labels : transcriptions
    extractions o|--o| runs : confirmed
    runs ||--|{ document_lines : contains
    runs ||--|{ d365_lines : snapshots
    runs ||--|{ ecus_items : snapshots
    document_lines ||--o| results : invoice
    d365_lines o|--o| results : selected
    results ||--o{ reviews : history
    jobs {
        bigint id PK
        timestamptz deleted_at
        text label
        text vendor
        text_array declared_pos
    }
    extractions {
        bigint id PK
        timestamptz deleted_at
        bigint job_id FK
        bigint run_id FK,UK
        jsonb original
        jsonb working
        int revision
        text actor
        text confirmed_by
        timestamptz confirmed_at
    }
    trash_events {
        bigint id PK
        bigint job_id FK
        bigint extraction_id FK
        text action
        text actor
        timestamptz created_at
    }
    extraction_pages {
        bigint extraction_id PK,FK
        int page_no PK
        bytea preview
    }
    extraction_edits {
        bigint extraction_id PK,FK
        int revision PK
        text actor
        text note
        jsonb changes
    }
    item_labels {
        bigint extraction_id PK,FK
        int page_no PK
        int row_no PK
        int version PK
        text item
        text actor
        timestamptz created_at
    }
    runs {
        bigint id PK
        bigint job_id FK
        text rules_version
        jsonb manifest
        jsonb warnings
    }
    document_lines {
        bigint run_id PK,FK
        int sheet_no PK
        int row_no PK
        text kind
        text po
        text item
        numeric qty
        text unit
        numeric unit_price
        numeric amount
        jsonb source
    }
    d365_lines {
        bigint run_id PK,FK
        text po PK
        text line_no PK
        text item
        jsonb sources
        text_array conflicts
    }
    ecus_items {
        bigint run_id PK,FK
        int sheet_no PK
        int row_no PK
        text part
        jsonb source
    }
    results {
        bigint run_id PK,FK
        int sheet_no PK,FK
        int row_no PK,FK
        text selected_po FK
        text selected_line FK
        outcome status
        jsonb checks
        jsonb evidence
    }
    reviews {
        bigint id PK
        bigint run_id FK
        int sheet_no FK
        int row_no FK
        text actor
        text decision
        text note
        timestamptz created_at
    }
```

Nguồn chuẩn là [001 · phiên bản và kết quả](../migrations/001_excel.sql), [002 · Job và view](../migrations/002_jobs.sql), [003 · trích xuất](../migrations/003_pdf.sql) và [004 · lịch sử nhãn](../migrations/004_labels.sql). ERD lược bớt một số trường thời gian. View job_summary tính theo run có id lớn nhất từng Job. Bộ chưa có run là DRAFT. Bộ còn dòng khác MATCH chưa xác nhận là REVIEW. DONE nghĩa là không còn ngoại lệ chờ xác nhận, vẫn có thể có sai lệch.

- **Job và phiên bản.** API kiểm tra trùng mã không phân biệt hoa thường khi tạo hoặc sửa. ID xác định bộ. Mỗi run chụp lại cả ba nguồn, kèm vị trí cột và mã băm file. Đổi D365 tạo run mới. Cách này tốn thêm dung lượng để giữ kết quả cũ có thể truy vết.
- **Khóa và xung đột.** D365 duy nhất theo run + PO + Line. Khi khác trường, giữ tất cả nguồn và loại khỏi tự chọn. ECUS giữ dòng theo sheet + hàng vì Part Number có thể trùng. Các chỉ mục PO + Item và Part Number phục vụ tra cứu theo phiên bản.
- **Chứng cứ.** Mỗi kết quả tham chiếu một dòng Invoice bằng khóa ghép kiểm tra loại. Một Line D365 được chọn tối đa một lần trong run. Ứng viên PL, ECUS và D365 được sao chụp trong evidence để mở nhanh chi tiết, không có khóa ngoại riêng cho từng ứng viên JSON.
- **Giao dịch.** Excel được đọc và so sánh trước khi ghi. PDF khóa bản nháp và kiểm tra revision trước khi đọc hai workbook. Preview chỉ trả kết quả. Confirm ghi run, nguồn, kết quả và liên kết bản nháp trong cùng giao dịch. Lỗi sẽ rollback lần nhập. Review là sự kiện nối thêm, sự kiện có ID lớn nhất quyết định trạng thái xác nhận.
- **Chạy lại.** Khóa Job, kiểm tra run mới nhất, phục dựng dữ liệu từ snapshot và áp dụng chỉnh sửa. Run con giữ manifest.extraction_id nếu có, cùng manifest.revision.parent. Khóa ngoại extractions.run_id chỉ trỏ đến lần xác nhận ban đầu. Xem [hợp đồng API](API.md).
- **Đánh giá.** Nhãn của từng ô có version riêng. Bản mới nhất có item null rút nhãn khỏi mẫu chấm. Các lần chạy cùng bản OCR hiển thị thước đo theo nhãn hiện tại. Chỉ so bản đọc gốc và nháp khởi tạo, độc lập với dữ liệu sửa sau đó.
- **Thùng rác.** [005](../migrations/005_trash.sql) thêm deleted_at, nhật ký trash_events và hai view active_runs, active_extractions. API lọc bộ đã xóa trước khi tính Dashboard. Xóa mềm chỉ đổi cờ trên jobs. Xóa vĩnh viễn từ thùng rác xóa cả dữ liệu phụ thuộc và nhật ký của bộ trong một giao dịch. Cờ bản nháp độc lập và chỉ được đặt khi chưa có run_id. Ghi nhật ký và đổi trạng thái trong cùng giao dịch, khóa Job trước bản OCR. Khôi phục giữ nguyên ID, revision và lịch sử.
- **Giới hạn.** Xử lý đồng bộ trong RAM cho mẫu Excel hiện tại. Chưa có hàng đợi hay chia sẻ bản danh mục giữa các run. Khi mở rộng cần kiểm soát truy cập và thời hạn lưu dữ liệu trước khi dùng chung.
