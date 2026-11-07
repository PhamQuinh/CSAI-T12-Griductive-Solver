# Griductive Solver

Đồ án 2 môn Cơ sở Trí tuệ nhân tạo, HCMUS. Xây dựng game suy luận Griductive với logic mệnh đề, mã hóa CNF và DPLL tự cài đặt.

## Trạng thái

Hiện tại là **bộ khung**, chưa có game chơi được. Các thuật toán chưa triển khai chủ động báo `NotImplementedError`; không trả kết quả giả. Lệnh kiểm tra bên dưới chỉ xác nhận các module import được, không kiểm chứng thuật toán.

## Chạy từ thư mục gốc

Yêu cầu Python 3.11 trở lên. Bộ khung chưa cần thư viện bên ngoài.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Source/requirements.txt
.\.venv\Scripts\python.exe Source/main.py --check
```

Hoặc kiểm tra nhanh với Python có sẵn:

```powershell
python Source/main.py --check
```

GUI desktop bằng Tkinter là hướng dự kiến, chưa triển khai. Không dùng thư viện SAT thay thế thuật toán DPLL bắt buộc.

## Cấu trúc

```text
Source/
  main.py                  Điểm khởi chạy
  requirements.txt
  griductive/
    core/                  Kiểu dữ liệu công khai, manh mối và vùng
    game/                  Puzzle đầy đủ, tải dữ liệu và GameEngine
    logic/                 CNF, mã hóa, kiểm tra ngữ nghĩa, duy nhất
    sat/                   DPLL và thống kê SAT
    agent/                 Phân loại bằng entailment và nhật ký suy luận
    gui/                   Giao diện desktop
data/puzzles/              Puzzle JSON, chưa có màn hợp lệ
tests/                     Kế hoạch kiểm thử độc lập
experiments/results/       Kết quả thí nghiệm có chọn lọc
docs/                      Kiến trúc, lộ trình, phân công, ghi nhận AI
report/                    Nguồn báo cáo và kịch bản video
```

Đọc [kiến trúc](docs/architecture.md), [lộ trình](docs/roadmap.md) và [quy ước cộng tác](CONTRIBUTING.md) trước khi triển khai.

## Quy tắc cốt lõi

- Logic Agent chỉ nhận `PublicState`; không nhận puzzle, đáp án hay manh mối chưa mở.
- Chỉ chấp nhận kết luận được chứng minh từ KB hiện tại. Đoán trúng vẫn bị từ chối nếu chưa chứng minh được.
- Kiểm tra KB nhất quán trước khi kiểm tra hệ quả logic.
- `UNKNOWN` khác `INCONSISTENT`; không còn bước chứng minh được thì dừng.
- Tính duy nhất được kiểm tra riêng trên toàn bộ manh mối, không ép bằng đáp án bí mật.
- Hai mở rộng dự kiến: chẵn/lẻ và vùng hàng xóm chung; cần chốt trước khi cài đặt.

## Tài liệu đề và bài nộp

File Word yêu cầu gốc được giữ tại máy và bỏ qua bởi Git. Thành viên cần có bản đề của lớp để đối chiếu. Khi nộp, đóng gói `Source/`, dữ liệu cần chạy và `Report.pdf` theo hướng dẫn của thầy; thêm link video Google Drive trong báo cáo. Repo hiện chưa phải gói nộp hoàn chỉnh.
