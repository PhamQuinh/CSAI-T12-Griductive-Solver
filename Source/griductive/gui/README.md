# Giao diện Griductive Solver

## Giới thiệu

Đây là giao diện desktop viết bằng Tkinter cho trò chơi Griductive Solver. Người chơi tải một puzzle, xem bàn cờ và các clue đã mở, chọn ô để nộp phán quyết `Criminal` hoặc `Innocent`, yêu cầu `Hint` hoặc dùng `Auto Solve`. Giao diện cập nhật bàn cờ sau mỗi bước giải và cho phép xem, xuất trace suy luận. Các phán quyết và gợi ý được xử lý bởi Engine, Agent, Encoder và DPLL của dự án; giao diện chỉ hiển thị thông tin công khai.


## Môi trường tối thiểu

- Python **3.11 trở lên**, có **Tkinter/Tcl-Tk** và môi trường desktop để mở cửa sổ.
- Không cần cài thêm thư viện Python bên ngoài cho GUI; Tkinter đi kèm bản cài Python có Tcl/Tk, không cài bằng `pip install tkinter`. Xem thêm [`Source/requirements.txt`](../../requirements.txt).
- Có mã nguồn trong `Source/` và ít nhất một file puzzle JSON. Puzzle mẫu nằm tại `data/puzzles/` ở gốc dự án. Khi có `Source/data/puzzles/`, ứng dụng ưu tiên thư mục đó.

Kiểm tra interpreter và Tkinter trước khi chạy:

```text
python --version
python -m tkinter
```

Lệnh thứ hai mở một cửa sổ Tk nhỏ; đóng cửa sổ này trước khi chạy game. Nếu `python --version` thấp hơn 3.11, hãy chọn một interpreter phù hợp cho terminal. Không cần tạo môi trường ảo nếu bản Python đang dùng đã đáp ứng các yêu cầu trên.

## Các file trong thư mục `gui/`

| File | Vai trò |
| --- | --- |
| `__init__.py` | Đánh dấu `griductive.gui` là package Python. |
| `app.py` | Tạo cửa sổ Tkinter, bố trí các khu vực và điều phối thao tác của người dùng. Hàm `launch()` mở GUI. |
| `board_view.py` | Vẽ bàn cờ, trạng thái thẻ, lựa chọn ô, vùng clue và dấu hiệu Hint. |
| `presentation.py` | Chuyển `PublicState` thành nội dung hiển thị, định dạng clue và xác định các ô được clue nhắc tới. |
| `session.py` | Xác định đường dẫn puzzle, tải dữ liệu và tạo phiên Engine–Agent–Controller; chuyển lỗi Load thành thông báo an toàn. |
| `trace_view.py` | Định dạng trace công khai của controller để hiển thị trong giao diện. |
| `worker.py` | Chạy tác vụ tính toán ngoài luồng Tk, chuyển kết quả về luồng giao diện và loại bỏ kết quả từ phiên cũ. |
| `README.md` | Tài liệu hướng dẫn này. |

## Chạy GUI

Mở terminal tại **thư mục gốc dự án** và chạy:

```text
python Source/main.py
```

Nếu terminal đang ở thư mục `Source`:

```text
python main.py
```

`main.py` là điểm khởi chạy chính. Lệnh `python Source/main.py --check` chỉ kiểm tra import và **không** mở giao diện.

Trong cửa sổ game:

1. Dùng `Browse…` để chọn puzzle JSON, hoặc nhập tên file mẫu như `demo_3x3_chain.json`, rồi nhấn `Load`. Tên file tương đối được tìm trong thư mục puzzle; đường dẫn tuyệt đối có thể trỏ tới file ở nơi khác.
2. Chọn một thẻ để xem tên, nghề và verdict đã công khai. Chọn một clue trong `Revealed clues` để đọc nội dung và tô sáng các ô liên quan. Thẻ chưa mở vẫn hiển thị `UNKNOWN`.
3. Với thẻ chưa mở, nhấn `Criminal` hoặc `Innocent` để nộp phán quyết. Phán quyết chỉ mở thẻ và clue mới khi được chứng minh và chấp nhận; các trường hợp bị từ chối không đổi bàn cờ.
4. Nhấn `Hint` để xem một bước có thể chứng minh mà không mở thẻ. Nhấn `Auto Solve` để Agent giải và cập nhật bàn cờ từng bước. `Restart` đưa puzzle về trạng thái ban đầu.
5. Mở `Expand log` để xem trace suy luận; dùng `Export trace` để lưu trace công khai thành file JSON.

Nếu `Load` thất bại, phiên game đang chơi vẫn được giữ nguyên. Khi sao chép ứng dụng sang thư mục khác, hãy mang theo mã nguồn trong `Source/` và dữ liệu puzzle JSON; không cần thư mục `.git`.

## Chạy test

Chuyển vào thư mục `Source` rồi chạy test bằng Python 3.11+ có Tcl/Tk. Tại đây Python tìm được package `griductive` mà không cần đặt `PYTHONPATH`. Các test GUI cần môi trường desktop có thể tạo cửa sổ Tk.

**PowerShell (Windows):**

```powershell
cd Source
python -m unittest discover -s ..\tests -p 'test_gui_*.py' -v
```

**Bash (Linux/macOS):**

```bash
cd Source
python3 -m unittest discover -s ../tests -p 'test_gui_*.py' -v
```

Các test GUI gồm:

| File | Nội dung chính |
| --- | --- |
| `tests/test_gui_presentation.py` | Định dạng thẻ/clue và xác định vùng highlight từ dữ liệu công khai. |
| `tests/test_gui_app.py` | Load/Restart, thao tác chơi, Hint, Auto Solve, trace/export và điểm khởi chạy. |
| `tests/test_gui_worker.py` | Tính phản hồi của Tk, khóa thao tác chồng, cập nhật đúng luồng và xử lý kết quả phiên cũ. |
