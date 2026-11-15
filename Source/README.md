# Hướng dẫn chạy Griductive Solver — GUI và CLI

Bản ghép PR #9 có GUI Tkinter của Thái và terminal tự giải của Task A trong cùng main.py. Cả hai dùng loader, Encoder/DPLL, Agent, Engine và controller production; không dùng test oracle làm fallback. Chạy không tham số mở GUI; truyền --puzzle chọn CLI. Xem [README của GUI](griductive/gui/README.md) để biết chức năng nút và kiến trúc giao diện.

## Yêu cầu môi trường

- Python **3.11 trở lên**; chương trình chỉ dùng thư viện chuẩn, không có package runtime cần cài qua pip.
- Dùng GUI cần Tkinter/Tcl-Tk và môi trường desktop. Tkinter không được cài bằng pip install tkinter. Có thể kiểm tra bằng python --version và python -m tkinter; lệnh sau mở cửa sổ thử Tk, đóng cửa sổ đó trước khi chạy game.
- Mang theo mã nguồn Source/ và các file puzzle JSON. Không cần .git để chạy ứng dụng.

Có thể tạo môi trường ảo từ gốc repo:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Source/requirements.txt
~~~

## Chạy GUI

Từ gốc repo:

~~~powershell
python Source/main.py
~~~

Hoặc từ thư mục Source:

~~~powershell
python main.py
~~~

Trong GUI, Browse… chọn file JSON hoặc nhập tên mẫu demo_3x3_chain.json rồi Load. Chọn thẻ, dùng Criminal/Innocent để submit; Hint chỉ gợi ý, Auto Solve tự mở từng bước qua controller, Restart phục hồi trạng thái đầu. Chọn revealed clue để highlight vùng, Expand log để xem trace, Export trace để lưu JSON. Nhãn/thông báo của GUI dùng tiếng Anh. Load thất bại giữ nguyên phiên cũ.

## Chạy CLI tự giải một puzzle

Từ gốc repo:

~~~powershell
python Source/main.py --puzzle data/puzzles/demo_3x3_chain.json --trace outputs/demo-trace.json --sat-timeout 5
~~~

Từ Source:

~~~powershell
python main.py --puzzle ../data/puzzles/demo_3x3_chain.json --trace ../outputs/demo-trace.json
~~~

Từ thư mục bất kỳ, dùng đường dẫn tuyệt đối tới script và dữ liệu (đổi ví dụ theo máy):

~~~powershell
python D:/CSAI/Project2_CSAI/Source/main.py --puzzle D:/CSAI/Project2_CSAI/data/puzzles/demo_3x3_chain.json
~~~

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

Repo phát triển có sáu puzzle ở data/puzzles cạnh Source. Khi đóng gói, copy dữ liệu vào Source/data/puzzles theo hướng dẫn nộp; GUI ưu tiên thư mục này, CLI cần được truyền đúng đường dẫn tương ứng. Thử từ thư mục mới, không chỉ copy code mà bỏ puzzle.

Runner/thí nghiệm của Phúc, số liệu benchmark, PDF/video và gói nộp cuối còn chờ. Xem README gốc, docs/task-a-handoff.md và report/task-a.md để phân biệt kết quả terminal đã có với phần nghiệm thu GUI mới.
