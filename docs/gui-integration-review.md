# Kết quả ghép GUI và CLI — PR #9

Checkpoint: 15/11/2026. Bản làm việc: codex/integrate-gui-cli, bắt đầu từ PR #9 head 8fee5706843a7a890fb1808f3394f3930d4261ef và ghép main c225a54f25e5296182aab074ff52c3c4235dd497. Các kết quả dưới đây thuộc cây code ghép và phần chỉnh bổ sung, không gán cho riêng một commit cha.

## Thay đổi tích hợp

- Source/main.py giữ parser, main(argv=None), validation, CLI, trace, timeout và exit code của main. Nhận launch của Thái ở nhánh mặc định: không tham số mở GUI; --puzzle giải terminal; --help/--check không mở cửa sổ.
- Source/README.md ghép hướng dẫn GUI/Tkinter với CLI. GUI dò thư mục puzzle theo session.DATA_DIR; CLI tiếp tục tính đường dẫn tương đối từ thư mục gọi lệnh. --sat-timeout chỉ cấu hình CLI.
- Test CLI không còn chạy argv rỗng qua subprocess chờ đóng cửa sổ. Test entry point của GUI kiểm tra mặc định gọi launch; test mới xác nhận --puzzle giải bằng backend thật mà không gọi launch hoặc tạo Tk.
- Giữ nguyên toàn bộ implementation của Thái trong Source/griductive/gui. Không viết GUI, solver hoặc worker thay thành viên.
- Test fixtures Tk được flush update_idletasks sau khởi tạo khi root còn sống; nhóm GuiAppTests đóng qua app.close và thu hồi chu kỳ tham chiếu trên luồng Tk. Không tắt/suppress cảnh báo hoặc sửa ttk binding.

## Kết quả tự động trên bản ghép

| Kiểm tra | Kết quả |
| --- | --- |
| Toàn bộ unittest | 259 test pass |
| Cảnh báo ttk::ThemeChanged trong lần chạy cuối | 0 occurrence trong stderr |
| CLI riêng | 13 test pass |
| GUI riêng trước chỉnh các fixtures cuối | 53 test pass; lần toàn bộ cuối gồm tất cả test GUI |
| Production integration | 9 test, nằm trong lần toàn bộ pass |
| --help / --check | Thoát thành công, không mở GUI; --check import 16 module |
| Sáu puzzle qua CLI thật với --trace và --sat-timeout 5 | Tất cả SOLVED, 8 reveal/màn 3×3 và 15 reveal/màn 4×4 |

Số 259 lấy từ lần chạy chung thực tế, không cộng hai bộ test trên hai nhánh khác nhau để suy ra. Log chạy tạm nằm ở outputs/gui-integration/unittest.txt, được ignore. Test GUI bao phủ backend thật, rendering, manual reject/accepted, Hint, Auto Solve, Restart, Load lỗi giữ phiên, highlight, worker/main-thread, generation và export; fault injection chỉ kiểm tra các trường hợp lỗi có chủ đích.

Lần toàn bộ trước khi flush các fixtures còn lại đã pass nhưng còn cảnh báo ThemeChanged. Sau chỉnh fixtures, chạy lại toàn bộ đạt và stderr không còn cảnh báo này. Đây là kết quả đo được trong môi trường test hiện tại; không suy rộng thành bảo đảm không có mọi lỗi lifecycle trên mọi máy.

## Bằng chứng GUI người dùng thao tác trực tiếp

Người dùng tự chạy bản ghép và cung cấp ảnh, không dùng kết quả test doubles thay cho bằng chứng giao diện.

