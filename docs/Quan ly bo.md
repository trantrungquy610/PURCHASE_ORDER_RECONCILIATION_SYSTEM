# Đăng nhập, Dashboard và quản lý bộ chứng từ

[[00 - Bat dau|Trang chính]] · [[Kien truc|Kiến trúc]] · [[Excel v2|Điều chỉnh và chạy lại]]

## Xóa và khôi phục

- **Xóa bản nháp** trong **Mở OCR và kiểm tra** chỉ tác động tới phiên bản đang chọn. Lưu các chỉnh sửa trước khi xóa. Xác nhận đúng số OCR và revision. Bản đã xác nhận đối chiếu không có nút xóa riêng.
- **Xóa bộ** trên trang chi tiết chuyển cả bộ vào **Thùng rác**. Bộ biến mất khỏi Tổng quan, danh sách và kết quả đối chiếu. Mã bộ vẫn được giữ chỗ. Tệp gốc trên máy không thay đổi.
- Trong **Thùng rác**, tìm theo mã bộ hoặc ID, lọc loại rồi bấm **Khôi phục**. Ứng dụng mở lại đúng bộ hoặc bản nháp đã chọn. Ảnh, lịch sử, nhãn và kết quả được giữ nguyên.
- Nếu đã xóa riêng một bản nháp rồi mới xóa bộ, hãy khôi phục bộ trước. Bản nháp đó sẽ xuất hiện lại trong thùng rác để khôi phục riêng.
- **Xóa vĩnh viễn** chỉ có trên dòng bộ chứng từ trong **Thùng rác**. Kiểm tra ID, nhập chính xác mã bộ (phân biệt chữ hoa và chữ thường), rồi chọn **Xác nhận xóa vĩnh viễn**. Bấm **Hủy** hoặc Esc để thoát. Nếu trạng thái đã thay đổi, chọn **Làm mới** và kiểm tra lại bộ.
- Sau khi xóa vĩnh viễn, mã bộ có thể dùng lại. Không thể khôi phục các lần chạy, kết quả, lịch sử, ảnh, nhãn và bản OCR của bộ, kể cả nháp đã xóa riêng. Tệp nguồn trên máy và các bản sao lưu ngoài ứng dụng vẫn còn.

## Demo trên máy hiện tại

1. Mở [SPOX](http://127.0.0.1:8135). Dùng tài khoản admin và mật khẩu APP_PASSWORD trong file .env tại gốc repo. Không đưa mật khẩu vào video hoặc ghi chú.
2. Từ **Tổng quan**, xem các chỉ số và thanh phân bố trạng thái. Bấm **Xem bộ cần kiểm tra** để lọc ngoại lệ. Chọn mã bộ để mở thông tin, hoặc bấm **Đối chiếu** để đi thẳng đến lần chạy mới nhất.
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
