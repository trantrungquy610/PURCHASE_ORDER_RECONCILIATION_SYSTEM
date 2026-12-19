# Phỏng vấn kỹ thuật · SPOX

[Demo 12 phút](Demo.md) · [Kiến trúc](Kien%20truc.md) · [API](API.md) · [Ca nghiệm thu](Nghiem%20thu.md)

Dùng các câu trả lời dưới đây để tự giải thích bằng lời của mình. Với mỗi câu, mở hàm tương ứng và chỉ ra trường hợp có thể làm kết luận thay đổi.

## Kiến trúc và dữ liệu

**1. Vì sao dùng một ứng dụng FastAPI với React và PostgreSQL?**

Bài toán cần đọc tệp, OCR và so theo dòng trên một máy. Python dùng chung kiểu dữ liệu cho parser và engine. React phù hợp với bảng, bộ lọc và form sửa tạm. PostgreSQL giữ các khóa ghép và giao dịch. Một tiến trình giúp triển khai đơn giản nhưng phiên nằm trong bộ nhớ và OCR có thể làm người dùng chờ. Xem [Compose](../compose.yaml) và [API chính](../src/backend/api/main.py).

**2. Hệ thống phân loại mà không dựa vào tên file như thế nào?**

[identify trong excel.py](../src/backend/extraction/excel.py) chuẩn hóa nhãn và kiểm tra đủ cột bắt buộc trên từng sheet. [classify trong pdf.py](../src/backend/extraction/pdf.py) tìm ít nhất hai tín hiệu cùng loại và tránh xung đột. Trang tiếp nối cần lưới phù hợp và không có dấu hiệu trái chiều. Khi chưa rõ loại PDF, người dùng sửa trước khi xác nhận. XLSX mới có nhiều bảng hoặc tiêu đề khác cần thêm test.

**3. Tại sao mở cùng workbook hai lần?**

Một lượt lấy giá trị cache, một lượt lấy công thức. openpyxl không tính lại công thức. Cache có thể cũ hoặc thiếu. Dấu chấm than trong công thức PL là tín hiệu tham chiếu sheet khác, nên engine gắn cờ cần kiểm tra tính độc lập. Đây là quy tắc thận trọng, chưa phân tích toàn bộ đồ thị phụ thuộc của Excel.

**4. Nếu nhiều sheet D365 có cùng Line thì sao?**

[references](../src/backend/mapping/indexes.py) nhóm theo PO và Line, giữ mảng nguồn và so tất cả trường đã đọc. Trùng nội dung được xem là một Line có nhiều nguồn. Khác trường thì lưu danh sách xung đột, chặn tự chọn. Chỉ mục thứ hai ánh xạ PO và Item đến danh sách Line. Mỗi bản nhập có run_id riêng.

**5. Chi phí của thuật toán ở đâu?**

Dựng các chỉ mục bằng một lượt qua các nguồn với số trường hữu hạn. Tra khóa bằng bảng băm thường có chi phí trung bình hằng số cộng số ứng viên cần duyệt. Khi không thấy khóa, suggest hiện quét tập khóa ứng viên và so chuỗi trong cùng PO. Nhiều dòng lỗi sẽ làm bước này chậm. Có thể lập thêm danh sách Line chưa ghép theo PO, đo thời gian trước và sau. Lưu đầy đủ snapshot giúp truy vết nhưng tăng dung lượng theo số run.

## Quyết định nghiệp vụ

**6. Tại sao tìm thấy Item vẫn chưa chắc ghép được?**

Item có thể xuất hiện ở nhiều PO hoặc nhiều Line trong một PO. [reconcile](../src/backend/reconciliation/engine.py) giới hạn theo PO, đánh dấu REVIEW nếu nhiều ứng viên, Invoice lặp khóa hoặc Line xung đột. Ràng buộc duy nhất trên run_id, selected_po và selected_line bảo vệ trường hợp tái sử dụng Line. STT trên ảnh chỉ dùng để tìm dòng xem xét.

**7. MFG, Item và ECUS có vai trò gì?**

Item là mã dùng ghép hàng. MFG Part Number do nhà sản xuất định danh, được so riêng khi có dữ liệu. Manufacturer ID là trường khác. Item được dùng tra Part Number ECUS. Khi có đúng một nguồn ECUS, các cờ HS, mã HQ và đơn vị HQ kiểm tra sự hiện diện của trường. Trạng thái này không chứng nhận mã hải quan hợp pháp. Thiếu mapping báo NOT_FOUND, nhiều nguồn báo REVIEW.

**8. Khi nào mới kết luận số lượng hoặc tiền sai?**

Cần có số và đơn vị so được. Khác đơn vị chưa có căn cứ thì REVIEW. Nếu một đơn vị nguồn bằng k đơn vị đích, lượng nhân k và giá chia k. Engine so giá bằng phép nhân chéo để tránh chia làm tròn. Thành tiền so theo tiền tệ, phép nhân nguồn được kiểm tra riêng bằng Decimal. Đổi PO, Item hoặc đơn vị có thể làm mất hiệu lực quy đổi. Xem [adjustments.py](../src/backend/reconciliation/adjustments.py).

**9. Tại sao dòng hiển thị NOT_FOUND trong khi một số trường MATCH?**

