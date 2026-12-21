# 06. Thuật toán đối chiếu theo dòng đơn mua hàng

Mục 7.6, đề 02. Hệ thống tạo **một kết quả cho mỗi dòng Invoice**. `checks.line = MATCH` chỉ nói rằng đã chọn được dòng D365. Muốn kết luận cả dòng khớp, phải xem `status` sau tất cả phép kiểm tra. Quy tắc dưới đây áp dụng cho [dữ liệu đã ánh xạ](05-Mapping.md) từ Excel và PDF.

## 1. Khóa và luồng quyết định

- `(run_id, po, line_no)` định danh dòng mua hàng D365 trong một lần chạy. `(run_id, sheet_no, row_no)` định danh dòng Invoice. Số hàng Excel, STT và Line Number có vai trò khác nhau.
- Trong một lần chạy, `(po, item)` tìm danh sách ứng viên D365 và PL. Không gộp hai Line cùng mã. Cùng mã ở PO khác không phải ứng viên. `item` tra ECUS độc lập kể cả khi chưa tìm thấy PO.
- [indexes.py](../../src/backend/mapping/indexes.py) gom các nguồn D365 theo PO và Line. Với mỗi khóa chuẩn, nếu có nhiều giá trị khác nhau giữa các nguồn thì thêm tên khóa vào `conflicts`. Cùng Line giống nhau ở hai sheet vẫn là một ứng viên. Nếu mã khác nhau, cùng Line có thể xuất hiện dưới nhiều mã nhưng vẫn bị chặn chọn.

```mermaid
flowchart TD
  A["Một dòng Invoice"] --> B{"Đủ PO và mã hàng?"}
  B -->|Không| C["Line MISSING"]
  B -->|Có| D{"Số Line cùng PO và mã?"}
  D -->|0| E["Line NOT_FOUND"]
  D -->|Nhiều| F["Line REVIEW"]
  D -->|1| G{"Khóa Invoice lặp hoặc Line xung đột?"}
  G -->|Có| F
  G -->|Không| H["Chọn Line và so các trường D365"]
  E --> I{"PO tồn tại?"}
  I -->|Có| J["Tìm gợi ý, giữ NOT_FOUND"]
  I -->|Không| K["Tổng hợp các phép kiểm tra"]
  J --> K
  C --> K
  F --> K
  H --> K
  A --> L["Kiểm tra PO, PL, ECUS và phép nhân độc lập"]
  L --> K
  K --> M["Lưu trạng thái, chi tiết và bằng chứng"]
```

Sơ đồ mô tả phụ thuộc logic. [engine.py](../../src/backend/reconciliation/engine.py) thực thi tuần tự. Xem trước PDF chỉ trả một phần kết quả, chưa ghi lần chạy. [selection.py](../../src/backend/reconciliation/selection.py) minh họa chọn ứng viên trong kiểm thử riêng. `CANDIDATE` không phải trạng thái trả về của bộ đối chiếu chính.

## 2. Mã giả bám theo reconcile

```text
candidates, parts = references(d365, ecus)
invoices = index_rows(invoice, po, item)
packing  = index_rows(pl, po, item)
pos = tập PO trong candidates

với mỗi dòng a trong invoice:
    key = (a.po, a.item)
    d, p = danh sách theo key nếu đủ khóa, ngược lại là danh sách rỗng
    e = tra parts theo a.item nếu có mã
    kiểm tra po, line, packing, ecus theo bảng quyết định
    nếu khóa Invoice lặp: chuyển line hoặc packing đang MATCH sang REVIEW
    nếu d duy nhất có xung đột: chuyển line sang REVIEW
    nếu không có d, đủ khóa và PO tồn tại: tính gợi ý
    nếu e duy nhất: kiểm tra sự hiện diện của hs, customs, hq_unit
    kiểm tra phép nhân trên a
    nếu packing MATCH: kiểm tra công thức, đơn vị, lượng PL
    nếu line MATCH: chọn Line, kiểm tra MFG, đơn vị, tiền tệ, lượng, giá và tiền
    status = trạng thái đầu tiên theo PRIORITY có trong checks
    thêm kết quả và evidence, kể cả khi không chọn được Line

trả candidates, results và warnings
```

| Phép kiểm tra | Thiếu đầu vào | Đủ khóa nhưng 0 kết quả | 1 kết quả | Nhiều kết quả |
|---|---|---|---|---|
| `po` | MISSING | NOT_FOUND | MATCH | MATCH nếu PO có nhiều Line |
| `line` | MISSING | NOT_FOUND | MATCH nếu không lặp và không xung đột | REVIEW |
| `packing` | MISSING | NOT_FOUND | MATCH nếu khóa Invoice không lặp | REVIEW |
| `ecus` | MISSING | NOT_FOUND | MATCH | REVIEW kể cả khi các bản ghi trùng nội dung |

