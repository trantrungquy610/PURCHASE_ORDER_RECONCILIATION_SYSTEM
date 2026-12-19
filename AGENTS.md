# Hướng dẫn làm việc với SPOX

Áp dụng cho toàn bộ repo. Trao đổi và viết tài liệu bằng tiếng Việt, đặt tên trong code bằng tiếng Anh. Ưu tiên luồng chạy được và code ứng viên có thể giải thích trong phỏng vấn.

## Trước khi sửa

- Đọc README và phần liên quan của đề 02, quy định chung, phụ lục mục B/C trong `assignment/original/` nếu có. Xem `docs/Kien truc.md`, `docs/Doi chieu.md` và kết quả khảo sát cục bộ trong `docs/Khao sat du lieu.md` nếu có.
- Phân biệt yêu cầu chính thức, thiết kế đề xuất và chức năng đã chạy. Điểm dừng là màn hình PO Reconciliation có review và lịch sử. Ưu tiên đối chiếu từng Line trước tính năng phụ.
- Kiểm tra thay đổi hiện có, giữ nguyên công việc của người dùng. Không commit, push hoặc chia sẻ dữ liệu khi chưa được yêu cầu.

## Quy trình Git đề xuất

- Repo hiện có nhánh chính `main` theo dõi `origin/main`. Trước mỗi phiên chạy `git status -sb`, `git branch -vv`, `git remote` và `git log -3 --oneline`. Không khởi tạo lại repo, đổi remote hay tự chuyển nhánh khi có thay đổi chưa lưu. Trạng thái upstream cục bộ có thể chưa cập nhật.
- Khi được yêu cầu làm việc trên nhánh mới, bắt đầu từ nền đã kiểm tra. Ví dụ `git switch -c feat/excel-reconciliation`. Nếu cần cập nhật main, dùng `git fetch origin` và `git pull --ff-only origin main` trên main sạch trong phạm vi công việc được giao. Nếu phân kỳ, báo rõ thay vì tự ghi đè.
- Với lần đưa mã nguồn đầu tiên vào repo, kiểm tra `git ls-files --others --exclude-standard`. Ưu tiên nhóm hạ tầng và .gitignore, sau đó backend kèm test, giao diện và tài liệu. Chỉ tách commit nếu từng mốc có thể giải thích và kiểm tra được. Không tạo lịch sử giả.
- Trước khi stage, chạy `git check-ignore -v .env assignment/original docs/Graphify storage data`. Dùng `git add -- <đường-dẫn>` cho file mới và `git add -p` cho thay đổi đã theo dõi. Không dùng `git add .` hoặc ép thêm file bị bỏ qua. Kiểm tra cả `git diff`, `git diff --cached --stat`, `git diff --cached --check` và nội dung staged tại máy. Không đưa dữ liệu thật, bí mật, volume, file xuất hay ghi chú nội bộ vào commit.
- Chạy test và build tương ứng trước khi commit. Khi được yêu cầu, dùng thông điệp ngắn như `feat(reconciliation): apply verified UOM factors`. Chỉ push khi có yêu cầu rõ ràng, đã kiểm tra quyền truy cập repo và nội dung. Ưu tiên `git push -u origin <nhánh>` rồi mở PR với phạm vi, kết quả kiểm thử và giới hạn. Không tự force push, reset --hard, clean, stash hoặc sửa lịch sử của người khác.

## Bảo mật và nguồn

- Chỉ đọc `assignment/`. Không sửa, đổi tên, di chuyển hoặc lưu đè file gốc. Không gửi chứng từ, dữ liệu trích, ảnh hoặc thông tin doanh nghiệp cho AI bên ngoài nếu chưa có phép của ban tổ chức. Thông báo trước phương án và chi phí nếu dự định dùng API trả phí.
- Xử lý nội dung cục bộ. Chỉ in thống kê đã loại định danh. Không đưa dữ liệu thật vào source, fixture, log, tài liệu bàn giao hoặc Graphify. Đặt bản trích riêng trong `storage/` hoặc `data/`, kiểm tra đồng bộ OneDrive. Không chạy macro hoặc tải liên kết ngoài từ workbook.
- Dùng dữ liệu thật cho demo, fixture giả lập chỉ cho unit test. Loại tờ khai ToKhaiHQ7X và workbook quản lý test khỏi đầu vào. PC Admin là bảng phụ cần xác minh.

## Quy tắc triển khai

- Tách API, extraction, mapping và reconciliation dưới `src/backend/`. Giữ thuật toán thuần, độc lập UI, ORM và tên file. Không dùng script khảo sát làm bộ nhập production.
- Phân loại theo nội dung từng trang, sheet và vùng bảng. Lưu dấu hiệu, tọa độ, confidence nếu có, giá trị gốc, chuẩn hóa và lịch sử sửa. Cho phép xác nhận UNKNOWN. OCR thực tế chạy cục bộ. Không dùng D365 điền ngược kết quả OCR.
- Bảo toàn chuỗi mã, số 0 đầu và dấu phân cách. Dùng Decimal cho tiền. Lưu nguồn công thức và giá trị cache riêng. Không coi công thức tham chiếu Invoice là bằng chứng PL độc lập.
- Mỗi phiên bản D365 giữ khóa PO + Line Number. Kiểm tra xung đột giữa các sheet trước khi nhập. Không gộp Line cùng Item. Tách nhiều PO trong một Invoice. Không thay MFG Part Number bằng Item Number.
- Không sinh PO, HS Code hoặc hệ số quy đổi. Thiếu trường → MISSING, tra cứu không có → NOT_FOUND, mơ hồ → REVIEW. Chỉ kết luận MATCH hoặc MISMATCH khi có đủ căn cứ và đơn vị so sánh được. CANDIDATE là trạng thái nội bộ.
- Khi thay đổi mapping hoặc schema, cập nhật tài liệu, migration và test tương ứng. Không hardcode PO, Line, số lượng dòng hoặc kết quả để vượt test.

## Kiểm tra trước khi bàn giao

- Từ thư mục gốc chạy `python -m unittest discover -s tests -v`. Với thay đổi nghiệp vụ, kiểm tra nhiều PO, trùng Item khác Line, thiếu mapping, UOM chưa xác nhận và sửa sau OCR.
- Khi cần kiểm tra dữ liệu thật trên máy có đủ file, chạy `.\.venv-profile\Scripts\python.exe tools/profile_inputs.py`. Số liệu khảo sát chỉ là mốc kiểm tra của bộ hiện tại.
- Khi sửa mã trong `src/`, chạy `python tools/graph.py` nếu có môi trường Graphify. Không sửa tay `docs/Graphify/` hay `src/graphify-out/`.
- Nêu các lệnh đã chạy, kết quả và giới hạn. Cập nhật khai báo AI trong README khi dùng thêm công cụ.