Đọc từng checks trước. Thứ tự tổng hợp là NOT_FOUND, MISMATCH, REVIEW, MISSING, MATCH. Ví dụ có thể tìm thấy PO và ECUS nhưng không thấy Line trong PO. Gợi ý chỉ lọc ứng viên, không đồng nghĩa đủ căn cứ để sửa. Nếu chứng từ và danh mục bất đồng, giữ lại bằng chứng và ghi lý do review.

**10. Chạy lại khác xác nhận thế nào?**

Review nối sự kiện CONFIRM hoặc REOPEN theo đúng dòng của run. Trạng thái máy giữ nguyên. Rerun khóa Job, từ chối phiên bản cũ, sao chụp lại nguồn, áp dụng chỉnh sửa rồi tính lại toàn bộ vì một thay đổi có thể tạo khóa trùng. Run mới có lịch sử riêng. Nếu cùng lúc hai người sửa OCR, khóa bản ghi và revision sẽ chặn lần ghi cũ.

## OCR, chất lượng và vận hành

**11. Vì sao giữ hai lượt đọc mã?**

Dấu gạch dưới có thể nằm ngoài vùng chữ thông thường. Lượt mở rộng lấy thêm nét dưới và dừng trước dòng kế tiếp. Bộ chọn chỉ tự thêm dấu gạch dưới nếu bảo toàn các ký tự ban đầu. Các thay đổi khác cần đọc ảnh. Hai lượt cùng một mô hình có thể cùng sai.

**12. Nếu PO gần giống hoặc con dấu che mất tiền thì sao?**

[refine_invoice](../src/backend/extraction/pdf.py) chỉ xét PO đọc lại ngay tại ô và có bằng chứng tần suất trong tài liệu. PO ít xuất hiện nhưng hợp lệ là ca dễ bị sửa nhầm. Với tiền, hai cách xử lý màu cần thống nhất và khớp phép nhân. Nếu không đọc được, giữ thiếu hoặc để người dùng chỉnh. Không điền giá trị từ D365 hay tự sinh giá trị từ phép nhân.

**13. Làm sao chứng minh OCR tiến bộ?**

Nhập nhãn khi màn hình ẩn dự đoán. [metrics.py](../src/backend/extraction/metrics.py) so cùng tập ô có nhãn, báo tỷ lệ đúng toàn mã, CER bằng tổng khoảng cách Levenshtein chia tổng chiều dài nhãn và số trường hợp đúng cũ sai mới. Cần kiểm số dòng bị bỏ sót riêng. Một mẫu đã dùng để tinh chỉnh chưa đủ đại diện. Nên chấm thêm bộ giữ riêng, theo từng loại chứng từ.

**14. Đưa lên môi trường nhiều người dùng cần thay gì?**

Tách tài khoản và phân quyền theo bộ, lưu phiên tập trung, dùng TLS, đặt hạn lưu tài liệu và kiểm soát truy cập ảnh. Đưa OCR vào hàng đợi có giới hạn tài nguyên, định danh tác vụ và chống tạo trùng khi gửi lại. Theo dõi thời gian từng bước, số lỗi và loại lỗi bằng số liệu tổng hợp. Hiện chỉ dùng loopback, một admin và một tiến trình.

**15. Giải thích phần dùng AI thế nào?**

Trình bày đúng phần Codex hỗ trợ thiết kế, viết mã, kiểm thử và tài liệu. RapidOCR thực hiện nhận dạng cục bộ. Nêu một quyết định đã tự kiểm tra, mở test và giải thích giới hạn. Không nhận đã xác minh nhãn hoặc huấn luyện mô hình khi chưa làm.

## Bốn bài thực hành trực tiếp

| Yêu cầu | Điểm bắt đầu | Cách chứng minh |
|---|---|---|
| Thêm biến thể tên cột | Viết test nhỏ cho identify. Bổ sung alias chính xác theo vai trò, tránh tìm chuỗi con chung chung | Tên cũ và mới đều nhận, sheet thiếu cột vẫn unknown. Chạy test_excel |
| Bổ sung một trường | Xác định nguồn, kiểu chuỗi hay số và bắt buộc hay tùy chọn. Theo đường parser → data → evidence → Mapping → chi tiết. Nếu thêm cột quan hệ, cần migration | Kiểm tra nguồn có và không có trường, bản cũ vẫn mở được. Kiểm tra tác động tới conflicts và OpenAPI |
| Debug sai số lượng | Xem sheet/row, raw, cache, công thức, qty và unit của ba nguồn. Xem side, target, factor trước khi kết luận | So test_quantity_and_price_inverse với test_quantity_difference. Không đặt hệ số để ép khớp |
| Debug một dòng OCR | So box, text, expanded hoặc reads, working, lịch sử và dữ liệu lần chạy. Xác định lỗi ở cắt ảnh, nhận dạng hay mapping | Chạy test_marks và test_invoice_ocr, sau đó xem ảnh thực tại máy. Không đưa mã thật vào fixture |

Chạy nhanh một nhóm từ gốc dự án, thay tên tệp để chuyển bài.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_engine.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_adjustments.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_invoice_ocr.py -v
```

Tự luyện bằng cách dự đoán kết quả trước khi chạy, chỉ ra điều kiện quyết định trong mã rồi giải thích vì sao một thay đổi nhỏ có thể ảnh hưởng đến các dòng khác.
