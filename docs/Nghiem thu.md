# Đề 02 · Biên bản tự kiểm trước bàn giao

[Chạy ứng dụng](../README.md) · [ERD](Kien%20truc.md) · [API](API.md) · [Mapping cột](Excel%20v1.md) · [Điều chỉnh](Excel%20v2.md) · [OCR](PDF%20OCR.md)

Phạm vi demo trực tiếp kết thúc ở PO Reconciliation và Review Detail. Cột kiểm tra cho biết cách tự xác nhận. “Một phần” nghĩa là có giới hạn cần nêu khi trình bày. Không cam kết độ chính xác OCR cho chứng từ ngoài hai bố cục đã thử.

## Đối chiếu yêu cầu

| Mục | Mức | Chức năng và bằng chứng |
|---|---|---|
| 3.1 Dashboard | Có | Sáu chỉ số, phân bố trạng thái, hàng đợi ngoại lệ. View job_summary chỉ tính lần mới nhất mỗi bộ. Bộ đã xử lý có thể còn chờ xác nhận |
| 3.2 Quản lý bộ | Có | Tạo, sửa, tìm kiếm và lọc, PO khai báo riêng với PO thực, nhà cung cấp, tải lên và xem lịch sử. Thử mã trùng và PO khai báo lệch |
| 3.3 Invoice Header | Một phần | PDF đọc số, ngày, bên bán, bên mua, tiền tệ, tổng khi có dấu hiệu. PO lấy theo dòng. Excel lấy PO theo dòng và tiền tệ từ tiêu đề, chưa trích đủ đầu trang như PDF |
| 3.3 Chi tiết và PL | Một phần | Hỗ trợ bảng nhiều dòng, mã, mô tả, lượng, đơn vị, giá và tiền Invoice, nguồn gốc nếu có, kiện, tịnh, cả bì PL. Ô gộp cần xem tổng. MFG PDF bổ sung thủ công khi có căn cứ |
| 3.3 Review và lưu | Có theo luồng | PDF có ảnh, vị trí, điểm, JSON gốc và nháp sửa trước xác nhận. Excel giữ cột đã đọc, cache và công thức, chỉnh trường cho phép bằng chạy lại sau nhập. Không lưu toàn bộ file gốc |
| 3.4 D365 | Có | Nhận diện sheet đủ nhãn, truy vấn đúng PO trong lần chạy, cả Line ngoài Invoice. Mở Mapping để kiểm tra số sheet, nguồn, tên hàng, MFG và Manufacturer ID nếu có |
| 3.5 ECUS | Có theo cột nguồn | Part Number → Item. Hiển thị HS, mã HQ, tên và đơn vị. Các cột phụ khả dụng trong evidence. Thiếu mã hoặc trùng phải xử lý riêng, không tự thêm HS |
| 3.6–3.7 PO, Line, nhiều PO | Có | PO + Line định danh D365. PO + Item tìm ứng viên trong từng PO. Cùng Item khác Line, khóa Invoice lặp hay dữ liệu xung đột phải review. Không tự phân bổ dòng mơ hồ |
| 3.6–3.7 So sánh | Có theo căn cứ | Tách MFG khỏi Item, so lượng ba nguồn, kiểm tra UOM trước khi so, giá và tiền theo tiền tệ, phép nhân riêng. Item Name và Manufacturer ID lấy từ D365 để tham chiếu |
| 3.8 Trạng thái và lịch sử | Có | MATCH, MISMATCH, MISSING, REVIEW, NOT_FOUND. Xem checks, evidence, ghi nhận hoặc mở lại review. Chỉnh sửa tạo phiên bản mới |
| 4 UI/UX | Có theo luồng | Login → Tổng quan → Bộ chứng từ → Tạo bộ → Chi tiết → Tải chứng từ → Kiểm tra OCR → Mapping → Đối chiếu PO → Chi tiết dòng. Một số bước nằm trong cùng màn hình |
| 5–6 Kỹ thuật | Có cho demo | React, TypeScript, CSS, FastAPI, PostgreSQL, Docker Compose. Validation qua Pydantic và parser, log lỗi DB theo SQLSTATE. Thay workbook cùng cấu trúc bằng lần nhập mới. Thay nhãn cột cần sửa parser và test |
| Phụ lục B/C | Một phần | Phân loại XLSX theo sheet đầu mục, PDF theo tín hiệu và lưới từng trang. UNKNOWN trên PDF có thể sửa và lưu lịch sử. Sheet lạ hiện ở Mapping nếu tệp vẫn có đủ bảng, không có màn gán lại sheet. Thiếu bảng bắt buộc sẽ báo lỗi. Chưa hỗ trợ ảnh rời, email, B/L, XLS cũ, phân loại đa ngôn ngữ hay nhiều bảng nối dọc trên cùng sheet |
| 7–8 Bàn giao và giải thích | Demo trực tiếp | Source, migration, README, tài liệu, test, lịch sử Git. Chạy và trình bày tại máy được phép. Không công khai dữ liệu, không tích hợp D365 production hoặc xuất chứng từ thương mại |

