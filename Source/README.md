# Hướng dẫn chạy Griductive Solver

Griductive Solver là ứng dụng desktop viết bằng Tkinter. Giao diện cho phép tải puzzle JSON, xem bàn cờ và các clue đã mở, nộp phán quyết thủ công, dùng `Hint` hoặc `Auto Solve`, xem và xuất trace suy luận. Hướng dẫn sử dụng các nút nằm trong [README của GUI](griductive/gui/README.md).

## Yêu cầu môi trường

- Python **3.11 trở lên**, có Tkinter/Tcl-Tk và môi trường desktop để mở cửa sổ.
- Chương trình hiện chỉ dùng thư viện chuẩn; không có package runtime cần cài bằng pip. Tkinter không được cài bằng `pip install tkinter`.
- Có mã nguồn trong `Source/` và file puzzle JSON trong thư mục dữ liệu.

Có thể kiểm tra Python và Tkinter bằng `python --version` và `python -m tkinter`. Lệnh thứ hai mở một cửa sổ thử Tk; đóng cửa sổ đó trước khi chạy ứng dụng. Đảm bảo lệnh `python` trong **terminal đang dùng** trỏ tới Python 3.11 trở lên.

## Chạy ứng dụng

Từ **thư mục gốc dự án**:

```text
python Source/main.py
```

Hoặc từ thư mục `Source`:

```text
python main.py
```

Lệnh trên mở GUI thật. Để chỉ kiểm tra các module có import được mà không mở cửa sổ, chạy `python Source/main.py --check` từ gốc dự án hoặc `python main.py --check` từ `Source`. `--check` không thay thế việc thử chức năng của game.

Trong GUI, chọn file JSON bằng `Browse…` hoặc nhập tên puzzle mẫu như `demo_3x3_chain.json`, rồi nhấn `Load`. Sau đó có thể chọn thẻ để nộp `Criminal`/`Innocent`, dùng `Hint`, `Auto Solve`, `Restart`, mở `Expand log` và lưu `Export trace`. Nhãn và thông báo trong ứng dụng dùng tiếng Anh.

## Dữ liệu puzzle

Các puzzle mẫu của repo nằm tại `data/puzzles/` ở gốc dự án. Nếu có thư mục `Source/data/puzzles/`, ứng dụng ưu tiên thư mục này. Tên file tương đối được tìm trong thư mục puzzle đã chọn theo quy tắc đó; `Browse…` cho phép chọn file JSON ở vị trí khác. Khi sao chép mã nguồn sang nơi khác, mang theo dữ liệu puzzle cần dùng. Không cần thư mục `.git` để chạy ứng dụng.

## Chạy test

Từ thư mục gốc dự án, chuyển vào `Source` để Python tìm được package `griductive` mà không phải đặt `PYTHONPATH`:

```text
cd Source
python -m unittest discover -s ../tests -p 'test_gui_*.py' -v
python -m unittest discover -s ../tests -p 'test_*.py' -q
```

Lệnh đầu chạy các test GUI; lệnh sau chạy toàn bộ test của dự án. Test GUI cần môi trường desktop có thể tạo cửa sổ Tk. Xem [README của GUI](griductive/gui/README.md) để biết vai trò từng file và phạm vi kiểm thử.
