# Hướng dẫn chạy mã nguồn

Cập nhật 14/11/2026: terminal tự giải đã nối loader → Encoder/DPLL → Agent → Engine → controller thật. Python 3.11+, thư viện chuẩn; không có fallback bằng test oracle. GUI của Thái và runner thí nghiệm của Phúc chưa có trong bản này.

## Chạy từ gốc repo

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Source/requirements.txt
.\.venv\Scripts\python.exe Source/main.py --check
.\.venv\Scripts\python.exe Source/main.py --puzzle data/puzzles/demo_3x3_chain.json --trace outputs/demo-trace.json --sat-timeout 5
~~~

## Chạy từ Source hoặc thư mục khác

~~~powershell
# Đang ở Source:
python main.py --puzzle ../data/puzzles/demo_3x3_chain.json --trace ../outputs/demo-trace.json

# Đang ở thư mục bất kỳ: dùng đường dẫn tuyệt đối tới script và dữ liệu.
python D:/CSAI/Project2_CSAI/Source/main.py --puzzle D:/CSAI/Project2_CSAI/data/puzzles/demo_3x3_chain.json
~~~

Đường dẫn tương đối tính từ thư mục gọi lệnh, không từ vị trí script. Không tự dò hoặc chọn puzzle mặc định. Đường dẫn trong ví dụ tuyệt đối cần đổi theo máy. Trước khi PR Task A được merge, chạy trong checkout nhánh codex/task-a-production-integration chứa entry point mới.

## Tham số và kết quả

- Không tham số hoặc --help: in trợ giúp, không giải hoặc mở GUI.
- --check: chỉ import 16 module; không dùng cùng --puzzle/--trace/--sat-timeout.
- --puzzle PATH: tự giải đúng một puzzle bằng controller.iter_solve.
- --trace PATH: xuất trace v1 UTF-8; tạo thư mục cha. Không được trùng file puzzle sau chuẩn hóa đường dẫn hoặc qua hard link. File trace đích có sẵn được ghi lại bằng exporter hiện có.
- --sat-timeout SECONDS: hữu hạn, dương; hạn cho mỗi SAT call, không phải toàn phiên. Bỏ qua nghĩa là không giới hạn. --trace/--sat-timeout đều yêu cầu --puzzle.

Mỗi accepted reveal in STEP, cell, verdict và clue vừa mở; cuối phiên in OUTCOME và số reveal. Không in model SAT hoặc clue chưa mở. CLI không chạy uniqueness và không xuất CSV/benchmark.

| Exit code | Ý nghĩa |
| --- | --- |
| 0 | SOLVED, import check hoặc trợ giúp thành công |
| 1 | STUCK, INCONSISTENT, TIMEOUT, lỗi load/chạy hoặc xuất trace |
| 2 | Cú pháp/tham số không hợp lệ, gồm đường trace trùng puzzle |

Nếu chuẩn hóa/so sánh đường dẫn lỗi do I/O, quyền truy cập hoặc vòng symlink, CLI báo ERROR checking paths, trả 1 và không load/ghi trace.

TIMEOUT/ERROR sau khi khởi tạo controller vẫn xuất trace có được nếu yêu cầu, không replay SAT. Load thất bại trước khởi tạo không tạo trace. Lỗi xuất trace báo riêng trên stderr và trả 1 dù vòng giải đã SOLVED. Lỗi không có đủ measurements chỉ giữ phần đã biết.

## Dữ liệu và đóng gói

Repo phát triển chứa sáu file ở data/puzzles, cạnh Source. Khi đóng gói, copy dữ liệu cần chạy vào Source/data/puzzles theo hướng dẫn nộp và truyền đường dẫn tương ứng; thử lại ở thư mục mới. Không chỉ copy code mà bỏ dữ liệu.

GUI sẽ được nối vào main cùng Thái trong bước sau. Không thay đổi GUI/dependencies hoặc tạo runner trong đợt Task A này. Xem README gốc, docs/task-a-handoff.md và report/task-a.md để đối chiếu phạm vi đã nghiệm thu.
