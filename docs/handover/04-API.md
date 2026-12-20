# 04. Hợp đồng API và cách tích hợp

Mục 7.4, đề 02. FastAPI công bố phiên bản ứng dụng 3.0. Dùng [OpenAPI trong repo](../openapi.json) để đọc model, trường bắt buộc và kiểu tham số. [Schema khi chạy](http://127.0.0.1:8135/openapi.json) nằm ngoài tiền tố API. Swagger UI và ReDoc đang tắt. Một số phản hồi trong OpenAPI chưa mô tả chi tiết cấu trúc, nên bảng dưới ghi rõ dữ liệu do handler trả về.

## 1. Kết nối và phiên

Gốc `http://127.0.0.1:8135/api`. Các đường dẫn dưới đây tương đối với gốc này. Dùng JSON UTF-8, trừ các dòng có ghi **form** là `multipart/form-data`. Để thư viện HTTP tạo boundary. Trả JSON trừ ảnh JPEG và 204. Tham số trong ngoặc nhọn là giá trị trên đường dẫn.

Gửi cookie `spox_session` cho API nghiệp vụ. Cookie HttpOnly, SameSite Strict, đường dẫn `/api`, thời hạn 8 giờ. Phiên lưu trong bộ nhớ một tiến trình, mất khi khởi động lại. Không trộn localhost với 127.0.0.1. Nếu trình duyệt gửi Origin thì phải khớp HTTP Host và cổng. Không ghi log mật khẩu, cookie, dữ liệu OCR hay phản hồi chi tiết.

### Phiên và quản lý bộ

| Yêu cầu | Đầu vào | Thành công |
|---|---|---|
| `POST /session` | `username` là admin, `password` đọc từ cấu hình riêng | 200, `username` và Set-Cookie |
| `GET /session` | Cookie | 200, `username` |
| `DELETE /session` | Cookie nếu có | 204, xóa cookie và kết thúc phiên |
| `GET /jobs` | Không có body | 200, `jobs` cùng `dashboard`, bỏ bộ đã xóa |
| `POST /jobs` | JSON Job | 201, `id` của bộ |
| `PUT /jobs/{job_id}` | JSON Job đầy đủ | 200, `id`, giữ lịch sử |

Job gồm `label` bắt buộc 1–80 ký tự, `vendor` tối đa 200, `declared_pos` tối đa 250 chuỗi không rỗng dài tối đa 100. Chuẩn hóa PO bằng trim, chữ hoa và bỏ trùng. PUT bỏ qua trường tùy chọn sẽ dùng mặc định rỗng, nên gửi đủ thông tin muốn giữ. [Ví dụ đăng nhập bằng PowerShell](../API.md#phiên-và-bộ-chứng-từ) chỉ in thống kê và đăng xuất sau khi đọc.

### Đối chiếu Excel, kết quả và lịch sử chung

| Yêu cầu | Đầu vào | Thành công |
|---|---|---|
| `POST /runs` | **form** gồm `label, documents, d365, ecus`, tùy chọn `packing, job_id` | 201, `id, job_id, count`. count là số dòng Invoice. |
| `GET /runs` | Không có body | 200, mảng `id, job_id, label, vendor, created_at` mới nhất trước |
| `GET /runs/{run}` | ID lần chạy | 200, thông tin lần chạy, `manifest, rules_version, warnings, packing_rows, rows` và `pdf_summary` nếu có |
| `POST /runs/{run}/lookup` | JSON `po` dài 1–100, bỏ khoảng trắng ngoài và viết hoa | 200, `lines` có `line_no, sources, conflicts, sheet_no, row_no`. Không thấy PO trả mảng rỗng. |
| `POST /runs/{run}/rows/{sheet}/{row}/reviews` | JSON `decision` là CONFIRM hoặc REOPEN và `note` | 201, `id` của sự kiện, không tính lại |
| `POST /runs/{run}/rerun` | JSON `note`, tùy chọn `edits` và `conversion` | 201, `id` mới, `job_id, count, changes`. changes là số thay đổi. |

Với XLSX chung, `documents` phải có Invoice và PL. Nếu tách, gửi hóa đơn qua `documents` và PL qua `packing`. Khi có `job_id` cần đúng mã bộ hiện hành. Bỏ ID sẽ tạo bộ mới và báo 409 nếu trùng mã. `rows[]` trả `sheet_no, row_no, status, checks, evidence, selected_po, selected_line, history` cùng định danh. Dùng tọa độ Invoice khi review. `line_no` chỉ là số dòng D365, có thể chưa ghép.

### OCR và kiểm tra bản nháp

| Yêu cầu | Đầu vào | Thành công |
|---|---|---|
| `GET /jobs/{job}/extractions` | ID bộ | 200, mảng `id, created_at, revision, run_id` giảm theo id |
| `POST /jobs/{job}/extractions` | **form** gồm hai PDF `first, second` khác nội dung, mỗi tệp tối đa 6 trang | 201, `id` bản OCR |
| `GET /extractions/{identifier}` | ID bản OCR | 200, bản ghi gồm `original, working, revision, run_id` và `fields, history, assessment` |
| `GET /extractions/{identifier}/pages/{page}` | Trang logic từ 1 | 200, `image/jpeg` |
| `PUT /extractions/{identifier}` | JSON `revision, note, pages` gồm toàn bộ trang như `working` | 200, `revision` tăng 1 |
| `PUT /extractions/{identifier}/labels` | JSON `page, row, version, item`. item tối đa 160 ký tự hoặc null để rút nhãn. | 200, `entries, scores` |
| `POST /extractions/{identifier}/preview` | **form** gồm `revision, d365, ecus` | 200, `summary` và `rows[]` gồm `sheet, row, checks`. Không tạo run. |
| `POST /extractions/{identifier}/confirm` | **form** như preview, thêm `confirmed=true` | 201, `id` lần chạy, `count`. Khóa bản OCR đã xác nhận. |

- `revision` bản nháp bắt đầu từ 0. `pages` có 1–12 phần tử gồm `kind` (invoice, packing, unknown), `header` và `rows`. Giữ nguyên số trang, bộ khóa header, số hàng và 10 chuỗi mỗi hàng. Xem [thứ tự ô](05-Mapping.md). Chỉ lưu nếu có thay đổi. Mỗi giá trị header tối đa 1.000 ký tự, mỗi ô tối đa 2.000.
- `page` của nhãn là trang logic liên tiếp qua hai PDF, tương ứng `sheet` trong danh sách nhãn. `row` bắt đầu từ 1. `version` của từng nhãn bắt đầu từ 0, độc lập với revision. Vẫn có thể cập nhật nhãn sau khi xác nhận OCR.
- Preview và confirm đều đọc lại hai workbook tham chiếu. Dùng cùng tệp và revision đã kiểm tra để tránh kết quả khác. Preview trả `sheet, row`, còn kết quả đã lưu dùng `sheet_no, row_no`.

### Thùng rác

| Yêu cầu | Đầu vào | Thành công |
|---|---|---|
| `POST /trash/jobs/{job_id}/purge` | JSON `label` và `deleted_at` có múi giờ | 200, `id, job_id` |
| `GET /trash` | Không có body | 200, mảng `kind, id, label, deleted_at, revision` |
| `DELETE /jobs/{job_id}` | ID bộ | 200, `id, job_id` |
| `POST /jobs/{job_id}/restore` | ID bộ | 200, `id, job_id` |
| `DELETE /extractions/{identifier}` | Query bắt buộc `?revision=` kèm số hiện tại ≥ 0 | 200, `id, job_id` |
| `POST /extractions/{identifier}/restore` | ID bản nháp | 200, `id, job_id` |

Xóa mềm cả bộ làm ẩn các lần chạy và bản OCR. Chỉ được xóa riêng nháp chưa xác nhận. Nếu cả bộ đang trong thùng rác, khôi phục bộ trước. Nháp đã xóa riêng vẫn ở thùng rác sau đó.

Xóa vĩnh viễn yêu cầu nhập lại mã bộ chính xác và gửi nguyên thời điểm xóa từ danh sách, gồm cả múi giờ và phần lẻ giây. Không chuyển qua Date của JavaScript vì có thể mất độ chính xác. Bộ đang hoạt động, sai mã hoặc đã chuyển lại vào thùng rác trả 409. Bộ không còn tồn tại trả 404. Xóa thành công sẽ mất cả nháp ẩn và lịch sử, không thể khôi phục.

## 2. Ví dụ hợp đồng yêu cầu và phản hồi

Các số và ký hiệu dưới đây minh họa cấu trúc JSON. Khi dùng ứng dụng, lấy ID, tọa độ, dữ liệu và quyết định đã xác minh từ phiên thực tế. Không gửi nguyên mẫu vào bộ đang sử dụng.

**Tra một PO** bằng `POST /runs/{run}/lookup`. Phản hồi 200 sau minh họa trường hợp PO không có trong lần chạy.

```json
{"po":"<PO cần tra>"}
```

```json
{"lines":[]}
```

**Ghi nhận review** bằng `POST /runs/{run}/rows/{sheet}/{row}/reviews`. Thao tác thêm sự kiện, chỉ ảnh hưởng trạng thái chờ xử lý.

```json
{"decision":"REOPEN","note":"Cần kiểm tra lại đơn vị trên phiếu đóng gói."}
```

**Chạy lại** bằng `POST /runs/{run}/rerun`. Một yêu cầu sửa mã có dạng sau.

```json
{
  "note": "Đã đọc lại mã trên ảnh hóa đơn.",
  "edits": [
    {"kind":"invoice","sheet":1,"row":2,"values":{"item":"<mã đã xác minh>"}}
  ]
}
```

Ví dụ phản hồi 201, `id` là lần mới và `job_id` vẫn chỉ bộ cũ.

```json
{"id":8,"job_id":3,"count":2,"changes":1}
```

Lý do `note` dài 1–500 ký tự. Tối đa 500 chỉnh sửa, mỗi dòng chỉ một lần, `kind` là invoice hoặc packing, `values` có 1–8 trường dạng chuỗi. Trường cho phép xem [quy tắc sửa](06-Matching.md). Khi đổi mã, PO hoặc đơn vị, lưu lần đó trước. Xác nhận hệ số trên lần mới bằng yêu cầu riêng, ví dụ khi thực sự có căn cứ 1 hộp bằng 10 chiếc.

```json
{
  "note":"Đã kiểm tra quy cách đóng hộp.",
  "conversion":{"side":"d365","sheet":1,"row":2,"unit":"BOX","target":"PCS","factor":"10","group":false}
}
```

`side` nhận d365 hoặc packing. `factor` là chuỗi dương hoặc null để gỡ. `group` mặc định false. Khi true, kiểm tra kỹ phạm vi vì có thể tác động nhiều PO cùng cặp đơn vị.

## 3. Xử lý lỗi và kiểm chứng

Lỗi nghiệp vụ thường trả `{"detail":"..." }`. Lỗi kiểm tra của FastAPI có thể trả danh sách chi tiết với `loc, msg, type`. Ví dụ 409 khi chạy lại trên lần cũ.

```json
{"detail":"Phiên bản cũ. Hãy mở lần chạy mới nhất của bộ."}
```

| HTTP | Hành động đề nghị |
|---|---|
| 401, 403 | Đăng nhập lại nếu phiên hết hạn. Nếu 403, kiểm tra Host và Origin. |
| 404 | Kiểm tra ID, tọa độ và trạng thái trong thùng rác. |
| 409 | Kiểm tra mã bộ trùng, bản đã khóa, revision nháp, version nhãn hoặc lần chạy mới nhất. Đọc lại trước khi ghi. |
| 413 | Mỗi tệp tối đa 16.000.000 byte. |
| 422 | Kiểm tra kiểu tệp, vai trò, số trang, cột, khóa và dữ liệu số. XLSX vượt 128.000.000 byte tổng kích thước giải nén cũng lỗi xác thực. |
| 429 | Đăng nhập tạm giới hạn sau 8 lần sai trong cửa sổ 60 giây. Chờ trước khi thử lại. |
| 503 | Kiểm tra cấu hình đăng nhập và PostgreSQL trên máy chạy. |

Khi mất kết nối giữa yêu cầu ghi, đọc danh sách phiên bản trước khi gửi lại để tránh tạo lần trùng. Từ gốc repo, chạy `.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_openapi.py -v` để kiểm tra phiên và schema công bố. [Hướng dẫn cập nhật hợp đồng](../API.md#đồng-bộ-hợp-đồng) và [mã API](../../src/backend/api/) là nơi đối chiếu khi thay đổi route.
