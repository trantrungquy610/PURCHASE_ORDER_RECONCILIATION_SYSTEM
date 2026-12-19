# Excel v2 · Điều chỉnh và chạy lại

[[Kien truc|Kiến trúc]] · [[Excel v1|Mapping và các quy tắc nền]] · [[Graphify/reconcile()|Mã nguồn]]

## Thử trên web

1. Mở [SPOX](http://127.0.0.1:8135), chọn phiên bản mới nhất của bộ. Xem lại lần cũ bằng bộ chọn phiên bản.
2. Lọc **Không tìm thấy**. Trong chi tiết, kiểm tra riêng PO, dòng D365 và ECUS. Nếu PO tồn tại nhưng mã không khớp, xem đề xuất trong **Điều chỉnh và chạy lại**. Xem kỹ cảnh báo ECUS trước khi chọn **Điền thử vào Invoice**.
3. Nếu có chứng từ xác minh, sửa trường trên Invoice hoặc chọn đúng dòng PL bằng sheet và hàng. PL có thể lấy dữ liệu từ Invoice nhưng chỉ được sửa khi người dùng chủ động nhập hoặc bấm điền mã. Không ghi đè cache, công thức hay danh mục.
4. Với dòng **Cần xem**, xem nhãn nguồn và đích. Chọn **Quy đổi đơn vị**, nhập số đơn vị đích trên một đơn vị Invoice. Mặc định chỉ áp dụng một dòng. Chọn nhóm khi hệ số có căn cứ cho toàn bộ cặp trong bộ, bao gồm các PO khác. Có thể gỡ hệ số bằng cùng thao tác. Khi đổi PO, mã hoặc đơn vị, lưu và đối chiếu trước rồi mới xác nhận quy đổi.
5. Nhập tên và căn cứ, bấm **Lưu phiên bản và chạy lại**. Hệ thống mở lại cùng vị trí dòng trên phiên bản mới. Nếu không sửa gì, thao tác này vẫn chạy lại bộ bằng quy tắc hiện hành. Mở phần **Chạy lại từ** trên đầu trang để xem thay đổi. Nút xác nhận review chỉ ghi nhận quyết định tại phiên bản đang xem.

## Chính sách đối chiếu

- Gợi ý tối đa ba Line chưa có khóa Invoice tương ứng, trong đúng PO và không có xung đột D365. Lọc theo độ giống chuỗi SequenceMatcher từ 0,75 hoặc cả ba trị số lượng, đơn giá, thành tiền trùng. Đây là tiêu chí tìm kiếm, không phải xác suất hay bằng chứng quy đổi. Xếp theo độ giống, số trị số trùng và Line. Chỉ ghép sau khi dữ liệu chỉnh sửa đạt quy tắc khóa duy nhất. Đổi mã sẽ tra lại ECUS, kể cả khi kết quả mới là NOT_FOUND.
- Với hệ số dương k, số lượng đích = số lượng Invoice × k. Đơn giá đích = đơn giá Invoice ÷ k. So giá bằng phép nhân ngược để tránh làm tròn thương. Thành tiền giữ nguyên, vẫn kiểm tra tiền tệ. Ví dụ giả lập, 2 BOX giá 12 mỗi BOX với 12 EA/BOX thành 24 EA giá 1 mỗi EA, cùng thành tiền 24.
- Hệ số Invoice → D365 và Invoice → PL độc lập, chỉ áp dụng cho ứng viên duy nhất có cặp đơn vị chính xác. Giá trị H của ECUS không tự chứng minh cặp đơn vị này. Không tự sửa MFG, mã hải quan hoặc dùng đơn giá để thay mã. Cảnh báo PL phụ thuộc và thiếu MFG vẫn được giữ sau quy đổi.
- Cho phép sửa PO, Item, Unit và Qty trên Invoice và PL. Invoice còn có Price, Amount, Currency và MFG. Số sửa phải không âm, tối đa 12 chữ số thập phân. Hệ số phải lớn hơn 0. Công thức gốc không tính lại, nếu sửa giá hoặc lượng cần đối chiếu thành tiền riêng.

## API và lưu vết

POST `/api/runs/{run}/rerun` nhận JSON gồm actor, note, edits tùy chọn và một conversion tùy chọn. Ví dụ giả lập cho một dòng đã ghép duy nhất trong hệ thống thử nghiệm.

```json
{
  "actor": "Demo",
  "note": "Đã kiểm tra quy cách đóng gói trên chứng từ thử",
  "edits": [],
  "conversion": {
    "sheet": 1, "row": 2, "side": "d365",
    "unit": "BOX", "target": "EA", "factor": "12", "group": false
  }
}
```

Một phần tử edits có dạng `{"kind":"invoice","sheet":1,"row":2,"values":{"item":"TEST-02"}}`. Dùng kind packing cho PL. Hệ số truyền dạng chuỗi hoặc null để gỡ. Lỗi nhập trả 422. Phiên bản không tồn tại trả 404, phiên bản đã có lần chạy mới hơn trả 409. Thành công trả 201 gồm id, job_id, count và changes.

Không cần migration mới. Backend khóa Job khi tạo phiên bản, đọc các bản ghi đã lưu và ghi snapshot mới trong một giao dịch. `runs.manifest.revision` lưu parent, actor, note và changes, mỗi thay đổi có tọa độ, trường, before và after. Thời điểm lấy từ runs.created_at. Quy tắc lưu ở document_lines.source.conversions, dữ liệu hiệu chỉnh ở data. raw và formulas vẫn là nguồn lúc nhập. GET chi tiết trả thêm packing_rows và evidence.converted, suggestions kèm số bản ghi ECUS. Không kế thừa xác nhận từ lần trước.

Mỗi phiên bản hiện sao chép cả D365 và ECUS, do đó dung lượng tăng theo số lần chạy. Tên người sửa do người dùng nhập. Bản demo chỉ dành cho máy cục bộ.
