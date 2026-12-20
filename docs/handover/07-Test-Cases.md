# 7. Test Cases cho SPOX

Ngày 20/12/2026 · Mã nguồn kiểm thử `4eb02b4` · Windows, Docker Compose, PostgreSQL, Chrome

**65 PASS, 0 FAIL, 1 NOT RUN trong 66 ca.** Ca còn lại là TC-OCR-009. Người đọc cần kiểm tra từng mã trên ảnh gốc trước khi công bố độ chính xác OCR. Kết quả tra thấy mã trong D365 hay ECUS không chứng minh OCR đọc đúng.

| Phạm vi | PASS | FAIL | NOT RUN | Bằng chứng và giới hạn |
|---|---:|---:|---:|---|
| Unit test | 46 | 0 | 0 | Mỗi ca liên kết tới một phương thức trong [tests](../../tests/). Tất cả điều kiện kiểm tra trong phương thức đều đạt. |
| Bộ chứng từ và PostgreSQL | 7 | 0 | 0 | [integration_jobs.py](../../tests/integration_jobs.py) kiểm tra nhiều bước trong một giao dịch. |
| Excel 265215 và PDF 265205 | 8 | 0 | 0 | [integration_sources.py](../../tests/integration_sources.py) gọi [integration_pdf.py](../../tests/integration_pdf.py) với ID nháp mới. Hai nhánh ghi nhãn và chạy lại đều đã chạy. |
| Khởi tạo và giao diện | 4 | 0 | 0 | Chrome tự động trên môi trường riêng. Đã dùng bản build mới và image web có sẵn, chưa thử cài toàn bộ trên máy mới. |
| Chấm mã trên ảnh | 0 | 0 | 1 | Chưa có lần đọc độc lập trong đợt này. |

Mỗi mã TC được tính một lần. AT01–AT11 liên kết tới các nhóm trong [biên bản nghiệm thu](../Nghiem%20thu.md). Một nhóm có thể mới đạt một phần. Ưu tiên Cao hoặc Vừa là đề xuất khi chạy lại. PASS nghĩa là kết quả đúng kỳ vọng, kể cả khi ứng dụng phải báo REVIEW, MISMATCH hoặc trả lỗi. FAIL nghĩa là đã chạy và sai kỳ vọng. NOT RUN nghĩa là chưa thực hiện đủ bước để kết luận.

## Cách chạy lại

Từ thư mục gốc, chuẩn bị môi trường Python, Node và dịch vụ theo [README](../../README.md). Dùng cơ sở dữ liệu kiểm thử. Giữ nguyên các tệp gốc, bật kiểm tra assert của Python. Các bài tích hợp gọi trực tiếp hàm xử lý với PostgreSQL và hoàn tác dữ liệu. Số thứ tự ID có thể bị ngắt quãng. Các bước trên web lưu dữ liệu nên cần môi trường riêng.

### 1. Kiểm thử tự động và build

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd run build
```

Đợt này build thành công. Vite cảnh báo thư mục đầu ra nằm ngoài thư mục gốc frontend nên không tự dọn tệp cũ.

### 2. Vòng đời bộ và thùng rác

Chạy khi web và db đã sẵn sàng và dùng đúng phiên bản mã nguồn.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding utf8 tests/integration_jobs.py | docker compose exec -T web python -
```

### 3. Nguồn thật và kiểm tra chạy lại

Lệnh sau dành cho cấu trúc thư mục của đợt bàn giao. Chỉ gắn năm tệp cần thiết ở chế độ đọc. Nếu số tệp thay đổi, kiểm tra lại vai trò từng tệp trước khi chạy. Không đưa workbook theo dõi kiểm thử vào đối chiếu.

