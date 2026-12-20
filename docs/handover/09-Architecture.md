# 09. Kiến trúc SPOX

Mục 7.9, đề 02. SPOX hỗ trợ người kiểm tra đối chiếu từng dòng hóa đơn với đơn mua hàng D365, phiếu đóng gói và danh mục ECUS. Phạm vi kết thúc ở màn hình đối chiếu PO, chi tiết dòng, xác nhận và lịch sử. D365 và ECUS là các tệp do người dùng cung cấp. Bản demo không ghi ngược về ERP hay phát hành chứng từ.

[Database](03-Database.md) · [API](04-API.md) · [Mapping](05-Mapping.md) · [Matching](06-Matching.md) · [ERD chi tiết](../Kien%20truc.md#erd-chính)

## 1. Triển khai trên một máy

```mermaid
flowchart LR
  U["Trình duyệt trên máy demo"]
  subgraph C["Docker Compose"]
    subgraph W["web, cổng 8000"]
      F["FastAPI và tệp tĩnh React"]
      X["Đọc XLSX bằng openpyxl"]
      O["PyMuPDF, OpenCV và RapidOCR"]
      R["Lập chỉ mục và đối chiếu"]
      F --> X
      F --> O
      X --> R
      O -->|"Bản nháp đã kiểm tra"| R
      R -->|"Kết quả theo dòng"| F
    end
    D[("db, PostgreSQL 17")]
    V[("Volume pgdata")]
    F <-->|"psycopg"| D
    D --- V
  end
  U <-->|"HTTP 127.0.0.1:8135"| F
  M["Thư mục migrations chỉ đọc"] -->|"Khởi tạo volume trống"| D
```

[Dockerfile](../../Dockerfile) dùng Node 22 để build React và TypeScript bằng Vite. Image chạy Python 3.12 chỉ nhận thư mục giao diện đã build và mã backend. Uvicorn chạy một tiến trình dưới UID 10001. [compose.yaml](../../compose.yaml) chờ DB healthy trước khi khởi động web. PostgreSQL chỉ ở mạng Compose. Web phục vụ giao diện và API cùng origin qua `127.0.0.1:8135`.

| Lựa chọn | Lý do trong demo | Giới hạn |
|---|---|---|
| React và TypeScript | Dùng chung kiểu dữ liệu giữa các màn hình kiểm tra và chỉnh sửa | Kiểu phía trình duyệt không thay thế xác thực dữ liệu tại API |
| FastAPI và Pydantic | Kiểm tra cấu trúc yêu cầu, công bố OpenAPI, gọi trực tiếp hàm Python | Đọc tệp và OCR đồng bộ, người dùng chờ khi xử lý |
| openpyxl và OCR cục bộ | Giữ được công thức Excel hoặc ảnh và điểm nhận dạng từng ô PDF | Excel phụ thuộc cache. OCR phụ thuộc chất lượng ảnh và cấu trúc bảng. |
| PostgreSQL | Dùng FK và UNIQUE để ràng buộc Line. JSONB giữ bằng chứng khác cấu trúc. Giao dịch bảo vệ lần ghi. | Chụp dữ liệu tham chiếu mỗi lần chạy và lưu ảnh làm tăng dung lượng. |
| Một ứng dụng, một phiên chạy web | Cài đặt cục bộ bằng Compose, giảm số dịch vụ cần vận hành | Phiên đăng nhập nằm trong bộ nhớ, chưa phù hợp nhiều worker hoặc phân quyền theo người dùng |

## 2. Tìm đúng nơi sửa mã

Ở [frontend](../../src/frontend/), `main.tsx` điều phối giao diện, truy cập API và chi tiết đối chiếu. `Session.tsx` phụ trách đăng nhập, `Workspace.tsx` phụ trách Tổng quan và bộ chứng từ, `Trash.tsx` quản lý thùng rác. `Mapping.tsx` hiển thị cấu trúc bảng và tra PO. `PdfReview.tsx`, `LabelReview.tsx` và `PdfSummary.tsx` phục vụ kiểm tra ảnh, nhãn và kết quả PDF. `Editor.tsx` và `ItemSuggestions.tsx` hỗ trợ điều chỉnh và gợi ý.

Các đường dẫn trong bảng dưới tính từ [src/backend](../../src/backend/).

| File | Trách nhiệm chính | Điểm vào |
|---|---|---|
| `api/main.py` | Khởi tạo FastAPI, kiểm tra truy cập cục bộ, điều phối Excel, lưu, tra cứu, chạy lại và review | `create_run, save, lookup_order, rerun, review` |
| `api/auth.py` | Kiểm tra tài khoản, cookie và thời hạn phiên | `login, require_user, logout` |
| `api/jobs.py` | Kiểm tra mã bộ, lưu thông tin và cộng chỉ số Dashboard | `write_job, dashboard` |
| `api/extractions.py` | Điều phối quét, khóa nháp, sửa, xem trước và xác nhận | `scan, edit, preview, confirm` |
| `api/labels.py` | Ghi phiên bản nhãn độc lập, tổng hợp điểm | `write_label, assessment, summary` |
| `api/trash.py` | Xóa mềm, phục hồi, ghi sự kiện và xóa vĩnh viễn | `entries, move, purge` |
| `extraction/excel.py` | Đọc hai chế độ, nhận diện tiêu đề, chuẩn hóa và ghi vị trí | `identify, extract` |
| `extraction/pdf.py` | Phân loại trang, tìm lưới, nhận dạng và đọc lại ô | `classify, grid, read_document` |
| `extraction/review.py` | Khởi tạo nháp, so thay đổi và đưa về cấu trúc dòng chung | `draft, changes, prepared` |
| `extraction/metrics.py` | Đánh giá mã đúng hoàn toàn và tỷ lệ lỗi ký tự | `distance, report` |
| `mapping/indexes.py` | Tạo chỉ mục, giữ nhiều nguồn và phát hiện xung đột D365 | `index_rows, references` |
| `reconciliation/engine.py` | Chọn Line, gợi ý mã và tính trạng thái từng trường | `reconcile, _reconcile, suggest` |
| `reconciliation/adjustments.py` | Sửa bản chụp và áp dụng hệ số theo từng bên | `edit_rows, apply_factor, converted` |
| `reconciliation/selection.py` | Minh họa chọn ứng viên độc lập trong test. Engine thật dùng chỉ mục. | `select_candidate` |

Phần thuật toán nhận bốn danh sách dòng chuẩn và trả ứng viên, kết quả, cảnh báo. Không phụ thuộc HTTP, ORM, tên file hay truy vấn trực tiếp DB. API chịu trách nhiệm tải nguồn và quyết định thời điểm lưu.

## 3. Nhập Excel

```mermaid
sequenceDiagram
    participant U as Giao diện
    participant A as FastAPI
    participant X as Bộ đọc Excel
    participant R as Đối chiếu
    participant D as PostgreSQL
    U->>A: POST /api/runs với 3 hoặc 4 XLSX
    loop Từng vai trò tệp
        A->>X: extract với loại bảng yêu cầu
        X-->>A: Dòng chuẩn và manifest
    end
    A->>R: reconcile trên 4 danh sách
    R-->>A: Ứng viên, kết quả và cảnh báo
    A->>D: Tạo bộ hoặc khóa bộ hiện có
    A->>D: Ghi run, bản chụp và kết quả cùng giao dịch
    D-->>A: Hoàn tất giao dịch
    A-->>U: 201, ID lần chạy và số dòng
    U->>A: GET /api/runs/{run}
    A->>D: Đọc kết quả và lịch sử
    D-->>A: Chi tiết từng dòng
    A-->>U: Trạng thái và bằng chứng
```

Lỗi cấu trúc workbook dừng nhập trước khi ghi run. `save()` dùng COPY cho dữ liệu nguồn. Nếu ràng buộc khi ghi kết quả bị vi phạm, giao dịch không lưu dở dang. Khi dữ liệu hợp lệ nhưng không tìm thấy mã, hệ thống vẫn lưu kết quả NOT_FOUND để người dùng rà soát.

## 4. Từ ảnh PDF tới lần đối chiếu

```mermaid
sequenceDiagram
    participant U as Giao diện
    participant A as API bản nháp
    participant O as OCR cục bộ
    participant D as PostgreSQL
    participant R as Đối chiếu
    U->>A: Gửi hai PDF cho bộ đang hoạt động
    A->>O: Đọc từng tệp và phân loại từng trang
    O-->>A: Quan sát gốc và ảnh JPEG
    A->>D: Kiểm tra lại bộ, lưu gốc, nháp và ảnh
    A-->>U: ID bản OCR
    opt Người dùng sửa nháp
        U->>A: Gửi đầy đủ trang, lý do và revision
        A->>D: Khóa bộ và nháp, ghi thay đổi, tăng revision
        A-->>U: Revision mới
    end
    U->>A: Preview hoặc confirm với revision, D365 và ECUS
    A->>D: Kiểm tra khóa và phiên bản hiện tại
    A->>R: Dòng đã kiểm tra và hai bảng tham chiếu
    R-->>A: Kết quả
    alt Xem trước
        A-->>U: Thống kê và kiểm tra từng dòng
    else Đã xác nhận
        A->>D: Ghi run và liên kết bản OCR cùng giao dịch
        A-->>U: 201, ID run và số dòng
    end
```

Bản OCR gốc và ảnh tồn tại trước lần đối chiếu chính thức. Một lần xem trước không tạo run. Xác nhận đọc lại tệp tham chiếu và kiểm tra lại revision. Sau xác nhận, sửa nghiệp vụ bằng lần chạy mới. `item_labels` có lịch sử độc lập, không sửa OCR gốc hoặc kết quả đối chiếu. Chỉ dùng các mã có nhãn xác minh để tính đúng toàn mã và tỷ lệ lỗi ký tự.

## 5. Review, chạy lại và xóa mềm

```mermaid
sequenceDiagram
    participant U as Người kiểm tra
    participant A as API
    participant D as PostgreSQL
    participant R as Đối chiếu
    alt Ghi nhận đã xem hoặc mở lại
        U->>A: Quyết định, lý do và tọa độ Invoice
        A->>D: Thêm sự kiện reviews
        A-->>U: ID sự kiện
    else Chỉnh dữ liệu hoặc quy đổi
        U->>A: Gửi rerun cho lần đang mở
        A->>D: Khóa bộ và tìm lần mới nhất
        alt Lần đã cũ
            A-->>U: 409, tải lại
        else Lần hiện hành
            D-->>A: Bản chụp bốn nguồn
            A->>R: Sửa dữ liệu và tính lại
            opt Xác nhận hoặc gỡ hệ số
                A->>R: Kiểm tra cặp đơn vị rồi tính lại
            end
            R-->>A: Kết quả đầy đủ
            A->>D: Ghi run con cùng lý do và thay đổi
            A-->>U: 201, ID mới
        end
    end
```

- **Đã xem** là quyết định của con người. `job_summary` dựa vào quyết định gần nhất để đếm dòng chờ ở lần chạy mới nhất. Trạng thái kỹ thuật của dòng vẫn giữ nguyên.
- **Chạy lại** lưu `manifest.revision.parent` để nối các lần. Thay D365 hoặc ECUS cần nhập bộ tệp mới. Revision nháp và ID run là hai định danh khác nhau.
- **Xóa mềm** khóa bộ trước bản OCR. API ghi `deleted_at` và `trash_events` trong cùng giao dịch. Khi khôi phục bộ, nháp đã xóa riêng vẫn chờ trong thùng rác.
- **Xóa vĩnh viễn** khóa bộ và kiểm tra mã cùng thời điểm xóa. Các bản ghi con và bộ được xóa trong cùng giao dịch. Nếu có lỗi, PostgreSQL hoàn tác toàn bộ.

## 6. Vận hành và giới hạn

1. Cài đặt theo [README](../../README.md) và kiểm tra [schema](03-Database.md). Không đưa `.env`, volume, ảnh, nhãn hay bản trích xuất vào Git. Dữ liệu đã lưu trong volume vẫn nhạy cảm dù máy chủ chỉ nghe trên loopback.
2. Chạy `docker compose ps`, kiểm tra [OpenAPI](http://127.0.0.1:8135/openapi.json) và đăng nhập riêng. Khi 409, tải lại trạng thái trước khi ghi. Khi 422, kiểm tra vai trò tệp, cấu trúc và dữ liệu. Khi 503, kiểm tra cấu hình hoặc DB. Không chia sẻ JSON chứa chứng từ.
3. Theo [kịch bản demo](../Demo.md), kiểm tra một dòng Invoice về tới nguồn, một cảnh báo đơn vị, một ô OCR và lịch sử trước/sau sửa. Dùng [danh sách nghiệm thu](../Nghiem%20thu.md) để phân biệt tính năng đã có với yêu cầu hỗ trợ một phần.
4. Bản hiện tại xử lý XLSX theo bảng đầu tiên đủ cột và PDF theo mẫu bảng có đường kẻ. Chưa hỗ trợ đầy đủ các định dạng, nhận diện ngôn ngữ hay bố cục bất kỳ của phụ lục C. Hướng phát triển là kiểm thử thêm mẫu bằng nhãn độc lập, đo độ trễ OCR rồi quyết định có cần hàng đợi nền hay không.
