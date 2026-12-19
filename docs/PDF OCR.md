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

## Kịch bản demo từ ảnh đến Line

1. Chọn bản quét mới nhất. Xem các ô PO và thành tiền màu vàng trước. Với Invoice, hệ thống đọc lại PO trên các kênh màu và các vùng có lề khác nhau. Chỉ dùng một phương án duy nhất đọc được tại ô đó nếu khác đúng một ký tự và xuất hiện ở lượt đọc đầu ít nhất 3 lần, đồng thời ít nhất gấp 4 lần PO gốc trong cùng PDF. Hai PO thật vẫn có thể rất giống nhau. Kiểm tra lại với ảnh trước khi xác nhận.
2. Với thành tiền, hệ thống đọc kênh đỏ và giá trị lớn nhất của ba kênh màu để giảm ảnh hưởng dấu màu. Chỉ đề xuất vào nháp khi hai kết quả đọc cùng giá trị chuẩn hóa và bằng chính xác số lượng nhân đơn giá theo Decimal. Trường hợp làm tròn hoặc mực che kín cần xem thủ công. JSON gốc giữ các lượt đọc ở `reads`, giá trị dùng thay thế ở `refined`. Đọc lại cùng ảnh vẫn có thể cùng sai.
3. Bấm **Xác minh nhãn** để nhập mã từ ảnh khi dự đoán đang ẩn. Dùng danh sách để bỏ qua ô mờ. **Xác minh và tiếp tục** lưu một nhãn và chuyển đến ô chưa chấm. Chọn lại dòng đã chấm để sửa hoặc **Rút nhãn**. Có thể thực hiện cả sau khi xác nhận OCR. Nhãn không sửa dữ liệu đối chiếu. **Tải nhãn JSON riêng tư** xuất định dạng dùng với `--labels` bên dưới. Giữ tệp ngoài Git và tránh thư mục đồng bộ.
4. Quay về bản OCR, lưu các chỉnh sửa, chọn D365 và ECUS. Bấm **Xem trước đối chiếu** để xem bảng tổng hợp trước khi xác nhận. Bấm thẻ chưa khớp rồi chọn dòng để về đúng ảnh. Preview chỉ tính trên bản đã lưu và không tạo lịch sử chạy. Khi đổi tệp hoặc chỉnh dữ liệu, cần xem trước lại.
5. Sau khi kiểm tra, xác nhận để mở màn hình kết quả. Thẻ **Line D365** lọc cả dòng có trạng thái tổng hợp do lỗi khác. Bấm dòng, đối chiếu ảnh Invoice, PL, thông tin PO, đơn vị và ứng viên. Nếu mã chứng từ thực sự khác danh mục, giữ nguyên và ghi căn cứ ở **Ghi nhận review**. Một ứng viên duy nhất vẫn có thể sai.
6. Nếu xác minh được lỗi, sửa mã trong Invoice. Chỉ điền thử sang PL sau khi kiểm tra ảnh riêng của dòng PL đã ghép duy nhất. Rà soát thay đổi, đánh dấu xác minh, nhập lý do và bấm **Lưu phiên bản và chạy lại**. Đóng bảng chi tiết để so số Line khớp giữa hai lần. Chọn lần cũ để kiểm tra lịch sử. Điểm OCR dùng nhãn hiện tại và bản nháp ban đầu, không tăng theo chỉnh sửa hậu kiểm.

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

[Migration 004](../migrations/004_labels.sql) lưu lịch sử nhãn theo bản OCR, trang logic, dòng và phiên bản. Mỗi lần ghi giữ người thao tác và thời gian. Phiên bản cũ bị từ chối với HTTP 409. Rút nhãn tạo phiên bản có giá trị null. Chạy migration theo README nếu dùng volume cũ.

- `PUT /api/extractions/{id}/labels` nhận page, row, version và item dạng chuỗi hoặc null. Trang logic và dòng tính từ 1. GET chi tiết OCR trả thêm assessment gồm entries và scores.
- `POST /api/extractions/{id}/preview` nhận multipart revision, d365, ecus. Dùng chung bước đọc và đối chiếu với confirm. GET chi tiết lần chạy PDF trả thêm pdf_summary.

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