```powershell
$ErrorActionPreference = 'Stop'
$root = Resolve-Path 'assignment/original'
$pdf = @(Get-ChildItem "$root/265205/*.pdf" -File | Sort-Object Name)
$docs = @(Get-ChildItem "$root/265215/*.xlsx" -File)
$d365 = @(Get-ChildItem "$root/POD*.xlsx" -File)
$ecus = @(Get-ChildItem "$root/Ecus*.xlsx" -File)
if ($pdf.Count -ne 2 -or $docs.Count -ne 1 -or $d365.Count -ne 1 -or $ecus.Count -ne 1) {
    throw 'Kiểm tra lại số tệp đầu vào'
}
docker compose run --rm -T --no-deps -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 `
  -v "${PWD}/tests:/qa:ro" -v "${PWD}/src/backend:/app/src/backend:ro" `
  -v "$($docs[0].FullName):/inputs/documents.xlsx:ro" `
  -v "$($d365[0].FullName):/inputs/d365.xlsx:ro" -v "$($ecus[0].FullName):/inputs/ecus.xlsx:ro" `
  -v "$($pdf[0].FullName):/inputs/first.pdf:ro" -v "$($pdf[1].FullName):/inputs/second.pdf:ro" `
  web python -u /qa/integration_sources.py
```

Kiểm tra mã thoát và từng nhánh trong log. Nếu có `Label branch: NOT RUN` hoặc `NOT RUN: no eligible suggestion for rerun`, ghi NOT RUN tương ứng cho TC-OCR-008 hoặc TC-EDIT-004. Kiểm tra thông báo `PASS: temporary jobs rolled back` ở cuối. Việc thử thay mã trong giao dịch chỉ kiểm tra cơ chế tạo phiên bản. Muốn sửa thật phải đối chiếu ảnh, PO và chứng từ độc lập.

### 4. Kiểm tra trên web và đọc ảnh

1. Tạo môi trường Compose riêng với DB trống theo [hướng dẫn database](03-Database.md). Chạy lại migration 002–005, đăng nhập và kiểm tra TC-DASH-003 trước khi tạo bộ.
2. Tạo bộ riêng cho từng nguồn. Với Excel 265215, tải Invoice và PL trong cùng workbook cùng hai bảng D365 và ECUS. Thực hiện TC-EXCEL-005.
3. Với PDF 265205, tải hai PDF, chạy OCR cục bộ rồi thực hiện TC-PDF-007 và TC-REVIEW-007. Đợt này dừng ở xem trước trên web. Bước xác nhận và chạy lại được kiểm tra trong giao dịch ở phần 3.
4. Để hoàn tất TC-OCR-009, thực hiện [quy trình gán nhãn](../PDF%20OCR.md). Đọc từng ô trước khi xem gợi ý, ghi nhận ô không đọc được, báo số ô xác minh trên tổng số ô. Tính tỷ lệ đúng toàn mã và tỷ lệ lỗi ký tự (CER) trên các ô đã xác minh, tách Invoice và PL.

## Kiểm thử bổ sung sau đợt bàn giao

TC-TRASH-003 nằm ngoài thống kê 66 ca phía trên. Chạy lại bước 2 với web đã cập nhật, sau đó dùng một bộ thử trên DB riêng để kiểm tra giao diện.

| Mã ca | Thao tác | Kỳ vọng | Kết quả |
|---|---|---|---|
| TC-TRASH-003 | Đưa bộ vào thùng rác. Hủy, nhập sai mã, thử xóa bộ đang hoạt động và gửi thời điểm xóa cũ. Sau đó xác nhận đúng mã và thời điểm. | Hủy giữ bộ, yêu cầu sai trả 409. Xóa đúng loại bỏ cả OCR và lịch sử. Khôi phục trả 404. Có thể tạo lại mã. Bộ khác vẫn khôi phục được. | PASS trên PostgreSQL tạm và Chrome. [Kiểm thử tích hợp](../../tests/integration_jobs.py) kiểm tra dữ liệu và các lỗi API. |

## Danh sách ca kiểm thử

Bản Excel riêng sử dụng chín cột của sheet Test Full Flow. Tra theo mã TC trong Test Script #, lọc Results và xem Notes để tìm bằng chứng. Tested By ghi công cụ thực thi. Khi chạy lại, ghi ngày, người kiểm tra và kết quả mới. Nếu FAIL, ghi bước lỗi, kỳ vọng và thực tế đã ẩn định danh. Không đưa chứng từ, ảnh hoặc bản xuất Excel vào Git.

### Đăng nhập và phiên

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-AUTH-001 | AT01 · Cao | **Đăng nhập và hết phiên** · Phiên trống, mật khẩu thử | Đăng nhập, dùng cookie, dịch đồng hồ rồi đăng xuất | Chỉ phiên còn hạn được truy cập. Sau đăng xuất bị từ chối. | **PASS** · [test_lifecycle](../../tests/test_auth.py) |

### Bộ chứng từ

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-JOB-001 | AT02 · Vừa | **Chuẩn hóa PO khai báo** · PO có số 0 đầu, khoảng trắng, trùng mã | Tạo model Job rồi thử tên toàn khoảng trắng | Giữ số 0, viết hoa, bỏ trùng và chặn tên rỗng. | **PASS** · [test_po_strings](../../tests/test_jobs.py) |
| TC-JOB-002 | AT02 · Cao | **Vòng đời bộ** · Bộ thử có rollback | Tạo bộ, thử tên trùng khác hoa thường, cập nhật PO | DRAFT, trùng trả 409, lưu danh sách chuẩn | **PASS** · Bộ thử · Đúng cả ba kiểm tra. |

### Dashboard

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-DASH-001 | AT02 · Vừa | **Tổng hợp Dashboard** · Bộ nháp, đang xem và đã xong | Gọi dashboard với danh sách trên rồi danh sách rỗng | Đếm đúng bộ, dòng, trạng thái và trả 0 khi trống. | **PASS** · [test_latest_summary](../../tests/test_jobs.py) |
| TC-DASH-002 | AT02 · Cao | **Không đếm lịch sử hai lần** · Bộ thử có rollback | Xem tổng sau mỗi lần nhập cùng bộ | Tổng dòng chỉ tăng bằng một lần nhập | **PASS** · Bộ thử · Tăng một dòng ở cả hai lần, trở về ban đầu sau rollback. |
| TC-DASH-003 | AT11 · Cao | **Khởi tạo cơ sở dữ liệu trống** · DB trống | Build giao diện, tạo PostgreSQL tạm, chạy lại 002–005, đăng nhập | Các migration hoàn tất và Tổng quan không có bộ | **PASS** · Chrome · Bốn lần COMMIT, bảng jobs trống, mở được Tổng quan và danh sách rỗng. |

### Đọc Excel

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-EXCEL-001 | AT03 · Vừa | **Nhận diện cột theo tên** · Một sheet thiếu nhãn, hai bảng đảo cột | Đọc D365, đối chiếu dữ liệu và vị trí cột | Sheet thiếu nhãn là unknown. Hai bảng cùng giá trị, giữ số 0 và mã MFG. | **PASS** · [test_reordered_reference_columns_and_incomplete_sheet](../../tests/test_excel.py) |
| TC-EXCEL-002 | AT03 · Vừa | **Đầu bảng và chân trang** · Tiêu đề sau lời dẫn, công thức thiếu cache | Đọc Invoice rồi thử nhập sai vai trò | Bỏ chân trang, giữ dòng thiếu mã và công thức. Cache rỗng, sai vai trò bị từ chối. | **PASS** · [test_header_and_footer](../../tests/test_excel.py) |
| TC-EXCEL-003 | AT02 · Cao | **Nhập chung và tách PL** · Bộ thử có rollback | Nhập lần lượt cùng workbook và tách riêng | Hai lần có cùng trạng thái và PL ở sheet logic thứ hai | **PASS** · Bộ thử · Cả hai MISMATCH, đúng vị trí PL. |
| TC-EXCEL-004 | AT09 · Cao | **Đối chiếu nhiều PO trên nguồn gốc** · Excel gốc | Nhập Excel và so từng Line đã chọn với nguồn | Mỗi kết quả có tọa độ riêng. PO và Item của Line trùng Invoice | **PASS** · Nguồn thật · Có nhiều PO, không chọn dòng xung đột hay khác khóa. |
| TC-EXCEL-005 | AT09 · Cao | **Tra cứu trên trình duyệt** · Excel gốc | Nhập XLSX, mở Mapping, tra PO, mở dòng ghép rồi lọc Không tìm thấy | Có công thức Invoice và PL. Dòng thiếu D365 có ECUS và gợi ý | **PASS** · Chrome · Đã mở nguồn trên web, thấy công thức và đủ bằng chứng ở dòng lọc. |

### Phân loại và trích xuất PDF

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-PDF-001 | AT06 · Vừa | **Phân loại theo nội dung** · Tín hiệu đủ, thiếu hoặc mâu thuẫn | Gọi classify cho từng nhóm | Nhận Invoice và PL khi rõ. Thiếu hoặc mâu thuẫn trả unknown. | **PASS** · [test_content_not_filename](../../tests/test_pdf.py) |
| TC-PDF-002 | AT06 · Vừa | **Chuẩn hóa số OCR** · Dấu phân cách khác nhau và chữ xen số | Chuẩn hóa giá và mã hàng | Chấp nhận mẫu hợp lệ, loại số mơ hồ, giữ số 0 đầu của mã. | **PASS** · [test_numeric_formats_and_invalid_ocr](../../tests/test_pdf.py) |
| TC-PDF-003 | AT06 · Vừa | **Đọc đầu trang** · Nhãn người mua và giá trị cùng hàng, tiêu đề tiền | Đọc phần đầu trang theo vị trí các từ | Nhận đúng người mua và tiền tệ. | **PASS** · [test_header_same_baseline](../../tests/test_pdf.py) |
| TC-PDF-004 | AT06 · Vừa | **Trọng lượng và tổng** · Tổng trọng lượng cả bì và số có nhiều dấu chấm | Đọc packing_totals và chuẩn hóa total | Đọc đúng trọng lượng và phần thập phân của tổng. | **PASS** · [test_group_totals](../../tests/test_pdf.py) |
| TC-PDF-005 | AT06 · Vừa | **Sai định dạng** · Nội dung không phải PDF | Gọi read_document | Từ chối bằng ValueError. | **PASS** · [test_reject_other_formats](../../tests/test_pdf.py) |
| TC-PDF-006 | AT08 · Cao | **Quét mới cả hai PDF** · PDF gốc | Chạy OCR cục bộ, tải ảnh từng trang logic | Nhận đủ hai loại, từng trang có tín hiệu, hàng và JPEG | **PASS** · Nguồn thật · Đủ hai loại, đọc được ảnh từng trang. |
| TC-PDF-007 | AT10 · Cao | **Đi tới cảnh báo OCR** · PDF gốc | Tải hai PDF, chọn Cảnh báo tiếp theo | Tải được ảnh gốc và vùng phóng to | **PASS** · Chrome · Trình duyệt hiển thị ảnh có kích thước dương và vùng kiểm tra. |

### Nhận dạng và đánh giá OCR

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-OCR-001 | AT06 · Vừa | **Dấu rời khỏi dòng** · Ảnh thử có nét rời sát chữ | Tách dải chữ và đếm điểm đen | Giữ nét rời ở dòng đầu, không lấy chữ dòng kế. | **PASS** · [test_detached_stroke_without_next_line](../../tests/test_marks.py) |
| TC-OCR-002 | AT06 · Vừa | **Bảo toàn ký tự** · Mã có dấu gạch và số 0 đầu | So lần cắt rộng và lần gốc | Chỉ phục hồi dấu được phép, giữ ký tự và số 0 đầu. | **PASS** · [test_preserve_identifiers](../../tests/test_marks.py) |
| TC-OCR-003 | AT06 · Vừa | **Tinh chỉnh có bằng chứng** · PO có lượt đọc lặp, tiền có hai kênh ảnh nhất quán | Tinh chỉnh dòng hóa đơn | Có giá trị tinh chỉnh và giữ chữ gốc của thành tiền. | **PASS** · [test_evidence](../../tests/test_invoice_ocr.py) |
| TC-OCR-004 | AT06 · Vừa | **Thiếu bằng chứng** · PO thiếu hỗ trợ, một kênh trống hoặc phép nhân khác | Thử tinh chỉnh từng tình huống | Không tự điền PO hoặc tiền thiếu căn cứ. | **PASS** · [test_no_backfill](../../tests/test_invoice_ocr.py) |
| TC-OCR-005 | AT07 · Vừa | **Danh mục không phải nhãn** · Có mã trong danh mục nhưng chưa xác minh ảnh | Lập báo cáo chưa có nhãn | Có số lượt tìm thấy, không công bố CER hay tỷ lệ đúng. | **PASS** · [test_catalog_does_not_supply_labels](../../tests/test_evaluate_ocr.py) |
| TC-OCR-006 | AT07 · Vừa | **Đo lỗi ký tự** · Nhãn một phần rồi đầy đủ | Tính tỷ lệ đúng, CER và số mã giảm chất lượng | Chỉ tính trên ô xác minh, nhận đúng lỗi thêm, xóa và thay ký tự. | **PASS** · [test_partial_and_full](../../tests/test_evaluate_ocr.py) |
| TC-OCR-007 | AT07 · Vừa | **Nhãn không hợp lệ** · Thiếu dòng, trùng, sai nguồn hoặc sai kiểu | Kiểm tra tập nhãn | Từ chối từng tập lỗi bằng ValueError. | **PASS** · [test_reject_ambiguous_or_invalid](../../tests/test_evaluate_ocr.py) |
| TC-OCR-008 | AT08 · Cao | **Ghi và rút nhãn** · Nháp OCR tạm | Gán nhãn thử cho ô chưa chấm, ghi lại với phiên bản cũ rồi rút | Số nhãn tăng, nháp giữ nguyên, 409 khi cũ, điểm trở về ban đầu | **PASS** · PDF · Nhánh nhãn đã chạy. Kiểm tra phiên bản và khôi phục điểm đạt. |
| TC-OCR-009 | AT10 · Cao | **Đánh giá độ chính xác trên ảnh thật** · Ảnh và nhãn chuẩn | Ẩn dự đoán, đọc độc lập từng mã, bỏ qua ô mờ, chấm nhãn đã xác minh | Báo độ phủ, tỷ lệ đúng toàn mã và CER theo loại trang | **NOT RUN** · Đọc ảnh · Chưa có lượt chấm độc lập trong đợt này. |

### Mapping D365 và ECUS

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-MAP-001 | AT03 · Cao | **D365 xuất hiện ở hai sheet** · Hai nguồn cùng PO và Line | Nhân đôi nguồn rồi sửa lượng ở một nguồn | Ban đầu MATCH. Khi xung đột thì REVIEW và không chọn Line. | **PASS** · [test_same_key_two_sheets](../../tests/test_engine.py) |
| TC-MAP-002 | AT04 · Cao | **Mã ECUS trùng hoặc thiếu** · Một mã có hai nguồn rồi không còn nguồn | Chạy đối chiếu ở từng trạng thái | Trùng cho REVIEW, không thấy cho NOT_FOUND. | **PASS** · [test_master_missing_or_ambiguous](../../tests/test_engine.py) |
| TC-MAP-003 | AT04 · Cao | **Thiếu mã nhà sản xuất** · Invoice có Item, thiếu MFG | Đọc checks.mfg sau đối chiếu | MFG là MISSING dù Item tồn tại. | **PASS** · [test_no_implicit_mfg](../../tests/test_engine.py) |
| TC-MAP-004 | AT02 · Cao | **Tra toàn bộ PO** · Bộ thử có rollback | Tra PO viết thường có khoảng trắng rồi tra PO vắng | Trả cả Line chưa ghép. PO vắng trả mảng rỗng | **PASS** · Bộ thử · Thấy một Line đã ghép và một chưa ghép, PO vắng trả rỗng. |

### Đối chiếu PO và Line

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-MATCH-001 | AT03 · Cao | **Phạm vi PO** · Cùng mã thuộc hai PO | Gọi select_candidate với PO thứ hai | Chỉ trả CANDIDATE thuộc đúng PO. | **PASS** · [test_scope_to_po](../../tests/test_selection.py) |
| TC-MATCH-002 | AT03 · Cao | **Nhiều Line cùng Item** · Hai Line trong một PO | Gọi select_candidate | Trả REVIEW và không chọn Line. | **PASS** · [test_ambiguous_item](../../tests/test_selection.py) |
| TC-MATCH-003 | AT03 · Cao | **PO không tồn tại** · Mã chỉ có ở PO khác | Tra PO vắng trong danh sách | Trả NOT_FOUND và không chọn Line. | **PASS** · [test_unknown_po](../../tests/test_selection.py) |
| TC-MATCH-004 | AT03 · Cao | **Khóa thiếu** · Thiếu PO hoặc Line | Thử từng trường hợp trên hàm chọn độc lập | Trả MISSING và không có ứng viên. | **PASS** · [test_missing_fields](../../tests/test_selection.py) |
| TC-MATCH-005 | AT04 · Cao | **So số thập phân** · Đơn giá thập phân và thành tiền đủ | Chạy reconcile trên bốn bảng khớp | Dòng MATCH và số Line giữ số 0 đầu. | **PASS** · [test_exact_decimal_and_line](../../tests/test_engine.py) |
| TC-MATCH-006 | AT03 · Cao | **Dùng lại khóa hoặc nhiều Line** · Invoice lặp khóa, sau đó hai Line cùng mã | Kiểm tra lựa chọn dòng của từng lần | Không tái sử dụng Line. Nhiều Line báo REVIEW. | **PASS** · [test_ambiguous_or_reused](../../tests/test_engine.py) |
| TC-MATCH-007 | AT03 · Cao | **Không lấy mã từ PO khác** · PO trên D365 khác Invoice | Đọc checks.po | PO là NOT_FOUND. | **PASS** · [test_other_po_not_candidate](../../tests/test_engine.py) |
| TC-MATCH-008 | AT04 · Cao | **PL phụ thuộc hóa đơn** · Công thức lượng PL tham chiếu sheet khác | Đọc independent_pl | Báo REVIEW dù trị số bằng nhau. | **PASS** · [test_dependent_pl](../../tests/test_engine.py) |
| TC-MATCH-009 | AT04 · Cao | **Sai lượng cùng đơn vị** · PL khác lượng Invoice | So sánh khi cùng đơn vị | Dòng MISMATCH. | **PASS** · [test_quantity_difference](../../tests/test_engine.py) |
| TC-MATCH-010 | AT03 · Cao | **Một hóa đơn có hai PO cùng mã** · Hai Line khác PO, D365 đảo thứ tự | Đối chiếu rồi so Line và PO của PL theo từng dòng | Cả hai MATCH, chọn đúng Line và PL trong từng PO. | **PASS** · [test_same_item_in_two_orders](../../tests/test_engine.py) |
| TC-MATCH-011 | AT04 · Cao | **Hai ứng viên PL** · Hai dòng PL cùng khóa và một Line D365 | Xem danh sách PL và Line đã chọn | Giữ hai PL, chưa so lượng PL. Dòng REVIEW nhưng giữ Line D365. | **PASS** · [test_ambiguous_packing_keeps_purchase_line](../../tests/test_engine.py) |
| TC-MATCH-012 | AT04 · Cao | **Nhiều cảnh báo trên một dòng** · Thiếu ECUS, sai phép nhân, lệch đơn vị PL và thiếu MFG | Đọc status cùng bốn checks | Ưu tiên NOT_FOUND và giữ MISMATCH, REVIEW, MISSING ở trường liên quan. | **PASS** · [test_status_priority_preserves_checks](../../tests/test_engine.py) |
| TC-MATCH-013 | AT09 · Cao | **Ngoại lệ Excel thực tế** · Excel gốc | Duyệt checks của dòng và trạng thái chọn Line | Có cảnh báo đơn vị, PL tham chiếu và mã có ECUS nhưng thiếu Line | **PASS** · Nguồn thật · Phát hiện cả ba tình huống. Dòng thiếu Line không tự ghép. |
| TC-MATCH-014 | AT08 · Cao | **Xem trước và xác nhận PDF** · Nháp OCR tạm | Gửi cùng revision và hai bảng tham chiếu cho hai bước | Xem trước chưa có run. Xác nhận lưu đủ dòng và checks như bản xem trước | **PASS** · PDF · Khớp summary, từng checks, số dòng và liên kết tới run. |

### Đơn vị và quy đổi

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-UOM-001 | AT04 · Cao | **Khác đơn vị và thiếu tiền tệ** · D365 khác đơn vị, trống tiền tệ | Đọc trạng thái lượng và thành tiền | Lượng REVIEW, thành tiền MISSING. | **PASS** · [test_unknown_unit_and_currency](../../tests/test_engine.py) |
| TC-UOM-002 | AT05 · Cao | **Quy đổi hai chiều lượng và giá** · Hộp và đơn vị lẻ | Áp hệ số đúng, đổi sang hệ số khác rồi gỡ | Đúng thì MATCH và giữ gốc. Sai giá báo MISMATCH. Gỡ trả REVIEW. | **PASS** · [test_quantity_and_price_inverse](../../tests/test_adjustments.py) |
| TC-UOM-003 | AT05 · Cao | **Quy đổi PL độc lập** · PL và D365 đều khác đơn vị Invoice | Chỉ xác nhận hệ số phía PL | Lượng PL khớp, đơn vị D365 vẫn REVIEW. | **PASS** · [test_packing_uses_own_rule](../../tests/test_adjustments.py) |
| TC-UOM-004 | AT05 · Cao | **Hệ số không hợp lệ** · Số âm, 0, rỗng, không hữu hạn, quá độ chính xác hoặc sai đơn vị đích | Thử áp từng quy tắc | Từng yêu cầu bị từ chối với ValueError. | **PASS** · [test_reject_bad_conversion](../../tests/test_adjustments.py) |
| TC-UOM-005 | AT05 · Cao | **Phạm vi áp dụng nhóm** · Nhiều PO với hai cặp đơn vị | Áp một dòng rồi áp nhóm | Chỉ dòng cùng cặp được áp dụng. Cặp khác còn REVIEW. | **PASS** · [test_group_only_same_pair](../../tests/test_adjustments.py) |

### Chỉnh sửa và chạy lại

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-EDIT-001 | AT05 · Cao | **Gợi ý không tự sửa** · Mã khác nhưng cùng PO và cùng trị số | Kiểm tra gợi ý rồi chuyển ứng viên sang PO khác | Ban đầu NOT_FOUND, có gợi ý, chưa chọn. Khác PO thì mất gợi ý. | **PASS** · [test_no_silent_item_replacement](../../tests/test_adjustments.py) |
| TC-EDIT-002 | AT05 · Cao | **Đổi mã sau quy đổi** · Dòng đã có hệ số | Sửa mã Invoice và đối chiếu lại | Ghi trước và sau, giữ mã gốc, bỏ hệ số cũ, tra lại PL và ECUS. | **PASS** · [test_edit_preserves_source_and_drops_factor](../../tests/test_adjustments.py) |
| TC-EDIT-003 | AT05 · Cao | **Chặn sửa sai phạm vi** · Sửa HS, sửa D365 hoặc giá âm | Gửi từng thay đổi vào edit_rows | Cả ba thay đổi bị từ chối. | **PASS** · [test_no_master_edits](../../tests/test_adjustments.py) |
| TC-EDIT-004 | AT08 · Cao | **Chạy lại sau sửa thử mã** · Nháp OCR tạm | Chọn dòng thiếu Line có một gợi ý và PL duy nhất, sửa hai phía rồi gọi lại trên cha | Lưu đúng liên kết cha, giữ OCR và kết quả cũ, chặn chạy lại cha | **PASS** · PDF · Đã chạy nhánh thử. Giữ dữ liệu gốc, phiên bản cũ trả 409. |

### Kiểm tra và xác nhận

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-REVIEW-001 | AT07 · Cao | **Sửa mã OCR** · Nháp có mã Invoice khác PL | Sửa mã, lấy chênh lệch và chuẩn bị đối chiếu | Giữ mã gốc và điểm OCR, ghi đúng ô đã sửa, PL khớp. | **PASS** · [test_trace_and_correct](../../tests/test_extraction_review.py) |
| TC-REVIEW-002 | AT07 · Cao | **Thiếu loại trang** · Trang unknown hoặc thiếu PL | Đổi loại và thử chuẩn bị dữ liệu | Có lịch sử đổi loại. Chặn khi chưa đủ hai loại bảng. | **PASS** · [test_classification_required](../../tests/test_extraction_review.py) |
| TC-REVIEW-003 | AT07 · Cao | **Mất trang hoặc hàng** · Bản sửa bớt một trang hoặc xóa dòng | So cấu trúc với nháp ban đầu | Từ chối cả hai thay đổi. | **PASS** · [test_no_silent_row_loss](../../tests/test_extraction_review.py) |
| TC-REVIEW-004 | AT07 · Cao | **Số OCR sai định dạng** · Ô lượng chứa chữ | Chuẩn bị dữ liệu từ nháp | Báo ValueError tại bước kiểm tra số. | **PASS** · [test_reject_bad_number](../../tests/test_extraction_review.py) |
| TC-REVIEW-005 | AT02 · Cao | **Xác nhận rồi mở lại** · Bộ thử có rollback | Gửi CONFIRM và REOPEN trên dòng sai | Bộ chuyển DONE rồi REVIEW | **PASS** · Bộ thử · Đúng chuyển trạng thái ở cả hai kiểu nhập. |
| TC-REVIEW-006 | AT08 · Cao | **Xung đột phiên bản OCR** · Nháp OCR tạm | Sửa mô tả rồi gửi lại cùng revision cũ | Tăng revision một lần và giữ nguyên OCR gốc | **PASS** · PDF · Bản sửa hợp lệ lưu được, lần gửi cũ trả 409. |
| TC-REVIEW-007 | AT10 · Cao | **Quay về dòng từ bản xem trước** · PDF gốc | Chọn D365 và ECUS, xem trước, chọn Line D365 rồi mở ngoại lệ | Dòng OCR đang chọn trùng dòng ngoại lệ và chưa tạo run | **PASS** · Chrome · Đúng số dòng, run_id vẫn rỗng. |

### Thùng rác và khôi phục

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-TRASH-001 | AT02 · Cao | **Xóa và phục hồi nháp** · Bộ thử có rollback | Thử xóa bản đã xác nhận, nháp cũ, rồi xóa và khôi phục nháp hợp lệ | Chặn hai yêu cầu sai, ẩn ảnh khi xóa, phục hồi đủ | **PASS** · Bộ thử · 409, 409, ảnh 404 khi ẩn. Sau phục hồi khớp ảnh, nhãn và nháp. |
| TC-TRASH-002 | AT02 · Cao | **Xóa và phục hồi bộ** · Bộ thử có rollback | Ẩn bộ, thử truy cập, phục hồi bộ rồi nháp | Chặn truy cập, không phục hồi nháp riêng cùng bộ | **PASS** · Bộ thử · Run ẩn trả 404. Khôi phục cha trước, giữ kết quả cũ và đủ bốn sự kiện. |

### API và giao dịch

| Mã ca | Nghiệm thu và ưu tiên | Kịch bản và đầu vào | Thao tác | Kỳ vọng | Kết quả và bằng chứng |
|---|---|---|---|---|---|
| TC-API-001 | AT01 · Vừa | **Kiểm tra hợp đồng** · OpenAPI trong Git | So paths và components với app.openapi() | Cả hai phần khớp. | **PASS** · [test_published_contract](../../tests/test_openapi.py) |
| TC-API-002 | AT01 · Vừa | **Quyền truy cập** · Thiếu cookie hoặc Origin khác | Gọi API bộ, tra cứu, OCR, thùng rác và gửi Origin khác | Thiếu phiên trả 401. Origin khác trả 403. | **PASS** · [test_private_endpoints_require_session](../../tests/test_openapi.py) |
| TC-API-003 | AT08 · Cao | **Hoàn tác tích hợp** · Hai bộ tạm | Thoát giao dịch lồng và giao dịch ngoài, truy vấn lại hai ID tạm | Nháp trở về revision trước xác nhận. Không còn bộ thử | **PASS** · Nguồn thật · Cả hai điều kiện đạt sau rollback. |
