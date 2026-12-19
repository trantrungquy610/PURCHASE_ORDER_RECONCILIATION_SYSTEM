# Đặc tả Excel v1

Đây là quy tắc nền khi chưa xác nhận hệ số. Xem [[Excel v2]] cho quy đổi, điều chỉnh dữ liệu và API chạy lại hiện hành.

[[Kien truc|ERD và kiến trúc]] · [[Doi chieu|Quy tắc nghiệp vụ]] · [[Graphify/reconcile()|Mã xử lý]]

## Hợp đồng dữ liệu

Một lần chạy nhận ba workbook XLSX có vai trò riêng. Không dùng tên file để nhận diện loại bảng. Mỗi sheet lấy bảng đầu tiên có đủ nhãn bắt buộc, bỏ vùng bổ sung, lưu số sheet, hàng tiêu đề, vị trí cột và trạng thái ẩn trong manifest. Sheet không nhận diện được ghi là unknown. Thiếu bảng bắt buộc hoặc gửi sai vai trò sẽ bị từ chối. Mẫu hiện tại dùng cột STT để phân biệt chi tiết với chân bảng. Chưa hỗ trợ nhiều bảng nối dọc trong cùng sheet.

| Nguồn | Nhãn chính → khóa chuẩn | Ý nghĩa |
|---|---|---|
| Invoice | PO No → po, Item Code → item, Description → description, Origin → origin, Unit → unit, Qty → qty, Unit Price → price, Amount → amount | Mỗi dòng tạo một kết quả. Currency lấy từ mã ba chữ cái giống nhau ở hai tiêu đề tiền |
| Packing List | PO No, Item Code, Description, Unit, Qty như trên. Net Weight → net, Gross Weight → gross, Package No → package | Giữ giá trị ở ô neo, không nhân tổng kiện hoặc khối lượng gộp theo số dòng |
| D365 | Purchase order → po, Line number → line, Item number → item, Quantity → qty, Unit → unit, Currency → currency, Unit price → price, Net amount → amount | MFG part number → mfg, Item name → name, Vendor name → vendor, Manufacturer ID → manufacturer |
| ECUS | Part number → item, AX UOM → ax, Mã HQ → customs, DVT (HQ) → hq_unit, HS Code → hs | Giữ factor, local_name, description, production, group, dvt2, license, notes khi có. Không suy diễn quy đổi |

Mỗi bản ghi nguồn gồm `sheet`, `row` tính từ 1, `raw` là giá trị cache chuyển sang chuỗi hoặc null, `formulas` là biểu thức ở cột được ánh xạ, `data` là giá trị chuẩn hóa. Không lưu file nhị phân trong DB. Giữ bản gốc bên ngoài và đối chiếu SHA-256 trong manifest. Không tính lại công thức hoặc mở liên kết ngoài. Cache có thể cũ. Mã lưu dạng text, bỏ khoảng trắng biên và viết hoa. Không khôi phục số 0 chỉ tồn tại ở định dạng hiển thị Excel. Tiền và lượng dùng Decimal, không áp dụng dung sai hoặc tỷ giá ngầm.

## Thuật toán và ca biên

1. Đọc cả hai lượt công thức và cache. Lập chỉ mục D365 theo PO + Line trong từng lần chạy. Dòng trùng khóa giữ mọi nguồn, khác bất kỳ trường được ánh xạ nào thì đánh dấu xung đột. Sau đó lập chỉ mục PO + Item trỏ tới danh sách Line. ECUS giữ mọi dòng theo Part Number.
2. Đối chiếu từng Invoice với PL và D365 theo PO + Item. Không dùng số hàng Excel làm Line Number. Nếu nhiều ứng viên, nhiều Invoice cùng khóa hoặc D365 xung đột, giữ danh sách để review và không chọn Line. PL ngoài Invoice ghi cảnh báo ở cấp lần chạy. Không tự cộng dồn hoặc phân bổ số lượng.
3. Kiểm tra PO, ứng viên, MFG độc lập, ECUS và sự hiện diện của HS, mã HQ, ĐVT HQ. MATCH ở trường danh mục nghĩa là có giá trị tại nguồn duy nhất. Không dùng mã HQ thay Item. Một mã không tìm thấy vẫn có thể có PO hợp lệ.
4. Kiểm tra Qty × Price so với Amount nguồn. So lượng Invoice với từng nguồn khi đơn vị tương ứng giống nhau. Khác đơn vị → REVIEW cho số lượng và đơn giá D365. So đơn giá cần cả tiền tệ và đơn vị. So thành tiền cần cùng tiền tệ. Thiếu giá trị đầu vào → MISSING. Có công thức PL tham chiếu sheet khác → REVIEW về tính độc lập, kể cả khi số liệu bằng nhau.
5. Tổng hợp theo thứ tự ưu tiên thiết kế **NOT_FOUND → MISMATCH → REVIEW → MISSING → MATCH**. Mỗi trường vẫn có kết quả riêng. Giao diện lọc theo trạng thái tổng. CONFIRM và REOPEN là sự kiện kiểm tra, không ghi đè kết quả máy.

## API thực thi

[OpenAPI JSON](openapi.json) · [Schema đang chạy](http://127.0.0.1:8135/openapi.json)

| Phương thức và đường dẫn | Đầu vào và phản hồi |
|---|---|
| POST /api/runs | multipart với label, documents (Invoice + PL), d365, ecus. Có thể thêm job_id và giữ nguyên label để lập phiên bản. 201 trả id, job_id, count |
| GET /api/runs | Danh sách id, job_id, label, created_at mới nhất trước |
| GET /api/runs/{run} | Phiên bản quy tắc, manifest, warnings và rows. Mỗi dòng trả sheet_no, row_no, selected_po, selected_line, status, checks, evidence và history |
| POST /api/runs/{run}/rows/{sheet}/{row}/reviews | JSON gồm note (1–500), decision (CONFIRM hoặc REOPEN). 201 trả id sự kiện |

Các trường hợp lỗi gồm 403 khi sai host hoặc origin, 404 khi thiếu bản ghi, 413 nếu tệp vượt 16 MB, 422 nếu không nhận diện được workbook hoặc dữ liệu không hợp lệ, 503 khi lỗi PostgreSQL. Mỗi lần POST thành công tạo bản ghi mới. Không tự động thử lại nếu chưa kiểm tra danh sách. Giao diện chỉ phục vụ một người dùng trên máy cục bộ, actor lấy từ phiên đăng nhập theo [[Quan ly bo]].

## Kịch bản nghiệm thu

- Chọn bộ Excel trong danh sách. Đếm số PO, đối chiếu số dòng nguồn với số kết quả. Lọc Không tìm thấy để phân biệt thiếu PO với thiếu mã ở PO đã có.
- Xem một dòng Cần xem. Kiểm tra đơn vị từng nguồn, MFG, công thức PL và các sheet D365 trong phần chi tiết. Không kết luận khớp từ số tiền đơn lẻ.
- Ghi lý do, xác nhận, tải lại, mở lại. Kiểm tra hai sự kiện và trạng thái máy không đổi.
- Nhập lại với tùy chọn thêm phiên bản, kiểm tra lần chạy cũ còn nguyên. Chỉ dùng bản dữ liệu đã được phép. Xem [[Khao sat du lieu]] trên máy nội bộ cho mốc đối chiếu.
