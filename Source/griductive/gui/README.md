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
| `app.py` | Tạo cửa sổ Tkinter, điều phối thao tác, lật thẻ công khai và cửa sổ đọc clue đầy đủ. Hàm `launch()` mở GUI. |
| `board_view.py` | Vẽ bàn cờ, hai mặt của thẻ đã mở, lựa chọn ô, vùng clue và dấu hiệu Hint. |
| `card_widget.py` | Dựng từng thẻ với kiểu chữ riêng cho tọa độ, tên, nghề, verdict và nội dung clue; tự chuyển sang bố cục gọn khi ô nhỏ (như bàn 5×5), giữ thao tác chuột/bàn phím. |
| `presentation.py` | Chuyển `PublicState` thành nội dung hiển thị, định dạng clue và xác định các ô được clue nhắc tới. |
| `session.py` | Xác định đường dẫn puzzle, tải dữ liệu và tạo phiên Engine–Agent–Controller; chuyển lỗi Load thành thông báo an toàn. |
| `trace_view.py` | Định dạng trace công khai của controller để hiển thị trong giao diện. |
| `theme.py` | Định nghĩa bảng màu Light/Dark cho panel, thẻ, nút, trace và hộp thoại. |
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
   Công tắc `Dark mode` trên thanh công cụ đổi màu giao diện ngay trong phiên chơi; Light là mặc định.
2. Chọn thẻ chưa mở để xem nhân vật và nộp verdict; thẻ này vẫn hiển thị `UNKNOWN` và không có mặt clue. Nhấn thẻ đã mở để lật giữa mặt nhân vật và mặt clue công khai, đồng thời tô sáng các ô liên quan. Mặt clue có ID, loại và hiện đầy đủ câu gợi ý khi còn chỗ; nếu câu quá dài, dùng `Read full clue` trên thẻ để đọc đầy đủ. Với bàn 5×5 hoặc cửa sổ hẹp, thẻ tự dùng khoảng đệm và cỡ chữ gọn hơn; khi mở rộng cửa sổ, thẻ trở lại kiểu chữ thông thường.
3. Với thẻ chưa mở, nhấn `Criminal` hoặc `Innocent` để nộp phán quyết. Nếu được chấp nhận, thẻ mở và hiện clue mới ngay, **không có popup**; bước `ACCEPTED` vẫn được ghi trong `Deduction trace`. Nếu chưa chứng minh được, bị bác bỏ hoặc tri thức mâu thuẫn, cửa sổ thông báo xuất hiện; đóng bằng `Close` hoặc Escape. Các trường hợp bị từ chối không đổi bàn cờ và không có thông báo trùng ở dòng trạng thái.
4. Nhấn `Hint` để xem một bước có thể chứng minh mà không mở thẻ. Kết quả hiện trong khung màu hổ phách ngay dưới các nút Solver controls, đồng thời ô gợi ý có viền cùng màu; không hiện ở dòng trạng thái dưới cửa sổ. Khung giữ gợi ý đến khi verdict được chấp nhận, Load thành công, Restart hoặc Auto Solve. Nhấn `Auto Solve` để Agent giải và cập nhật bàn cờ từng bước. `Restart` đưa puzzle về trạng thái ban đầu.
5. Cột phải xếp `Selected character` → `Solver controls` → `Solver Metrics` → `Deduction trace`. Dòng `Summary` ở đầu trace chỉ hiển thị kết quả hiện tại và số thẻ đã mở; `Agent steps` và `SAT calls` chỉ xuất hiện trong `Solver Metrics` để tránh lặp số liệu. Log ngay bên dưới hiển thị lịch sử chung: từng verdict thủ công và bước Auto Solve có số thứ tự, kết quả, số SAT queries, phép kiểm tra quyết định và clue mới nếu được chấp nhận. Danh sách từng query được ẩn mặc định; bật `Show SAT details` để xem assumptions, kết quả và stats của chúng. `Export Agent trace` lưu **controller trace của Auto Solve** với toàn bộ query thành JSON; lịch sử thủ công đang hiển thị trong GUI không nằm trong file này. Phán quyết thủ công có thể tăng số thẻ mở nhưng không cộng vào `Solver Metrics`; `Hint` không thêm query vào controller trace.
6. Khối `Solver Metrics` ngay dưới `Solver controls` chỉ ghi số liệu **lượt Auto Solve gần nhất**: kết quả và sáu chỉ số trong lưới 3×2 gồm Agent steps, SAT calls, Total SAT time, decisions, propagations, backtracks. Manual/Hint không cộng vào khối này. Khi bắt đầu Auto Solve mới, số liệu cũ được thay bằng trạng thái đang chạy; Load/Restart xóa lượt cũ. `Total SAT time` hiển thị bằng mili giây và là tổng thời gian các lần gọi DPLL, không phải thời gian toàn lượt benchmark chính thức của runner thí nghiệm.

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
