# Đăng nhập, Dashboard và quản lý bộ chứng từ

[[00 - Bat dau|Trang chính]] · [[Kien truc|Kiến trúc]] · [[Excel v2|Điều chỉnh và chạy lại]]

## Demo trên máy hiện tại

1. Mở [SPOX](http://127.0.0.1:8135). Dùng tài khoản admin và mật khẩu APP_PASSWORD trong file .env tại gốc repo. Không đưa mật khẩu vào video hoặc ghi chú.
2. Từ **Tổng quan**, xem các chỉ số và thanh phân bố trạng thái. Bấm **Xem danh sách** trong thẻ cần review để lọc. Chọn mã bộ để mở thông tin, hoặc bấm **Đối chiếu** để đi thẳng đến lần chạy mới nhất.
3. Trong **Bộ chứng từ**, tìm theo mã bộ, nhà cung cấp, PO khai báo hoặc PO đọc từ Invoice. Mã bộ mới phải duy nhất khi so không phân biệt chữ hoa và chữ thường.
4. Chọn **Tạo bộ chứng từ**, nhập mã, tên nhà cung cấp và các PO nếu biết. Tách nhiều PO bằng dấu phẩy. Có thể lưu bộ trước khi có file. **Sửa thông tin** chỉ thay đổi dữ liệu quản lý bộ. PO khai báo khác PO trên Invoice sẽ có cảnh báo.
5. Ở trang chi tiết, chọn **Mở OCR và kiểm tra** cho [[PDF OCR]]. Job chỉ có bản nháp vẫn ở trạng thái chưa đối chiếu. Với Excel, tải workbook Invoice + PL hoặc đánh dấu hai file riêng. Chọn thêm D365 và ECUS rồi bấm **Nhập và đối chiếu**. Hai file riêng dùng số sheet liên tục trong cùng lần chạy, trường file_sheet của PL giữ số sheet gốc.
6. Dùng bộ chọn phiên bản để xem lần cũ. Khi quay về Tổng quan, số liệu được đọc lại. Bấm **Đăng xuất** khi không sử dụng.

## Cách tính

Mỗi Job xuất hiện một lần trong view job_summary. Lần có ID lớn nhất của Job cung cấp PO và số liệu. Trạng thái từng dòng dùng quy tắc [[Excel v1]] và [[Excel v2]]. Một dòng có nhiều cảnh báo chỉ được đếm theo trạng thái tổng.

| Chỉ số | Quy tắc |
|---|---|
| Tổng bộ | Mọi Job, gồm cả bộ chưa nhập file |
| Đã đối chiếu | Đã có ít nhất một run, kể cả còn ngoại lệ |
| Bộ cần review | Có ít nhất một dòng khác MATCH chưa xác nhận hoặc đã mở lại |
| Dòng khớp | MATCH |
| Dòng sai lệch | MISMATCH |
| Thiếu / không thấy | MISSING và NOT_FOUND |

Thanh phân bố hiển thị thêm REVIEW. DRAFT là bộ chưa có run. DONE là bộ đã chạy và không còn ngoại lệ chưa xác nhận. Xác nhận không biến dòng lỗi thành MATCH. Tạo phiên bản mới không sao chép quyết định review.

## API cục bộ

| Endpoint | Hành vi |
|---|---|
| POST /api/session | JSON username và password. Đặt cookie HttpOnly, SameSite Strict. Sai mật khẩu trả 401, giới hạn thử sai trả 429 |
| GET /api/session | Lấy username hoặc trả 401 |
| DELETE /api/session | Thu hồi phiên hiện tại, trả 204 |
| GET /api/jobs | Trả jobs và dashboard. Tìm và lọc trong trình duyệt |
| POST /api/jobs | Tạo Job với label, vendor và declared_pos là danh sách chuỗi. Trùng mã trả 409 |
| PUT /api/jobs/{job_id} | Thay thông tin quản lý, giữ nguyên các phiên bản |
| POST /api/runs | multipart với label, job_id, documents, d365 và ecus. Khi tách file, gửi Invoice qua documents và PL qua packing |

Các API Job, run và review yêu cầu phiên hợp lệ. Backend lấy actor từ phiên. Không gửi actor trong body. Ứng dụng demo chỉ có một tài khoản cục bộ và một tiến trình web. Các phiên nằm trong RAM, hết hạn sau 8 giờ hoặc khi khởi động lại tiến trình. Chưa có quản lý nhiều tài khoản hoặc phân quyền theo Job.
