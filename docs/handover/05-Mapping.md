# 05. Ánh xạ dữ liệu chứng từ

Mục 7.5, đề 02. Tài liệu mô tả dữ liệu thực sự đi qua bộ đọc và PostgreSQL. **Ánh xạ** trả lời “giá trị nào trên chứng từ đi vào trường nào?”. **Đối chiếu** dùng các trường đó để chọn dòng và đánh giá sai lệch. Xem [quy tắc nền](../Excel%20v1.md) và [quy đổi](../Excel%20v2.md).

## 1. Chọn nguồn và nhận diện bảng

| Vai trò khi tải | Nội dung bắt buộc | Kết quả trong `tables` |
|---|---|---|
| `documents` dạng XLSX | Hóa đơn và phiếu đóng gói (PL) ở các sheet riêng, hoặc chỉ hóa đơn nếu gửi thêm `packing` | `invoice` và/hoặc `packing` theo cách tải |
| `packing` riêng | Bảng PL | `packing` |
| `first`, `second` dạng PDF | Cả hai tệp sau kiểm tra phải cung cấp đủ hai loại bảng. Phân loại theo trang. | `invoice` và `packing` sau `prepared()` |
| `d365` dạng XLSX | Đơn mua hàng (PO) và dòng đơn (Line) | `d365` |
| `ecus` dạng XLSX | Danh mục hàng hóa | `ecus` |

Cả hai luồng đều cần D365 và ECUS khi đối chiếu. PO khai báo trong `jobs.declared_pos` phục vụ tìm hồ sơ. PO dùng để tra cứu đến từ từng dòng Invoice. Không đưa tờ khai, workbook quản lý kiểm thử hay bảng phụ chưa xác minh vào bộ nhập.

[excel.py](../../src/backend/extraction/excel.py) duyệt cả sheet ẩn theo thứ tự workbook. `identify()` tìm hàng đầu tiên có đủ tiêu đề bắt buộc của một loại. Hàm chuyển tên về chữ thường, lấy các nhóm ký tự từ và nối bằng khoảng trắng. Nếu nhiều cột khớp một tên, cột đầu tiên thắng. Riêng `price, amount, net, gross` chấp nhận hậu tố sau khoảng trắng trừ trường hợp có `logs`. Hệ thống không dựa vào tên file hay thứ tự cột cố định.

- Bỏ qua phần giới thiệu và hàng tiêu đề. Khi có cột No hoặc STT, giữ dòng Invoice/PL có STT số hoặc đủ PO, mã và lượng. Khi không có cột STT, cần PO hoặc mã. Vì thế dòng đánh số có thể thiếu mã và vẫn được kiểm tra.
- D365 và ECUS bỏ dòng không có cả mã lẫn PO. Dòng D365 giữ lại phải có PO và Line. Thiếu một trong hai làm lỗi cả lần nhập.
- Sheet chưa nhận diện giữ `unknown` trong manifest nếu file vẫn đủ dữ liệu. Bảng đã nhận diện sai vai trò hoặc thiếu dữ liệu của bất kỳ loại bắt buộc nào làm API trả 422. Chưa hỗ trợ gán lại loại sheet hoặc nhiều bảng nối dọc trên một sheet.

## 2. Từ tiêu đề Excel đến khóa chuẩn

Mỗi tên trong bảng dưới là một **tiêu đề bắt buộc**. Ô dữ liệu bên dưới vẫn có thể trống. Dấu “—” nghĩa là vai trò đó không bắt buộc cột này.

| Khóa trong `source.data` | Invoice | PL | D365 | ECUS |
|---|---|---|---|---|
| `po` | PO No. | PO No. | Purchase Order | — |
| `line` | — | — | Line Number | — |
| `item` | Item Code | Item Code | Item Number | Part Number |
| `description` | Description | Description | — | — |
| `unit` | Unit | Unit | Unit | — |
| `qty` | Qty | Qty | Quantity | — |
| `price` | Unit Price | — | Unit Price | — |
| `amount` | Amount | — | Net Amount | — |
| `currency` | — | — | Currency | — |
| `net` | — | Net Weight | — | — |
| `gross` | — | Gross Weight | — | — |
| `package` | — | Package No. | — | — |
| `hs` | — | — | — | HS Code |
| `customs` | — | — | — | Mã HQ |
| `ax` | — | — | — | AX UOM |
| `hq_unit` | — | — | — | DVT (HQ) |

