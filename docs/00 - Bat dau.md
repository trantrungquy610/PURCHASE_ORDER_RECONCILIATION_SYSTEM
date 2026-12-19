# SPOX · Bắt đầu

Mục tiêu demo là mở một Job, chỉ ra từng dòng PO chênh lệch ở đâu, truy về chứng từ gốc và xác nhận sau khi sửa.

**Bàn giao** · [[Nghiem thu|Đối chiếu đề 02 và kiểm thử]] · [[API|Hợp đồng API và lỗi]]

**Trình bày** · [[Demo|Demo trực tiếp 12 phút]] · [[Phong van|Câu hỏi và bài thực hành]]

- [[Quan ly bo|Đăng nhập, Dashboard và quản lý bộ]]
- [[PDF OCR|Phân loại, trích xuất và kiểm tra PDF]]
- [[Kien truc|Kiến trúc, màn hình và dữ liệu]]
- [[Excel v2|Quy đổi UOM, sửa mã và chạy lại]] · [[Excel v1|Quy tắc nền]] · [Mở ứng dụng](http://127.0.0.1:8135)
- [[Khao sat du lieu|Khảo sát dữ liệu thật trên máy nội bộ]]
- [[Doi chieu|Phân loại, mapping và thuật toán chọn dòng]]
- [[Cong cu|Cách dùng Graphify và Obsidian]]
- [[Graphify/graph.canvas|Sơ đồ mã nguồn]] · chạy `python tools/graph.py` nếu chưa thấy.

## Kế hoạch 48 giờ đề xuất

| Giờ | Kết quả cần kiểm chứng |
|---|---|
| 0–6 | Kiểm kê hai bộ, xác định sheet, thử OCR trên một trang, kiểm tra độ phủ PO trong D365 |
| 6–16 | Lưu Job, đọc PDF và Excel, phân loại, hiển thị JSON gốc và bản chỉnh sửa |
| 16–28 | Nạp D365 và ECUS, chạy đối chiếu từng dòng, kiểm thử nhiều PO và dòng trùng mã |
| 28–40 | Hoàn thiện luồng web, lọc lỗi, sửa và xác nhận, lịch sử, đăng nhập và dashboard |
| 40–48 | Chạy lại hai bộ thật, kiểm tra cài đặt sạch, hoàn thiện tài liệu và tập demo |

## Trước khi nộp

- [ ] Có lịch sử Git, README chạy được, khai báo AI, migration và tài liệu API.
- [ ] Cập nhật kiến trúc, bảng mapping, thuật toán và test case theo kết quả thực tế.
- [ ] Ghi lỗi và giới hạn đã quan sát. Giữ workbook theo dõi gốc nguyên vẹn.
- [ ] Chuẩn bị demo trực tiếp hoặc video qua kênh được phép. Dừng ở màn hình đối chiếu.