| Bằng chứng | Điều xác nhận được |
| --- | --- |
| Ảnh demo_3x3_chain | SOLVED 9/9; 8 accepted Agent steps; 161 SAT queries; GUI báo export thành công |
| File D:/CSAI/Project2_CSAI/outputs/trace.json do người dùng xuất | JSON v1, SOLVED, đúng chuỗi B1 → C1 → A2 → B2 → C2 → A3 → B3 → C3, 8 bước/161 queries, initial state chỉ có clue_A1; không có hidden_status/hidden_clue/assignment |
| Ảnh puzzle_4x4_extensions | SOLVED 16/16; 15 accepted Agent steps; 511 SAT queries; board và danh sách clue PARITY được hiển thị |
| Ảnh chọn clue_B1 · PARITY sau Auto Solve | Selected clue mô tả số Criminal lẻ trong COMMON_NEIGHBORS của A1/C1; Referenced cells: B1, B2; hai ô B1/B2 tô xanh nhạt đúng vùng |

Ảnh chọn clue mới đã xác nhận highlight PARITY/COMMON_NEIGHBORS trực tiếp. Người dùng báo các ca manual reject, Hint và Restart trong checklist đã thử ổn; ảnh sau Restart cũng hiển thị lại trạng thái 1/16. Các mục này được phân biệt với kiểm tra trace JSON bằng lệnh. Chưa có xác nhận trực tiếp về Load thất bại hoặc khóa nút khi worker đang chạy; các hành vi đó đã có automated tests.

Không đưa ảnh clipboard cá nhân hoặc file output tạm vào commit. Đây là báo cáo chức năng; chưa có CSV/benchmark runner, PDF/video hoặc gói nộp cuối.

## Checklist thao tác trực tiếp còn cần người dùng xác nhận

- [x] Mở GUI qua entry point không tham số, Load và Auto Solve demo 3×3; xem log, export trace.
- [x] Load và Auto Solve puzzle_4x4_extensions, hiển thị board 16 ô và log SOLVED.
- [x] Trên demo mới/Restart: C1 Criminal trả NOT_PROVABLE và không reveal — người dùng báo đã thử ổn.
- [x] B1 Innocent trả CONTRADICTED và không reveal; Hint chỉ gợi ý B1 Criminal — người dùng báo đã thử ổn.
- [x] Restart phục hồi trạng thái đầu — người dùng xác nhận và có ảnh trạng thái 1/16.
- [x] Chọn clue_B1 PARITY với COMMON_NEIGHBORS, nội dung đầy đủ được hiển thị và B1/B2 được tô xanh — ảnh người dùng xác nhận.
- [ ] Thử Load file lỗi và xác nhận giữ nguyên game đang chơi.
- [ ] Kiểm tra scroll nội dung dài ngoài các dòng hiện trong ảnh.
- [ ] Xem GUI phản hồi và các nút bị khóa trong lúc worker/Auto Solve chạy.

## Chạy lại

Từ checkout tích hợp:

~~~powershell
$env:PYTHONPATH = (Resolve-Path Source).Path
python -m unittest discover -s tests -p 'test_*.py' -q
python Source/main.py --check
python Source/main.py --puzzle data/puzzles/demo_3x3_chain.json --trace outputs/demo.json --sat-timeout 5
python Source/main.py
~~~

Lệnh cuối mở GUI và chờ người dùng đóng. Không dùng subprocess chờ thoát của lệnh này làm test headless. Quy tắc chi tiết ở Source/README.md.

## Trạng thái Git và bàn giao

Hai file conflict được xử lý thủ công trong checkout riêng, đã được kiểm tra và đánh dấu resolved. Người dùng đã yêu cầu commit/push bản tích hợp để cập nhật nhánh feature/gui của PR #9. Commit tích hợp giữ hai lịch sử cha: GUI 8fee570 và main c225a54; không tạo PR mới hoặc force-push. Việc merge PR #9 vào main trên GitHub vẫn do người dùng thực hiện. Các kết quả test trên được đo trên cây code trước commit; phần chốt commit chỉ cập nhật cách mô tả bàn giao.

Workspace main D:/CSAI/Project2_CSAI và các file handoff/review local lịch sử được giữ nguyên; docs/ai-usage.md vẫn trống. GUI do Thái triển khai, phần tích hợp entry point/README và điều chỉnh test do Quỳnh điều phối. Không tự tạo PR khác, gửi tin nhắn, xóa nhánh hoặc sửa runner của Phúc.