**Tiền tệ Invoice.** Hàm đọc mã ba chữ cái cuối tiêu đề Unit Price và Amount. Chỉ ghi `currency` khi cả hai cùng mã. Nếu thiếu hoặc khác nhau, để trống. Đây là nhận diện theo mẫu chữ, chưa xác thực mã với danh sách tiền tệ.

`OPTIONAL` áp dụng chung khi tìm thấy nhãn. Bảng sau nhóm theo công dụng thường gặp.

| Nhãn nguồn | Khóa | Cách dùng |
|---|---|---|
| MFG Part Number | `mfg` | So riêng Invoice với D365, không điền bằng `item` |
| Item Name, Manufacturer ID, Vendor Name | `name`, `manufacturer`, `vendor` | Thông tin tham chiếu D365. Vendor không tự ghi đè nhà cung cấp của bộ. |
| Origin, Description | `origin`, `description` | Xuất xứ, mô tả. Description bắt buộc cho Invoice và PL. |
| Item Group, Production Code, Tên hàng | `group`, `production`, `local_name` | Thông tin ECUS nếu có |
| Đơn vị tính qui đổi | `factor` | Tham khảo. Phải xác minh chiều và cặp đơn vị trước khi áp dụng. |
| DVT2, License, Noted | `dvt2`, `license`, `notes` | Thông tin bổ sung |

Tên `Đơn vị tính qui đổi` phản ánh đúng cách viết trong parser. Biến thể “quy đổi” chưa có bí danh. `ax`, `hq_unit` và `unit` là ba trường riêng. Không lấy mã hải quan thay mã hàng hoặc tự sinh HS.

**Giá trị Excel.** Hai lượt mở chỉ đọc cho kết quả Excel lưu lần cuối và biểu thức. `raw` chứa chuỗi trước chuẩn hóa hoặc `null`, `formulas` chứa biểu thức bắt đầu bằng `=`, `data` chứa chuỗi đã tỉa khoảng trắng hai đầu, viết hoa và chuyển số thực nguyên về dạng nguyên. Ô thiếu cache thành chuỗi rỗng trong `data`. Không tự tính công thức, không khôi phục số 0 đầu nếu Excel chỉ hiển thị chúng bằng định dạng số. `qty, price, amount` không trống phải qua kiểm tra Decimal hữu hạn. Các ô gộp chỉ có giá trị ở ô neo.

## 3. Từ ảnh PDF đến bản nháp

[pdf.py](../../src/backend/extraction/pdf.py) tìm ít nhất hai tín hiệu trong đúng một nhóm. Invoice có Commercial Invoice, Unit Price, Amount. PL có Packing List, Net Weight, Gross Weight, Package No. Trang tiếp nối có thể kế thừa loại theo lưới. Nếu chưa đủ căn cứ, người dùng xem ảnh và sửa loại trên nháp. Trước khi xem trước hoặc xác nhận, mọi trang phải có loại hỗ trợ và có dòng.

| Vị trí trong dòng nháp, đếm từ 1 | Invoice | PL |
|---|---|---|
| 1 | `no` | `no` |
| 2 | `po` | `po` |
| 3 | `item` | `item` |
| 4 | `description` | `description` |
| 5 | `origin` | `unit` |
| 6 | `unit` | `qty` |
| 7 | `qty` | `net` |
| 8 | `price` | `gross` |
| 9 | `amount` | `package` |
| 10 | `mfg` do người dùng điền khi có căn cứ | Ô dự phòng, không chuyển vào PL |

[review.py](../../src/backend/extraction/review.py) giữ 9 ô ảnh và thêm ô thứ 10 ở bản nháp. `no` là STT in trên chứng từ, khác số hàng nội bộ và số Line D365. Ô gộp khởi tạo rỗng. Bản nháp có thể chọn lần đọc mở rộng của mã hàng hoặc kết quả tinh chỉnh PO, thành tiền. OCR không dùng D365 để điền lại mã.