## Ca kiểm thử có thể lặp lại

Tạo môi trường theo README. Tên module dưới đây thuộc thư mục tests. Dữ liệu giả lập chỉ dùng trong test. Cơ sở dữ liệu tích hợp phải có đủ 5 migration.

| Ca | Thao tác hoặc module | Kết quả cần kiểm tra |
|---|---|---|
| AT01 | test_auth, test_openapi | Phiên hết hạn trả 401, origin khác trả 403, hợp đồng khớp schema |
| AT02 | integration_jobs | Mã bộ trùng bị từ chối, nhập chung và tách file đều được, không đếm hai lần, xác nhận rồi mở lại |
| AT03 | test_excel, test_engine | Bỏ chân bảng, giữ công thức, khóa khác PO không ứng tuyển, trùng hoặc xung đột cần review |
| AT04 | test_engine | Thiếu MFG không thay bằng Item, ECUS thiếu hoặc nhiều kết quả không tự chọn. Sai lượng cùng đơn vị mới kết luận lệch |
| AT05 | test_adjustments | Quy đổi lượng và giá theo chiều ngược nhau. Hệ số âm, cặp khác hoặc sửa master bị chặn. Đổi khóa bỏ hệ số cũ |
| AT06 | test_pdf, test_marks, test_invoice_ocr | Phân loại theo nội dung, bảo toàn dấu phân cách, không sinh tiền thiếu căn cứ |
| AT07 | test_extraction_review, test_evaluate_ocr | Không mất dòng khi sửa. Nhãn sai nguồn hoặc trùng bị từ chối. Thiếu nhãn không báo tỷ lệ đúng |
| AT08 | integration_pdf, quy trình trong hướng dẫn OCR | Kiểm tra lưu và rút nhãn nếu có ô trống, xung đột revision, preview bằng confirm. Thử chạy lại khi có một ứng viên phù hợp. Hoàn tác giao dịch |
| AT09 | Trên web với Excel thật | Mở Mapping, tra PO, chọn dòng đã ghép, kiểm tra nguồn và công thức. Lọc dòng chưa khớp, kiểm tra cảnh báo ECUS trước khi thay mã |
| AT10 | Trên web với PDF thật | Chuyển cảnh báo, kiểm chứng bằng ảnh, xem trước, chọn thẻ Line D365 để về dòng cần kiểm tra. Không đánh dấu đã xác nhận nếu chưa đọc ảnh |
| AT11 | Trên máy trống | Khởi tạo DB, chạy lại 002–005, build web, đăng nhập. Dashboard mới không có bộ cho tới khi nhập |

## Tiêu chí giao bản

- Chạy unit test, build, hai bài kiểm tra tích hợp theo [README](../README.md) và [PDF OCR](PDF%20OCR.md). Test PDF chọn bản nháp chưa xác nhận mới nhất trên toàn máy. Kiểm tra đúng bộ trước khi chạy. Rollback giữ dữ liệu nghiệp vụ, số thứ tự ID có thể nhảy.
- Kiểm tra `git status -sb`, `git diff --check` và `git ls-files`. Gói mã bằng `git archive` từ commit đã kiểm tra. ZIP không chứa lịch sử Git. Để cung cấp lịch sử, dùng repository riêng qua kênh được phép.
- Tách mã nguồn khỏi tài liệu gốc, .env, nhãn, ảnh, bản ghi DB và đồ thị nội bộ. Đăng nhập trước khi chia sẻ màn hình. Máy khác không thể mở địa chỉ loopback của máy demo.