Khóa Invoice lặp chỉ hạ các kết quả tra cứu Line và PL vốn là MATCH. Nếu chưa có ứng viên, vẫn giữ NOT_FOUND. Khi không đủ điều kiện chạy một phép kiểm tra phụ, khóa đó có thể **vắng mặt** trong `checks`. Ví dụ không chọn được Line thì chưa có `checks.price`.

## 3. Điều kiện để so sánh

So chuỗi chuẩn hóa bằng phép bằng chính xác. So số bằng `Decimal`, độ chính xác ngữ cảnh đối chiếu 100 chữ số, không đặt dung sai hay tỷ giá. Chuỗi `"0"` là giá trị hợp lệ. Chuỗi rỗng là thiếu.

| Trường trong `checks` | Khi nào kiểm tra và cách đọc |
|---|---|
| `hs, customs, hq_unit` | Khi ECUS duy nhất, trường có giá trị là MATCH, trống là MISSING. Đây là kiểm tra hiện diện, chưa xác minh tính đúng pháp lý của HS. |
| `arithmetic` | So `qty × price` với `amount` của chính Invoice. Thiếu một trong ba thì MISSING. Không dùng kết quả nhân để ghi đè tiền nguồn. |
| `independent_pl` | Nếu PL ghép duy nhất có công thức chứa `!`, báo REVIEW ngay cả khi số bằng nhau. Đây là dấu hiệu tham chiếu, chưa phân tích đầy đủ nguồn công thức. |
| `pl_unit, pl_qty` | So đơn vị Invoice với PL. Chỉ so lượng khi đơn vị khớp hoặc đã quy đổi hợp lệ. Nếu chưa được phép so, lượng nhận trạng thái đơn vị. |
| `mfg` | So mã nhà sản xuất hai bên. Thiếu một bên là MISSING. Item Name và Manufacturer ID chỉ để tham khảo. |
| `unit, currency` | Đơn vị khác mà chưa quy đổi là REVIEW. Tiền tệ khác là MISMATCH. Thiếu bên nào thì trường đó MISSING. |
| `qty` | So lượng với D365 khi đơn vị đủ căn cứ. |
| `price` | Cần cả đơn vị và tiền tệ khớp. |
| `amount` | So thành tiền với Net Amount khi tiền tệ khớp, độc lập với đơn vị. |

Với ba phép so số D365, nếu điều kiện có MISSING thì trả MISSING. Nếu điều kiện khác MATCH nhưng không thiếu thì trả REVIEW. Chỉ khi qua hết điều kiện mới kiểm tra hai số có trống hoặc khác nhau hay không. Không so trực tiếp PL với D365. Hai bên đều so với Invoice.

**Ưu tiên trạng thái dòng**, từ cao xuống thấp, là `NOT_FOUND > MISMATCH > REVIEW > MISSING > MATCH`. Ví dụ nếu mã không thấy trong ECUS và phép nhân sai thì dòng hiện NOT_FOUND, nhưng `checks.arithmetic` vẫn là MISMATCH. `selected_line` vẫn có thể tồn tại. Xem `evidence` để giải thích từng kết luận.

## 4. Gợi ý mã và quy đổi đơn vị

**Gợi ý** chỉ chạy khi có PO tồn tại và mã Invoice khác rỗng nhưng không tìm thấy Line theo khóa. `suggest()` xét các mã không rỗng trong cùng PO, loại khóa đã xuất hiện trên Invoice và Line xung đột. Giữ ứng viên nếu `SequenceMatcher(autojunk=False)` đạt ít nhất 0,75 hoặc cả ba trị số lượng, giá, tiền bằng nhau. Xếp giảm dần theo độ giống đã làm tròn ba chữ số rồi theo số trị số trùng, cuối cùng tăng dần theo chuỗi Line. Trả tối đa ba gợi ý. Các số trùng ở đây chưa xác minh đơn vị. Không tự đổi mã. Nếu cả hai bản in đều rõ mà khác danh mục, cần kiểm tra lại dữ liệu tham chiếu.

**Quy đổi** trong [adjustments.py](../../src/backend/reconciliation/adjustments.py) dùng hai quy tắc riêng trên Invoice cho `packing` và `d365`. Một đơn vị Invoice bằng `k` đơn vị đích, với `k > 0`. Chỉ áp dụng khi đã chọn duy nhất bên đích, hai nhãn đều có và khác nhau, đúng cặp yêu cầu. `group=true` mở rộng tới mọi dòng đủ điều kiện có cùng cặp theo chiều đó trong bộ, có thể qua nhiều PO. `factor=null` gỡ quy tắc.

