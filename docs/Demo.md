# Demo trực tiếp 12 phút · Từ chứng từ đến quyết định theo Line

[Ứng dụng tại máy](http://127.0.0.1:8135) · [Cài đặt](../README.md) · [Ôn phỏng vấn](Phong%20van.md) · [Nghiệm thu](Nghiem%20thu.md)

## Chuẩn bị trước khi bấm giờ

- Kiểm tra `docker compose ps`. Mở web bằng đúng địa chỉ loopback, đăng nhập ngoài phần chia sẻ màn hình. Chỉ trình bày dữ liệu gốc trước người được phép. Tắt thông báo, đóng .env, các tab và thư mục riêng.
- Trên máy mới, tạo bộ 265215, nhập đúng Invoice + PL dạng XLSX cùng hai workbook D365 và ECUS. Tạo bộ 265205, quét trước hai PDF, để bản nháp chưa xác nhận. Dùng tài liệu gốc do ban tổ chức cấp. Không tải workbook quản lý test hoặc tờ khai. Không tự đặt PO, nhà cung cấp hay hệ số nếu chưa biết.
- Trên máy đã có bộ, dùng bản Excel mới nhất và bản OCR mới nhất. Chọn trước vị trí hai workbook tham chiếu để tránh tìm lâu. Nếu OCR đã xác nhận, dùng kết quả lưu và lịch sử hoặc quét bản mới trước buổi demo. Không tạo lại Job trùng tên.
- Mở sẵn [ERD](Kien%20truc.md), [mapping](Excel%20v1.md) và [engine.py](../src/backend/reconciliation/engine.py) để trả lời khi được hỏi. Không trình chiếu payload JSON đầy đủ ngoài phạm vi được phép.

## Lời dẫn và thao tác

### 00:00–01:00 · Mục tiêu và Tổng quan

> Em cần kiểm tra từng dòng hàng trên Invoice với đơn mua hàng, Packing List và danh mục hải quan. Khi có chênh lệch, người kiểm tra cần thấy bằng chứng, sửa đúng nguồn và vẫn mở được kết quả cũ.

Chỉ vào tổng bộ, số đã đối chiếu, số còn cần kiểm tra và phân bố trạng thái. Giải thích mỗi bộ chỉ đóng góp lần chạy mới nhất. Bộ đang có bản nháp PDF có thể chưa có dòng nào trên Dashboard.

### 01:00–02:00 · Quản lý bộ

Mở **Bộ chứng từ**, tìm 265215. Chỉ PO khai báo và PO phát hiện từ Invoice. Cho thấy hai lựa chọn tải Excel chung hoặc tách riêng. Dùng **Mở đối chiếu** để tiết kiệm thời gian.

> PO khai báo giúp tìm hồ sơ. Khóa đối chiếu lấy từ mỗi dòng nên một Invoice có thể chứa nhiều PO.

### 02:00–04:00 · Excel 265215 và Mapping

1. Mở **Mapping dữ liệu và tra cứu D365**, bung một sheet để chỉ hàng tiêu đề, cột và tên trường. Mở sheet khác để giải thích nhận diện bằng nội dung.
2. Tra một PO trong danh sách gợi ý rồi bấm **Tra toàn bộ Line**. Chỉ một Line và nguồn sheet/hàng. Nhiều bản ghi cùng khóa có thể xuất hiện ở nhiều sheet. Đọc số Line trên tiêu đề thay vì đếm hàng nguồn.
3. Mở dòng Invoice từ kết quả. Chỉ đơn vị, số lượng, đơn giá, thành tiền, MFG và ECUS. Chỉ giá trị trống khi thiếu căn cứ.

> Em lập chỉ mục PO + Line trước để phát hiện xung đột. Sau đó mới tìm ứng viên theo PO + Item. Nếu có nhiều Line cùng Item thì cần kiểm tra, em không chọn dòng đầu.

### 04:00–06:00 · Giải thích hai ngoại lệ Excel

- Đóng chi tiết. Bấm **Cần xem**, mở một dòng có khác đơn vị. Chỉ cảnh báo công thức tham chiếu ở PL. Giải thích tại sao giá trị giống Invoice vẫn chưa phải bằng chứng độc lập. Mở phần quy đổi và mô tả chiều của hệ số. Để trống khi chưa có căn cứ.
- Bấm **Không tìm thấy**, chọn dòng có PO hợp lệ nhưng thiếu Line. Đọc riêng trạng thái ECUS. Nếu có gợi ý, chỉ độ giống, số trị số trùng và cảnh báo mapping. Có thể điền thử vào form rồi đóng mà chưa lưu.
- Nếu thời gian cho phép, chuyển về phiên bản cũ và quay lại bản mới nhất. Không hứa phiên bản cũ có đầy đủ tính năng mới.

> Nếu một đơn vị Invoice bằng k đơn vị đích thì lượng đích bằng lượng gốc nhân k, đơn giá đích chia k. Thành tiền nguồn vẫn cần kiểm tra riêng.

### 06:00–08:30 · PDF 265205 và bằng chứng OCR

Từ **Bộ chứng từ** mở 265205 → **Mở OCR và kiểm tra**. Chọn một trang Invoice và một trang PL. Chỉ dấu hiệu phân loại và trang tiếp nối. Bấm **Cảnh báo tiếp theo** trên trang có nhiều cảnh báo, sau đó bấm ô để phóng to.

> Em tách dòng theo đường kẻ, đọc các dải chữ từ trên xuống. Vùng cắt hẹp có thể làm rơi dấu gạch dưới. Em giữ cả hai lượt đọc để kiểm tra. Với thành tiền bị dấu màu che, hệ thống thử hai cách lọc màu rồi so với phép nhân. Tiền được đọc từ ảnh.

Chỉ một gợi ý ký tự. Nếu cần minh họa thay đổi tạm, khôi phục đúng giá trị trước khi rời màn hình. Vào **Xác minh nhãn** để chỉ ảnh độc lập và cách chấm. Không gán nhãn nếu chưa đọc rõ. Trở về bản OCR.

### 08:30–10:00 · Xem trước đối chiếu

Chọn D365 và ECUS, bấm **Xem trước đối chiếu**. Trong lúc chờ, giải thích cùng một bộ quy tắc chạy cho Excel và PDF sau chuẩn hóa. Đọc riêng các thẻ PO, Line, PL, ECUS, phép nhân và tiền D365. Bấm thẻ Line có ngoại lệ rồi chọn dòng để về ảnh.

> Có thể tìm được PO và khớp phép nhân nhưng vẫn thiếu Line. Tỷ lệ khớp danh mục đo khả năng tra cứu. Muốn biết độ chính xác OCR, em cần nhãn đọc độc lập.

### 10:00–11:30 · Điều chỉnh và lịch sử

**Khi có căn cứ và được phép lưu**, xác nhận sau khi kiểm tra toàn bộ trang. Mở **Chưa khớp Line**, xem ảnh cả Invoice và PL, kiểm tra ứng viên và ECUS. Chỉ sửa ô thực sự sai. Nhập lý do và chạy lại. Chỉ liên kết cha, số Line trước/sau và lịch sử. Phân biệt **Xác nhận đã xem** với chỉnh giá trị.

**Nếu chưa xác minh**, giữ nguyên bản nháp. Dùng bộ Excel để chỉ các lần chạy đã lưu và cách nhập lý do. Nêu kết quả thử bằng giao dịch rollback, không gọi đó là quyết định nghiệp vụ. Nếu mã in đúng nhưng danh mục khác, chuyển cho người phụ trách dữ liệu kiểm tra.

### 11:30–12:00 · Kết luận

> Giá trị của hệ thống là chỉ được dòng nào có thể so, dòng nào cần kiểm tra và căn cứ của từng kết luận. Giới hạn hiện tại là bố cục OCR, nguồn xác minh quy đổi và xử lý đồng bộ. Bước tiếp theo em sẽ đo trên mẫu khác và ưu tiên các lỗi có ảnh hưởng đến quyết định theo Line.

## Điều chỉnh thời lượng

- **10 phút** · Rút phần quản lý bộ 30 giây, Mapping 30 giây và lịch sử 1 phút. Giữ hai tình huống sai lệch và phần OCR.
- **15 phút** · Dùng thêm 1 phút cho ERD và 2 phút chạy một test trong [bài thực hành](Phong%20van.md). Nếu OCR chạy lâu, trình bày thuật toán trên bản có sẵn thay vì bấm quét nhiều lần.
- Nếu hết phiên, dừng chia sẻ khi đăng nhập lại. Nếu gặp 409, tải bản mới nhất rồi so thay đổi. Nếu gặp 422, kiểm tra vai trò tệp, dữ liệu số và đủ hai loại chứng từ. Không chỉnh file gốc để vượt lỗi.
