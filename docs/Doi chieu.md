# Từ chứng từ đến dòng PO

[[Kien truc]] · [[00 - Bat dau]] · [[Graphify/select_candidate()|Hàm chọn ứng viên]]

## Phân loại trước khi đối chiếu

Đây là kế hoạch theo đề và phụ lục. Xem [[Excel v1]] để biết phạm vi đã triển khai và [[Khao sat du lieu]] trên máy nội bộ cho kết quả kiểm chứng.

| Nguồn | Dấu hiệu cần kiểm tra | Cách dùng |
|---|---|---|
| 265205 | PDF có số hóa đơn, tiền tệ, đơn giá hoặc có kiện, trọng lượng | Dùng PyMuPDF, OpenCV và RapidOCR cục bộ. Giữ trang và vùng OCR để review |
| 265215 | Workbook có vùng Invoice và Packing List, có thể nhiều PO | Đọc từng sheet và vùng bằng openpyxl, giữ PO theo dòng |
| POD365 | PO, Line Number, Item Number, MFG Part Number, Net Amount | Đọc toàn bộ bảng Open PO, kiểm tra PO thực sự tồn tại |
| ECUS | Part Number, AX UOM, DVT (HQ), HS Code, Mã HQ | Tra mã, tên hàng và quy đổi có căn cứ |
| PC Admin_Book1.xls | Chưa rõ chức năng | Dùng xlrd nếu đúng XLS, kiểm tra header và nội dung. Giữ UNKNOWN nếu thiếu căn cứ |
| ToKhaiHQ7X…xls | Tờ khai tham chiếu theo phụ lục | Loại khỏi đầu vào, giữ nguyên file |
| Test & Issue Tracking | Biểu mẫu kiểm thử | Tách khỏi nguồn nghiệp vụ |

Nhận diện định dạng thật và ngôn ngữ. Lưu dấu hiệu dùng để phân loại. Khi thiếu căn cứ, cho người dùng sửa và lưu lịch sử. Không suy loại chỉ từ tên file.

## Thứ tự xử lý

1. Giữ bản gốc và vị trí nguồn. Chuẩn hóa mã dạng chuỗi, tách Invoice theo PO. Thiếu khóa → MISSING. PO không có trong D365 → NOT_FOUND, không tự tạo.
2. Trong đúng PO, tìm Item Number. Hàm `select_candidate` minh họa bước này. Nhiều dòng cùng mã → REVIEW, giữ từng Line Number. CANDIDATE chỉ là tín hiệu nội bộ, chưa đủ để kết luận MATCH.
3. So sánh MFG Part Number độc lập với Item Number. Đọc Item Name, Manufacturer ID nếu có từ D365. Ghép PL theo PO và mã, rà soát nếu có nhiều cách phân bổ. Tránh dùng lại một dòng D365 cho nhiều dòng Invoice ngoài ý muốn.
4. Tra Item Number với Part Number ECUS. Thiếu mapping → NOT_FOUND ở trường tương ứng. Không suy diễn HS Code. So đơn vị ba nguồn trước khi so số lượng. Thiếu hệ số đáng tin cậy → REVIEW.
5. So Unit Price và Amount của Invoice với Unit Price và Net Amount của D365. Giữ giá trị nguồn khi kiểm tra lại phép nhân. Ghi MATCH hoặc MISMATCH theo trường có đủ căn cứ và hiển thị chênh lệch.
6. Khi sửa sau đối chiếu, chạy lại toàn bộ bộ chứng từ và giữ lịch sử. Phân biệt xác nhận của người dùng với trạng thái tính toán.

## Ca kiểm tra bổ sung

- Đổi tên bản sao thử nghiệm trong vùng dữ liệu riêng, kiểm tra nhận diện theo nội dung.
- Với bộ nhiều PO, kiểm tra tổng số dòng trước và sau tách, đối chiếu lại từng PO.
- Nếu PO thật không có trong bảng cung cấp, hiển thị NOT_FOUND và chứng minh bằng tìm kiếm. Không sửa dữ liệu để ép khớp.
- Kiểm tra trường hợp thiếu quy đổi, thiếu ECUS, sai tiền, OCR sai và sửa lại. Ghi rõ ca nào chưa gặp trong bộ thật.
