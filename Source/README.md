# Hướng dẫn chạy Griductive Solver - GUI và CLI

GUI Tkinter và CLI tự giải dùng chung loader, Encoder/DPLL, Agent, Engine và controller. Chạy `main.py` để mở GUI hoặc truyền `--puzzle` để tự giải qua CLI. Xem [các nút và kiến trúc GUI](griductive/gui/README.md).

## Yêu cầu môi trường

- Python **3.11 trở lên**. Chương trình chỉ dùng thư viện chuẩn.
- GUI cần Tkinter/Tcl-Tk và desktop. Dùng `python -m tkinter` để kiểm tra rồi đóng cửa sổ thử Tk.
- Giữ thư mục `Source/` và dữ liệu puzzle JSON khi sao chép ứng dụng.

## Chạy GUI

Từ gốc repo hoặc thư mục gốc của ZIP đã giải nén:

~~~powershell
python Source/main.py
~~~

Hoặc từ thư mục Source:

~~~powershell
python main.py
~~~

Trong GUI, nhấn `Browse…` để chọn file JSON hoặc nhập `demo_3x3_chain.json` rồi nhấn `Load`. Chọn thẻ và nhấn `Criminal` hoặc `Innocent` để nộp verdict. `Hint` gợi ý mà giữ nguyên trạng thái, `Auto Solve` giải từng bước và `Restart` phục hồi trạng thái đầu. Chọn clue đã mở để tô vùng liên quan. `Summary` hiển thị kết quả và số thẻ mở. `Solver Metrics` hiển thị số liệu của lượt Auto Solve gần nhất. `Export Agent trace` lưu trace của lượt tự giải. Load thất bại giữ nguyên phiên cũ.

## Chạy CLI tự giải một puzzle

Từ gốc repo:

~~~powershell
python Source/main.py --puzzle data/puzzles/demo_3x3_chain.json --trace outputs/demo-trace.json --sat-timeout 5
~~~

Từ Source:

~~~powershell
python main.py --puzzle ../data/puzzles/demo_3x3_chain.json --trace ../outputs/demo-trace.json
~~~

Từ thư mục gốc của ZIP đã giải nén:

~~~powershell
python Source/main.py --puzzle Source/data/puzzles/demo_3x3_chain.json --trace outputs/demo-trace.json --sat-timeout 5
~~~

Khi đứng ở thư mục `Source/` của gói đã giải nén, dùng `python main.py --puzzle data/puzzles/demo_3x3_chain.json`. Từ thư mục bất kỳ có thể truyền đường dẫn tuyệt đối tới script và puzzle.

CLI chỉ tự giải một puzzle, không mở cửa sổ, không chơi tương tác, không chạy uniqueness hoặc xuất CSV/benchmark. Mỗi accepted reveal in STEP, cell, verdict và clue vừa mở; cuối phiên in OUTCOME và số reveal. Không in model SAT hoặc clue chưa mở.

## Help và import check

~~~powershell
python Source/main.py --help
python Source/main.py --check
~~~

--help in hướng dẫn; --check chỉ import 16 module. Cả hai không mở GUI hoặc giải puzzle. --check không thay kiểm thử thuật toán hoặc thao tác GUI thật.

## Đường dẫn: GUI và CLI khác nhau

| Chế độ | Cách tìm file |
| --- | --- |
| GUI | Ưu tiên Source/data/puzzles nếu có; nếu không dùng data/puzzles ở gốc repo. Tên tương đối tìm trong thư mục puzzle này; Browse… cho phép chọn file ở vị trí khác. |
| CLI | --puzzle và --trace tương đối theo thư mục gọi lệnh, không theo vị trí script. Không tự dò/chọn puzzle mặc định. Có thể truyền đường dẫn tuyệt đối. |

## Tham số CLI, timeout và trace

- --puzzle PATH: chọn chế độ terminal tự giải một puzzle qua controller.iter_solve.
- --trace PATH: tùy chọn, trace v1 UTF-8, tạo thư mục cha. Không được trùng puzzle sau chuẩn hóa hoặc qua hard link. File trace đích có sẵn được exporter ghi lại.
- --sat-timeout SECONDS: tùy chọn, hữu hạn và dương; hạn cho **mỗi SAT call**, không phải toàn phiên. Bỏ qua nghĩa là không giới hạn. Tham số này chỉ cấu hình CLI, không cấu hình GUI.
- --trace/--sat-timeout yêu cầu --puzzle. --check không dùng cùng --puzzle/--trace/--sat-timeout. Tham số sai không được bỏ qua để mở GUI.

| Exit code | Ý nghĩa |
| --- | --- |
| 0 | SOLVED ở CLI; help/check thành công; hoặc GUI đóng bình thường |
| 1 | CLI STUCK/INCONSISTENT/TIMEOUT, lỗi I/O/load/chạy/xuất trace; hoặc lỗi khởi chạy GUI |
| 2 | Sai tham số CLI, gồm trace trùng file puzzle |

Lỗi chuẩn hóa/so sánh đường dẫn trả 1 trước load và không ghi trace. TIMEOUT/ERROR sau khi tạo controller vẫn xuất trace có được nếu yêu cầu, không replay SAT. Load thất bại trước khởi tạo không tạo trace giả. Lỗi xuất trace được báo riêng trên stderr và trả 1 dù vòng giải đã SOLVED; measurements chưa biết không được tạo số liệu thay thế.

## Chạy test

Từ gốc repo, PowerShell:

~~~powershell
$env:PYTHONPATH = (Resolve-Path Source).Path
python -m unittest discover -s tests -p 'test_gui_*.py' -v
python -m unittest discover -s tests -p 'test_cli.py' -v
python -m unittest discover -s tests -p 'test_*.py' -q
~~~

Hoặc chuyển vào Source rồi chạy python -m unittest discover -s ../tests -p 'test_*.py' -q, không cần đặt PYTHONPATH. GUI tests cần desktop/Tcl-Tk để tạo cửa sổ. Test điều hướng mặc định patch launch để không treo chờ đóng cửa sổ; test CLI giải bằng module thật và kiểm tra không tạo Tk. Test GUI không thay bước nghiệm thu hiển thị/thao tác trực tiếp.

## Dữ liệu và đóng gói

Repo giữ tám puzzle trong `data/puzzles/`. Bộ nộp dùng đúng sáu màn theo [submission.txt](../data/puzzles/submission.txt), mỗi cỡ 3×3, 4×4 và 5×5 có hai màn. Trong ZIP, danh sách và sáu file JSON nằm ở `Source/data/puzzles/`.

Kết quả `official-v2` và lệnh tái lập nằm trong [tài liệu thực nghiệm](../experiments/README.md). Xem [báo cáo và gói nộp](../report/README.md) để biết phiên bản dùng đóng gói và phạm vi kiểm tra sau khi giải nén.
