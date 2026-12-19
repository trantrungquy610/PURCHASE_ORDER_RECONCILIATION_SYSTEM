# Graphify CLI và Obsidian trên Windows

[[00 - Bat dau|Trang chính]] · [[Doi chieu|Ví dụ nghiệp vụ]]

## Graphify CLI

Gói Python là `graphifyy`, lệnh là `graphify`. Project dùng phiên bản 0.9.131 trong môi trường riêng. Chạy từ thư mục có README, không cần kích hoạt venv.

```powershell
python tools/graph.py
python tools/graph.py select_candidate
python tools/graph.py PurchaseLine
```

Lệnh đầu cập nhật đồ thị mã trong `src` bằng phân tích cú pháp cục bộ rồi xuất sang `docs/Graphify`. Hai lệnh sau tra cứu trên đồ thị đã tạo. Đọc NODE để tìm file và dòng, EDGE để hiểu quan hệ. Ví dụ `selection.py` chứa `select_candidate()` và hàm tham chiếu `PurchaseLine`. Kết quả phân tích tĩnh không chứng minh luồng chạy thực tế.

### Thao tác trực tiếp

```powershell
$env:PYTHONUTF8 = "1"
$env:GRAPHIFY_NO_AUTO_REFRESH = "1"
$cli = (Resolve-Path .\.venv-graphify\Scripts\graphify.exe).Path
& $cli --version
& $cli --help
Push-Location src
try {
    & $cli update .
    & $cli query "select_candidate"
    & $cli export obsidian --dir graphify-out/preview
} finally {
    Pop-Location
}
```

Bản preview là vault độc lập. Để cập nhật vault chính, dùng script vì nó sửa đường dẫn Canvas theo thư mục `docs`. Xem `src/graphify-out/GRAPH_REPORT.md` để đọc báo cáo, `graph.json` để xử lý bằng code. Bản HTML tải thư viện từ CDN, nên dùng Canvas khi cần ngoại tuyến.

- Sau khi đổi code, lưu file rồi chạy lại script. Sửa ghi chú Markdown chỉ cần lưu trong Obsidian.
- Nếu thiếu CLI, làm theo phần cài lại trong README. Nếu truy vấn không thấy tên, cập nhật trước và thử tên lớp hoặc hàm chính xác. Thông báo bỏ qua `.gitkeep` là bình thường.
- Giữ chứng từ, file cấu hình bí mật và kết quả OCR ngoài `src`. Không chạy phân tích AI trên thư mục gốc hoặc `assignment`. Graphify phục vụ đọc code, phần OCR của ứng dụng vẫn cần triển khai riêng.

## Obsidian

1. Mở Obsidian từ Start. Chọn **Open folder as vault → Open**, trỏ tới `internship-demo\docs`. Nếu đã mở vault khác, dùng bộ chọn vault để mở thư mục mới. Có thể dùng chế độ hạn chế, không cần plugin cộng đồng.
2. Nhấn **Ctrl+O**, gõ **00 - Bat dau** rồi Enter. Mở trang đối chiếu qua liên kết. Dùng **Ctrl+E** để chuyển giữa đọc và sửa.
3. Nhấn **Ctrl+N** tạo ghi chú ở ngoài thư mục Graphify, ví dụ **Nhat ky demo**. Gõ `[[Doi chieu]]` để liên kết, `#review` để gắn thẻ và `- [ ] Kiểm tra đơn vị` để tạo việc cần làm. Dùng **Ctrl+Shift+F** tìm `tag:#review`.
4. **Ctrl+G** mở Graph view của các ghi chú. Lọc bằng `path:Graphify` để xem phần sinh từ mã hoặc `-path:Graphify` để tập trung vào tài liệu tự viết. Mở **Ctrl+P** rồi tìm **local graph** để xem các trang liên quan đến ghi chú hiện tại.
5. Trong cây thư mục mở **Graphify → graph.canvas** để xem sơ đồ mã nguồn. Nhấp đúp thẻ để đọc ghi chú. Trường `source_file` tính từ `src/`. Ghi nhận xét ở trang riêng và liên kết tới [[Graphify/select_candidate()]]. Các file trong Graphify có thể bị ghi lại khi xuất.

Không bật đồng bộ hoặc xuất bản dữ liệu doanh nghiệp khi chưa được phép. Chỉ ghi quy tắc, quyết định và ca kiểm thử đã loại thông tin nhạy cảm.

[Tài liệu Graphify](https://github.com/Graphify-Labs/graphify) · [Mở vault](https://obsidian.md/help/vault) · [Graph view](https://obsidian.md/help/plugins/graph)
