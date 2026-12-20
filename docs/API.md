# API SPOX · hướng dẫn tích hợp cục bộ

[OpenAPI trong Git](openapi.json) · [Schema của tiến trình web](http://127.0.0.1:8135/openapi.json) · [Kiến trúc](Kien%20truc.md)

Gốc API là `http://127.0.0.1:8135/api`. Bảng dưới bỏ tiền tố này. Ứng dụng dùng JSON UTF-8 trừ các yêu cầu gửi tệp bằng multipart/form-data và ảnh JPEG. Với multipart, để thư viện HTTP tự đặt boundary. Dùng cùng hostname trong cả phiên. Các thao tác đọc trả 200 khi thành công.

## Phiên và bộ chứng từ

| Phương thức và đường dẫn | Dữ liệu gửi | Kết quả |
|---|---|---|
| POST /session | username, password | username và cookie HttpOnly spox_session trong 8 giờ |
| GET /session | Cookie | username |
| DELETE /session | Cookie nếu có | 204, hủy phiên |
| GET /jobs | — | jobs và dashboard theo lần mới nhất mỗi bộ |
| POST /jobs | label, vendor và declared_pos tùy chọn | 201, id |
| PUT /jobs/{job_id} | Toàn bộ thông tin bộ, nên gửi cả vendor và declared_pos | id, giữ lịch sử lần chạy |

Các đường dẫn nghiệp vụ yêu cầu cookie. Máy chủ kiểm tra Host và Origin khi trình duyệt gửi Origin. Mật khẩu trong .env chỉ dành cho người vận hành. Không đưa cookie, tài liệu hoặc JSON chi tiết vào log. Dùng PowerShell để kiểm tra phiên mà không in tài liệu hay mật khẩu.

```powershell
$api = 'http://127.0.0.1:8135/api'
$credential = Get-Credential -UserName admin -Message 'Nhập APP_PASSWORD'
$body = @{username=$credential.UserName; password=$credential.GetNetworkCredential().Password} | ConvertTo-Json
Invoke-RestMethod "$api/session" -Method Post -ContentType application/json -Body $body -SessionVariable spox | Out-Null
try {
  (Invoke-RestMethod "$api/jobs" -WebSession $spox).dashboard
} finally {
  Invoke-RestMethod "$api/session" -Method Delete -WebSession $spox
  Remove-Variable body,credential,spox
}
```

## Trích xuất PDF

| Phương thức và đường dẫn | Dữ liệu gửi | Kết quả |
|---|---|---|
| GET /jobs/{job}/extractions | — | Các bản OCR, mới nhất trước |
| POST /jobs/{job}/extractions | first, second là hai PDF khác nhau | 201, id |
| GET /extractions/{identifier} | — | original, working, revision, fields, history, assessment, run_id |
| GET /extractions/{identifier}/pages/{page} | Số trang logic từ 1 | JPEG để xem bằng chứng |
| PUT /extractions/{identifier} | revision, note, pages đầy đủ theo cấu trúc working | revision tăng một khi thay đổi hợp lệ |
| PUT /extractions/{identifier}/labels | page và row từ 1, version của nhãn, item là chuỗi hoặc null để rút nhãn | entries, scores. Phiên bản ban đầu là 0 |
| POST /extractions/{identifier}/preview | d365, ecus, revision | summary, rows gồm sheet, row, checks. Không ghi run |
| POST /extractions/{identifier}/confirm | Như preview và confirmed=true | 201, id của run và count. Khóa bản OCR |

Trang logic được đánh liên tiếp theo thứ tự hai tệp. Số trang thật nằm ở original[].page cùng với file. Thứ tự cột theo fields của loại trang. Mỗi dòng làm việc có 9 ô và một vị trí bổ sung cho MFG. Chỉ thay đổi working qua API sửa. Nhãn độc lập vẫn có thể chỉnh sau khi xác nhận. Chỉ gửi confirm sau khi người vận hành kiểm tra ảnh.

## Đối chiếu và lịch sử

| Phương thức và đường dẫn | Dữ liệu gửi | Kết quả |
|---|---|---|
| POST /runs | label, documents, d365, ecus. Tùy chọn packing riêng và job_id đã có | 201, id, job_id, count |
| GET /runs | — | id, job_id, label, vendor, created_at theo id giảm dần |
| GET /runs/{run} | — | manifest, rules_version, warnings, packing_rows, rows và pdf_summary nếu có |
| POST /runs/{run}/lookup | po dạng chuỗi, so chính xác sau khi bỏ khoảng trắng ngoài và viết hoa | lines theo line_no, sources, conflicts, sheet_no và row_no nếu đã ghép. Mảng rỗng nếu PO không có |
| POST /runs/{run}/rerun | note, edits và conversion tùy chọn | 201, id mới, job_id, count, changes |
| POST /runs/{run}/rows/{sheet}/{row}/reviews | decision là CONFIRM hoặc REOPEN, note | 201, id sự kiện |

Dùng sheet_no và row_no trên kết quả để review. Đó là địa chỉ Invoice, khác Line Number từ D365. Mỗi phần tử rows giữ checks theo trường, status tổng hợp, evidence theo nguồn, selected_line hoặc null và history. Chi tiết lệch đơn vị xem [quy tắc phiên bản](Excel%20v2.md).

Mỗi edit có kind (invoice hoặc packing), sheet, row và values là các trường đổi dưới dạng chuỗi. Với conversion cần sheet, row, side (d365 hoặc packing), unit, target, factor dạng chuỗi dương hoặc null khi gỡ và group mặc định false. Phải tách thay khóa hoặc đơn vị khỏi lần xác nhận hệ số. Run con lưu liên kết cha trong manifest.revision. Khi yêu cầu ghi bị ngắt, tải lại danh sách trước khi gửi lại để tránh tạo phiên bản trùng.

## Thùng rác

Các thao tác sau yêu cầu phiên đăng nhập, trả 200 khi thành công. Đường dẫn tương đối với /api.

| Phương thức và đường dẫn | Kết quả |
|---|---|
| POST /trash/jobs/{job_id}/purge | Xóa vĩnh viễn một bộ trong thùng rác. Gửi JSON gồm label nhập lại chính xác và deleted_at lấy nguyên từ GET /trash. Sai mã hoặc trạng thái cũ trả 409, bộ không tồn tại trả 404. |
| GET /trash | Danh sách mới nhất trước, gồm kind (job hoặc draft), id, label, deleted_at và revision |
| DELETE /jobs/{job_id} | Ẩn bộ, toàn bộ bản OCR và các lần chạy. Mã bộ vẫn được giữ |
| POST /jobs/{job_id}/restore | Hiện lại bộ và dữ liệu từng hoạt động trước khi xóa |
| DELETE /extractions/{identifier}?revision=… | Đưa bản nháp vào thùng rác theo revision hiện tại |
| POST /extractions/{identifier}/restore | Khôi phục bản nháp khi bộ đang hoạt động |

Các lệnh ghi trả id và job_id. Khi bộ bị ẩn, thùng rác chỉ hiển thị bộ. Bản nháp đã xóa riêng xuất hiện lại trong thùng rác sau khi khôi phục bộ. Truy cập chi tiết đã ẩn trả 404. Xóa bản đã xác nhận, dùng revision cũ, thao tác lặp hoặc khôi phục bản nháp khi bộ đang bị ẩn trả 409.

## Xử lý lỗi

| HTTP | Hướng xử lý |
|---|---|
| 401, 403 | Đăng nhập lại khi hết phiên. Kiểm tra origin và host của demo |
| 404, 409 | Kiểm tra id, mã bộ trùng, revision, version hoặc lần chạy mới nhất. Không ghi đè xung đột |
| 413, 422 | Mỗi tệp tối đa 16.000.000 byte, mỗi PDF từ 1 đến 6 trang. Kiểm tra vai trò, cột, định dạng, lý do và trường bắt buộc |
| 429 | Chờ cửa sổ hạn chế đăng nhập kết thúc |
| 503 | Kiểm tra cấu hình tài khoản, kết nối DB và migration |

Thông báo nghiệp vụ nằm trong detail. Lỗi validation của FastAPI có thể trả danh sách chi tiết. Khi hỗ trợ, chỉ ghi mã HTTP và tên thao tác. OpenAPI mô tả đường dẫn, cookie, dữ liệu gửi và kiểu ảnh. Các phản hồi JSON động được giải thích ở các bảng trên.

## Đồng bộ hợp đồng

Sau khi thay đổi route hoặc model, chạy từ gốc repo trong môi trường phát triển đã cài dependencies. Kiểm tra diff trước khi commit.

```powershell
.\.venv\Scripts\python.exe -c "import json,pathlib; from src.backend.api.main import app; pathlib.Path('docs/openapi.json').write_text(json.dumps(app.openapi(),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')"
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_openapi.py -v
```
