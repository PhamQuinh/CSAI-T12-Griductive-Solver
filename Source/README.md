# Hướng dẫn chạy mã nguồn

Chưa có game GUI/DPLL chạy được. LogicAgent đã triển khai và có test độc lập bằng các dependency được truyền vào; DPLL/Encoder/Engine thật chưa hoàn thành. Controller cũng đã có triển khai độc lập với phiên trace/Hint/Step/iter_solve/Restart. Test oracle và scripted Engine không được dùng làm fallback trong chương trình. Python 3.11 trở lên; chưa cần package ngoài thư viện chuẩn. Không có lệnh giả để hiển thị một kết quả giải sẵn.

## Chạy từ gốc repo

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Source/requirements.txt
.\.venv\Scripts\python.exe Source/main.py --check
```

## Chạy khi đang ở Source

```powershell
python main.py --check
```

--check chỉ kiểm tra module import. Chạy `python main.py` hiện in hướng dẫn, chưa mở game. Thái cập nhật lệnh GUI, Load puzzle và kiểm tra Tkinter khi triển khai xong; Quỳnh quản lý main.py.

## Dữ liệu và bài nộp

Trong repo làm việc, puzzle nằm ở ../data/puzzles; đã có demo_3x3_chain.json, nhưng loader và GUI vẫn chưa triển khai. Loader/controller khi triển khai phải xử lý đường dẫn rõ ràng, không phụ thuộc ngẫu nhiên vào working directory.

Khi đóng gói nộp, đặt dữ liệu cần thiết trong Source/data/puzzles hoặc một vị trí đã được hướng dẫn, cập nhật đường dẫn và thử từ môi trường mới. Không chỉ copy mã nguồn mà bỏ dữ liệu.

Tài liệu dự án nằm trong README.md ở gốc và docs/. Hướng dẫn này sẽ được hoàn thiện theo các chức năng thực tế, không coi phần chưa triển khai là đã có.