| Đại lượng | Cách tính | Ví dụ minh họa với 1 hộp bằng 10 chiếc |
|---|---|---|
| Lượng đích | Lượng nguồn nhân k | 2 hộp thành 20 chiếc |
| Giá đích D365 | Giá nguồn chia k | 50 mỗi hộp thành 5 mỗi chiếc |
| Thành tiền | Giữ nguyên | Cả hai bằng 100 cùng tiền tệ |

Để tránh so giá sau làm tròn, kiểm tra `giá Invoice = giá D365 × k`. Phép quy đổi tạo giá trị dẫn xuất trong `evidence.converted`. Quy tắc chỉ còn hiệu lực khi PO, mã, đơn vị nguồn và đích còn khớp. Quy đổi không xóa cảnh báo công thức PL hoặc thiếu MFG.

## 5. Sửa, chạy lại và kiểm chứng

[rerun()](../../src/backend/api/main.py) khóa bộ, chỉ nhận lần mới nhất, dựng lại bốn bảng từ bản chụp đã lưu. Người dùng có thể sửa PO, mã, đơn vị, lượng của Invoice và PL. Invoice còn cho phép sửa giá, tiền, tiền tệ và MFG. Không sửa trực tiếp D365/ECUS. Thay nguồn tham chiếu cần nhập phiên bản mới.

1. Áp dụng chỉnh sửa vào `data`, giữ `raw` và công thức. Khi đổi PO, mã hoặc đơn vị, lưu thay đổi trước rồi xác nhận hệ số trong yêu cầu sau.
2. Chạy lại toàn bộ. Nếu yêu cầu có quy đổi, xác định dòng đủ điều kiện trên kết quả vừa tính rồi chạy lại sau khi áp dụng.
3. Lưu lần mới và `manifest.revision` gồm `parent, actor, note, changes`. Xác nhận đã xem hoặc mở lại chỉ thêm `reviews`, không thay đổi `status` hay tự tính lại.

`warnings.unpaired_packing` đếm dòng PL có khóa không xuất hiện trên Invoice. `warnings.conflicting_lines` đếm số cặp PO và Line khác nhau có xung đột. Đây là cảnh báo cấp lần chạy.

| Tình huống | Kỳ vọng kiểm thử |
|---|---|
| Mã giống nhưng thuộc PO khác | Không ghép nhầm Line. Xem `test_other_po_not_candidate`. |
| Hai sheet có cùng PO và Line | Giữ nguồn, kiểm tra xung đột. Xem `test_same_key_two_sheets`. |
| Khóa bị dùng lại hoặc nhiều Line | Không chọn tùy ý. Xem `test_ambiguous_or_reused`. |
| Hai lượng bằng nhau, khác đơn vị | REVIEW cho lượng khi chưa xác minh. Xem `test_unknown_unit_and_currency`. |
| PL tham chiếu sheet khác | `test_dependent_pl` kiểm tra cảnh báo độc lập. [Kiểm thử giao diện về địa chỉ ô](../../tests/packingReferences.test.mjs) kiểm tra thứ tự cột, PL tách tệp và công thức phức tạp. |
| Chỉnh mã hoặc quy đổi | `test_edit_preserves_source_and_drops_factor` và `test_quantity_and_price_inverse`. |

Trong chi tiết dòng, **Kiểm tra nguồn dữ liệu PL · Cần xem** liệt kê từng trường theo thứ tự cột. Ví dụ minh họa, “Số lượng · PL AA8 lấy từ Invoice!Z7” nghĩa là ô AA8 của Packing List dùng số lượng ở ô Z7 trên sheet Invoice. Dù hai giá trị khớp, chúng có cùng nguồn. Hãy kiểm tra chứng từ đóng gói độc lập trước khi xác nhận. Khi công thức có phép tính hoặc nhiều ô, giao diện hiện nguyên công thức. Đây là công thức lúc nhập tệp, kể cả sau khi sửa giá trị và chạy lại.

Chạy kiểm thử địa chỉ ô từ thư mục gốc với Node.js 22.20 bằng `node --experimental-strip-types --test tests/packingReferences.test.mjs`.

Chạy từ gốc repo sau khi cài môi trường theo [README](../../README.md).

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_engine.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_adjustments.py -v
```

## 6. Chi phí xử lý

Khi số trường và chiều dài mã có giới hạn, lập chỉ mục tốn thời gian trung bình tuyến tính theo tổng số dòng nguồn. Tra một khóa trong bảng băm trung bình là O(1), chưa tính kích thước danh sách trả về. Mỗi dòng cần gợi ý hiện quét toàn bộ chỉ mục D365, tính độ giống cho mã đủ điều kiện và sắp xếp `m` gợi ý trong O(m log m) trước khi lấy ba. Không thể coi toàn bộ quy trình luôn tuyến tính. Khi nhiều dòng thiếu mã khớp, có thể bổ sung chỉ mục theo PO cho bước gợi ý. Đây là hướng tối ưu, chưa triển khai.
