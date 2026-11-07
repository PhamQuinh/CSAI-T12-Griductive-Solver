# CSAI T12 — Griductive Solver

Đồ án 2 môn Cơ sở Trí tuệ nhân tạo, HCMUS. Mục tiêu: game Griductive có GUI và bộ giải không đoán bằng logic mệnh đề, CNF và DPLL tự cài đặt.

Repo đích: [PhamQuinh/CSAI-T12-Griductive-Solver](https://github.com/PhamQuinh/CSAI-T12-Griductive-Solver).

## Trạng thái thực tế

Dự án **chưa phải game chơi được**. LogicAgent đã có classify/next_move và kiểm thử độc lập; Encoder, DPLL, Engine và GUI vẫn còn `NotImplementedError`. Bộ quy ước chung đã được chốt ở tài liệu kiến trúc; đổi hợp đồng phải trao đổi với bên sử dụng.

A0 đã có mapping, kiểu kết quả submit và ngữ cảnh timeout. Agent dùng được các hàm mã hóa/SAT truyền vào; mặc định vẫn gọi entry point thật của Triệu/Vinh, không dùng test oracle làm fallback. Controller đã có Hint/Step/Auto Solve iterator, phiên trace và Restart; kiểm thử bằng public-only scripted Engine. Tích hợp game thật chưa hoàn thành.

`--check` chỉ kiểm tra import; không chứng minh thuật toán đúng. Đã có puzzle demo 3×3 được vét cạn kiểm chứng và bộ kiểm tra fixture/export trace. Chưa có số liệu thực nghiệm, báo cáo PDF hoặc video. Biên bản Word hiện có trong `report/`.

## Thành viên và tài liệu

| Task | Thành viên | Phần chính |
| --- | --- | --- |
| A | Phạm Trường Quỳnh — Leader | Agent, controller, tích hợp và tổng hợp báo cáo |
| B | Nguyễn Tấn Vinh | DPLL và uniqueness |
| C | Thân Nguyễn Quang Triệu | Encoder, semantics, PARITY |
| D | Võ Gia Phúc | Engine, vùng, puzzle và thí nghiệm |
| E | Nguyễn Việt Thái | GUI, hướng dẫn chạy và video |

Đọc theo thứ tự:

1. [Kế hoạch 14 ngày và đầu ra từng task](docs/team-plan.md).
2. [Kiến trúc và hợp đồng giao tiếp](docs/architecture.md).
3. [Quyền sửa file và cách gửi PR](CONTRIBUTING.md).
4. [Checklist đối chiếu đề](docs/roadmap.md).
5. [Thông tin thành viên và đóng góp](docs/contributions.md).

Phần A đã có [hướng dẫn bàn giao cho B/C/D/E](docs/task-a-handoff.md) và [bản nguồn chương báo cáo](report/task-a.md). Tài liệu bàn giao ghi rõ API mới chỉ dùng sau khi các nhánh liên quan được đưa lên và merge; test độc lập chưa thay cho nghiệm thu hệ thống thật.

Ngày 6: giải terminal; ngày 7–8: GUI tích hợp; ngày 9: đủ tính năng và hai mở rộng; ngày 11: số liệu/báo cáo nháp; ngày 13: bản nộp; ngày 14: dự phòng. Đây là mốc tương đối, chưa phải deadline chính thức của lớp.

## Chạy bộ khung

Python 3.11 trở lên; chưa có thư viện bên ngoài. Tkinter là GUI dự kiến, không cài bằng pip.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Source/requirements.txt
.\.venv\Scripts\python.exe Source/main.py --check
```

Kiểm tra nhanh: `python Source/main.py --check`. Chạy không có `--check` chỉ in hướng dẫn, chưa mở game. Xem [Source/README.md](Source/README.md) để chạy từ thư mục mã nguồn.

## Cấu trúc

```text
Source/
  main.py                     A — điểm khởi chạy
  README.md                   E — hướng dẫn chạy
  requirements.txt            E — dependencies
  griductive/
    core/                     A: models/errors/variables; D: regions
    sat/                      B — DPLL
    logic/                    C — CNF/encoder/semantics; B — uniqueness
    agent/                    A — entailment và trace
    application/              A — controller dùng chung
    game/                     D — puzzle, loader, Engine
    gui/                      E — giao diện
data/puzzles/                D — puzzle JSON
tests/                       Mỗi người kiểm thử phần mình
experiments/                 D — runner và kết quả
docs/                        Kế hoạch, kiến trúc, checklist, đóng góp
report/                      Biên bản, nguồn báo cáo và tài liệu video
```

Dữ liệu có demo_3x3_chain.json. Tests kiểm tra fixture, trace, mapping, biên dữ liệu, Agent với CNF/oracle độc lập và controller với scripted ports. Đây chưa phải kiểm chứng DPLL/Encoder/Engine thật hoặc game end-to-end.

## Quy tắc cốt lõi

- Khi chơi, Agent/Encoder chỉ nhận dữ kiện công khai. Không đọc hidden solution hoặc clue chưa mở.
- Kết luận phải đúng trong mọi model của KB. Đoán trúng chưa đủ chứng minh vẫn bị từ chối.
- Kiểm tra KB nhất quán trước; UNKNOWN khác INNOCENT và INCONSISTENT.
- Mọi clue được mở đều đúng, bất kể chủ thẻ là tội phạm hay vô tội.
- Engine kiểm tra verdict trước khi mở thẻ. Hint không đổi state. GUI và thí nghiệm dùng chung vòng giải.
- Uniqueness dùng full clue set theo đường offline, không ép bằng hidden solution; chỉ block biến chính.
- Sáu clue và hai mở rộng PARITY/COMMON_NEIGHBORS đều cần test và ví dụ thực tế.

## Bài nộp

File Word đề gốc giữ tại máy, được Git bỏ qua. Xem [report/README.md](report/README.md). Repo làm việc khác với gói nộp: khi đóng gói cần đưa dữ liệu chạy vào cùng `Source/`, cập nhật đường dẫn, thêm `Report.pdf` có link video và thử từ môi trường mới. Tên gói dùng MSSV; file lớn hơn 20 MB xử lý theo hướng dẫn đề.