- Đầu trang có `vendor, buyer, invoice_no, date, currency, total, net, gross, package`. Khi hợp nhất theo tệp, giá trị khác rỗng trên trang sau thay giá trị trước cùng trường. Cần kiểm tra khi các trang mâu thuẫn. `currency` đi vào từng dòng Invoice của tệp.
- PO và mã hàng PDF bỏ cả khoảng trắng bên trong, khác Excel. Dấu phân cách còn lại vẫn có ý nghĩa. Số hỗ trợ một số mẫu phân cách hàng nghìn và thập phân, chuẩn hóa về dấu chấm. Khi chuẩn bị dòng, ô số có nội dung nhưng không chuẩn hóa được gây lỗi. Ô trống cần kiểm tra riêng.
- `original` lưu kết quả gốc, tín hiệu, từ, vị trí và điểm OCR. `working` lưu các trang đang sửa. `extraction_edits.changes` lưu trường, vị trí, trước và sau. `item_labels` là nhãn đánh giá độc lập. Xem [hướng dẫn kiểm tra ảnh](../PDF%20OCR.md).

## 4. Truy từ kết quả về nguồn

| Nguồn | Cột tra cứu trong PostgreSQL | Phần còn lại |
|---|---|---|
| Invoice, PL | `document_lines(run_id, sheet_no, row_no)` có `kind, po, item, qty, unit, unit_price, amount`. `price` thành `unit_price`. | `source.data` giữ cả những trường không có cột riêng. `source.raw` và `source.formulas` giữ dấu vết. |
| D365 | `d365_lines(run_id, po, line_no)`, `line` thành `line_no` | `sources` chứa mọi dòng nguồn, `conflicts` liệt kê khóa bất đồng. Khi mã mâu thuẫn, xem từng nguồn, không dựa riêng vào cột `item`. |
| ECUS | `ecus_items(run_id, sheet_no, row_no)`, `item` thành `part` | `source.data` chứa các trường danh mục. Một mã có thể có nhiều bản ghi. |
| Kết quả | `results` cùng tọa độ Invoice, `selected_po` và `selected_line` khi chọn được | `checks` là trạng thái từng phép kiểm tra. `evidence` giữ Invoice, các danh sách PL, D365, ECUS, gợi ý và quy đổi. |

**Cách kiểm chứng một ô.** Mở chi tiết dòng trên màn hình đối chiếu, xác định loại nguồn trong `evidence` rồi đọc `sheet` và `row`. Với XLSX, tìm đúng vai trò trong `runs.manifest`, lấy `sheets[].fields.qty` để biết số cột lượng. Ví dụ minh họa, cột 6 ở hàng 7 là F7. Tọa độ bắt đầu từ 1. PL tải riêng dùng `file_sheet` để mở file gốc vì `sheet` nội bộ đã cộng `sheet_offset` bằng tổng số sheet tệp hóa đơn.

Với PDF, `sheet` là số trang logic liên tục qua hai tệp. Lấy `file` và `page` để mở trang gốc, `row` là vị trí dòng trên trang, `ocr.<trường>.box` và `score` là vùng và điểm đọc. `raw` giữ chữ OCR, `formulas` rỗng. Manifest có `extraction_id, ocr_revision, headers, pages` và thông tin hai workbook tham chiếu. [Hàm save](../../src/backend/api/main.py) ghi các bản chụp theo lần chạy.

## 5. Khi nguồn thay đổi

Đối chiếu nhãn với `HEADERS` và `OPTIONAL` trước khi đổi parser. Nếu đổi vị trí PDF, kiểm tra đồng thời `FIELDS`, lưới ảnh và giao diện sửa. Kiểm thử [Excel](../../tests/test_excel.py), [phân loại PDF](../../tests/test_pdf.py) và [bản nháp](../../tests/test_extraction_review.py). Phạm vi hiện tại chưa bao phủ ảnh rời, email, vận đơn, XLS cũ hay nhận diện đa ngôn ngữ đầy đủ theo phụ lục C.
