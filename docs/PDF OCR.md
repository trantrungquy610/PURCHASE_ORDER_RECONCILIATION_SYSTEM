# PDF · Phân loại, OCR và kiểm tra

[[Quan ly bo|Quản lý Job]] · [[Kien truc|Kiến trúc]] · [[Excel v2|Điều chỉnh sau đối chiếu]]

## Trình tự demo

1. Mở [SPOX](http://127.0.0.1:8135), đăng nhập và chọn mã bộ trong **Bộ chứng từ**. Chọn **Mở OCR và kiểm tra**. Nếu có bản nháp, ứng dụng mở bản mới nhất. Có thể xem lại bản cũ bằng danh sách OCR.
2. Với bộ mới, chọn hai PDF riêng rồi bấm **Phân loại và chạy OCR**. Thứ tự và tên tệp không quyết định vai trò. Chờ tác vụ cục bộ hoàn thành. Mỗi tệp giới hạn 16 MB và 6 trang, không có mật khẩu.
3. Chọn từng thẻ trang, xem loại gốc và dấu hiệu nhận diện. Chỉnh loại nếu cần. Trang chưa xác định hoặc thiếu bảng sẽ chặn xác nhận. Khi đổi loại, kiểm tra lại ý nghĩa các cột theo bố cục mới.
4. Mở **Thông tin đầu trang và tổng cộng**. Kiểm tra số hóa đơn, ngày, bên bán, bên mua, tiền tệ và tổng tiền trên trang chứa thông tin. Số PO được lấy từ từng dòng. Đọc các tổng trọng lượng và kiện trên trang cuối PL. Tránh nhập lặp tổng của cả nhóm cho từng mặt hàng.
5. Chọn dòng, bấm vào trường để xem vùng ảnh được đánh dấu và phóng to. Đối chiếu chuỗi OCR gốc với ô có thể sửa. Ô vàng biểu thị thiếu giá trị hoặc điểm dưới 90%. Đây là ngưỡng hỗ trợ kiểm tra, không phải xác suất đúng. Ưu tiên PO, mã hàng dài, dấu gạch, dấu thập phân và thành tiền. Trường MFG không có cột riêng được để trống cho người kiểm tra.
6. **Lệch khóa** báo chưa tìm thấy PO + Item ở tài liệu kia. Khi chỉ có một dòng cùng STT ở phía kia, có thể chuyển đến xem ảnh. STT không phải Line Number. Không chép mã D365 để làm khớp.
7. Nhập lý do và bấm **Lưu chỉnh sửa**. Xem lịch sử để kiểm tra người sửa, thời gian và giá trị trước/sau. Chỉ lưu khi có thay đổi. Bản mới quét có thể xác nhận nguyên trạng khi đã kiểm tra đúng.
8. Chọn hai workbook tham chiếu D365 và ECUS. Sau khi kiểm tra toàn bộ trang, đánh dấu xác nhận và bấm **Xác nhận và chạy đối chiếu**. Lần chạy được lưu cùng Job. Bản OCR đã xác nhận chuyển sang chỉ đọc. Nếu cần sửa tiếp, dùng luồng điều chỉnh theo phiên bản hoặc quét bản mới.

## Kiểm tra ký tự mã hàng

Với bản quét mới, RapidOCR đọc lại riêng cột Item bằng vùng cắt rộng hơn ở chân chữ để giữ nét gạch dưới bị tách khỏi dòng. Cả hai lượt dùng cùng ảnh và cùng mô hình nên vẫn có thể cùng sai. Ô vàng cũng báo khi hai lượt đọc khác nhau. Trong JSON gốc, `text` và `score` giữ lần đọc đầu, `expanded` giữ lần đọc thứ hai. `use_expanded` cho biết bản nháp ban đầu đã dùng kết quả mở rộng khi thay đổi duy nhất là thêm dấu `_` vào mã có sẵn. Bản nháp cũ giữ nguyên, cần quét mới để có lần đọc thứ hai.

Chọn ô mã hàng và xem ảnh trước khi sửa. Vùng **Kiểm tra ký tự mã hàng** hiển thị đoạn khác giữa hai lần đọc. **Dùng OCR gốc** hoặc **Dùng OCR mở rộng** thay toàn bộ ô, kể cả phần vừa gõ. Mở **Ký tự dễ nhầm** để đổi đúng một vị trí, tính từ 1 trong ô hiện tại. Các cặp như O/0 và I/1 chỉ là gợi ý theo hình dạng. Kiểm tra lại rồi lưu kèm lý do như bước 7.

## Đánh giá mã hàng cục bộ

Chạy từ gốc repo với môi trường Python của ứng dụng. Lệnh đầu chỉ dùng một lần nếu chưa có mẫu. Lệnh sau chạy lại OCR và so sánh trên cùng các ô. Có thể bỏ `--d365` cùng đường dẫn nếu chỉ chấm nhãn.

```powershell
.\.venv\Scripts\python.exe -m tools.evaluate_ocr assignment/original/265205 --template data/ocr-labels.json
$d365 = (Get-Item assignment/original/POD*.xlsx).FullName
.\.venv\Scripts\python.exe -m tools.evaluate_ocr assignment/original/265205 --labels data/ocr-labels.json --d365 $d365
```

- Mẫu JSON trống dùng SHA-256 của PDF, loại chứng từ, trang và dòng trong bảng trên trang, đếm từ 1. Giữ tất cả dòng. Đọc độc lập trên PDF gốc, nhập `item` dạng chuỗi giữ số 0 và dấu phân cách. Chỉ đặt `verified` thành `true` sau khi kiểm tra. Không lấy nhãn từ dự đoán hay danh mục. Thư mục data được Git bỏ qua. Kiểm tra đồng bộ OneDrive trước khi nhập dữ liệu thật.
- So số dòng phát hiện (`detected`) với ảnh trước khi chấm. Phép đo chỉ bao gồm các ô đã phát hiện và có nhãn (`verified`). Mã được chuyển thành chữ hoa và bỏ khoảng trắng. Khi có nhãn, `exact_rate` là tỷ lệ đúng toàn mã, `cer` là tổng số lần chèn, xóa, thay ký tự tối thiểu chia cho tổng chiều dài nhãn. CER càng thấp càng tốt.
- So sánh lượt gốc (`baseline`) và giá trị khởi tạo (`draft`). `either_crop_rate` đo tỷ lệ có ít nhất một lượt đọc đúng. `regressions` đếm mã đúng ở lượt gốc nhưng sai trong nháp. Khi chưa có nhãn, chương trình bỏ các chỉ số này.
- `catalog_item_hits` và `catalog_pair_hits` đếm dòng có mã hoặc cặp PO + mã xuất hiện trong D365, kể cả khi nhiều Line cùng khóa. Các số này chỉ giúp phát hiện bất thường. D365 được đọc sau OCR. Nên đánh giá thêm trên bộ chưa dùng để chỉnh thuật toán trước khi kết luận về khả năng áp dụng cho mẫu khác.

## Thuật toán và giới hạn

- PyMuPDF kết xuất ảnh xám. OpenCV ước lượng góc nghiêng bằng đường thẳng, phát hiện đường kẻ dọc và ngang. Bộ tách bảng chuyên cho mẫu SPOX 9 cột, một bảng trên mỗi trang. PDF không kẻ bảng, trang ngang hoặc bố cục khác có thể không tách được. Không có chức năng tự thêm dòng bị mất. Phải kiểm tra số dòng và quét lại nếu thiếu.
- RapidOCR chạy cục bộ với ONNX Runtime. Mỗi trang chính cần ít nhất hai dấu hiệu thuộc cùng một nhóm. Invoice dựa vào Commercial Invoice, Unit Price, Amount. PL dựa vào Packing List, Net Weight, Gross Weight, Package No. Nếu xung đột hoặc thiếu bằng chứng thì để unknown. Trang tiếp nối kế thừa loại khi lưới khớp trang trước và không có dấu hiệu trái chiều. Nhãn tiếng Anh dựa vào từ khóa, không phải bộ phát hiện ngôn ngữ tổng quát.
- Nhận diện từng dải chữ trong ô rồi ghép mã xuống dòng. Giữ nguyên dấu phân cách. Ghi tọa độ và điểm thấp nhất trong các dải. Chuẩn hóa số theo mẫu được hỗ trợ, để trống khi không đọc chắc định dạng. Nhận diện đường kẻ thiếu ở cột cả bì và kiện để đánh dấu ô gộp. Số nhận dạng từ con dấu hoặc vùng chữ chồng có thể sai.
- Không tra cứu danh mục trong bước OCR. Khi xác nhận, xử lý từng trang như một sheet logic, đánh số liên tục trong hai file. Giữ số tệp, trang thật và hàng trong trang. Tái sử dụng đối chiếu, review, lịch sử và dashboard. Kết quả thiếu khóa có thể xuất phát từ OCR hoặc dữ liệu thật. Không dùng tỷ lệ tìm thấy khóa làm thước đo độ chính xác OCR.

## Lưu trữ và API

[Migration 003](../migrations/003_pdf.sql) lưu JSON gốc và bản làm việc trong extractions, ảnh JPEG đã căn thẳng trong extraction_pages và từng lần sửa trong extraction_edits. Dữ liệu nhạy cảm nằm trong volume PostgreSQL. Giữ PDF gốc ở thư mục riêng. API trả JSON qua phiên đã đăng nhập. Ảnh chỉ tải theo từng trang.

| Endpoint | Chức năng |
|---|---|
| POST /api/jobs/{job}/extractions | Multipart first, second. Tạo bản OCR và trả id |
| GET /api/jobs/{job}/extractions | Liệt kê phiên bản mới nhất trước |
| GET /api/extractions/{id} | original, working, fields, revision, history và run_id |
| GET /api/extractions/{id}/pages/{n} | JPEG theo số trang logic từ 1 |
| PUT /api/extractions/{id} | JSON gồm revision, note và pages lấy từ working. Kiểm tra số dòng, lưu phần thay đổi |
| POST /api/extractions/{id}/confirm | Multipart revision, confirmed=true, d365, ecus. Tạo run trong một giao dịch |

HTTP 409 báo phiên bản cũ hoặc bản đã khóa. HTTP 422 báo tệp, loại trang hoặc số không hợp lệ. Kiểm tra trước khi xác nhận vì một số trường trống vẫn được phép qua để hiển thị MISSING.

## Kiểm thử tích hợp

Trên máy có bộ gốc và bản OCR mới nhất chưa xác nhận, chạy PowerShell từ gốc repo. Test dùng hai workbook gắn chỉ đọc và hoàn tác các bản ghi sửa, xác nhận và run sau khi kiểm tra.

```powershell
$d365=(Get-Item assignment/original/POD*.xlsx).FullName
$ecus=(Get-Item assignment/original/Ecus*.xlsx).FullName
$OutputEncoding=[System.Text.UTF8Encoding]::new($false)
Get-Content tests/integration_pdf.py -Raw -Encoding utf8 | docker compose run --rm -T --no-deps -v "${d365}:/inputs/d365.xlsx:ro" -v "${ecus}:/inputs/ecus.xlsx:ro" web python -
```
