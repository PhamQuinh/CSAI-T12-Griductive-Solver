# CSAI T12 — Griductive Solver

Đồ án 2 môn Cơ sở Trí tuệ nhân tạo, HCMUS. Mục tiêu: game Griductive có GUI và bộ giải không đoán bằng logic mệnh đề, CNF và DPLL tự cài đặt.

Repo đích: [PhamQuinh/CSAI-T12-Griductive-Solver](https://github.com/PhamQuinh/CSAI-T12-Griductive-Solver).

## Trạng thái thực tế

Cập nhật 14/11/2026: phần lõi Encoder, DPLL, semantics, Engine, loader, Agent và controller đã tích hợp thật sau PR #4–#7. Sáu puzzle (3 màn 3×3, 3 màn 4×4) giải được qua terminal; uniqueness full clue set được kiểm tra offline riêng. PARITY và COMMON_NEIGHBORS đã có ở tầng logic/vùng.

Đợt hoàn thiện Task A trên base acbee5a có 205 test pass, gồm test production pipeline và CLI. Test oracle/scripted ports chỉ phục vụ kiểm thử độc lập, không phải fallback của chương trình. Phần Task A này đã merge qua PR #8 tại c225a54; bản ghép GUI mới được kiểm tra riêng, không gán kết quả mới cho commit cũ.

Bản tích hợp PR #9 ghép GUI của Thái với main, giữ cả GUI lẫn CLI; đang chờ người dùng review/merge PR trên GitHub. Runner thí nghiệm, số liệu hiệu năng, Report.pdf và video còn chờ. Xem docs/gui-integration-review.md để phân biệt test tự động với nghiệm thu GUI trực tiếp; --check chỉ kiểm tra import.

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

Phần A đã có [hướng dẫn bàn giao cho B/C/D/E](docs/task-a-handoff.md) và [bản nguồn chương báo cáo](report/task-a.md). Tài liệu bàn giao phân biệt nghiệm thu terminal production đã đạt với các cổng GUI/runner và bài nộp còn chờ.

Ngày 6: giải terminal; ngày 7–8: GUI tích hợp; ngày 9: đủ tính năng và hai mở rộng; ngày 11: số liệu/báo cáo nháp; ngày 13: bản nộp; ngày 14: dự phòng. Đây là mốc tương đối, chưa phải deadline chính thức của lớp.

## Chạy GUI hoặc terminal

Python 3.11 trở lên, dùng thư viện chuẩn. Dùng GUI cần Tkinter/Tcl-Tk và desktop; không cài Tkinter bằng pip.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r Source/requirements.txt
.\.venv\Scripts\python.exe Source/main.py --check
```

Chạy không tham số để mở GUI của Thái:

~~~powershell
python Source/main.py
~~~

Chạy terminal thật và xuất trace:

~~~powershell
python Source/main.py --puzzle data/puzzles/demo_3x3_chain.json --trace outputs/demo-trace.json --sat-timeout 5
~~~

Chạy không tham số mở GUI. --help in trợ giúp; --check kiểm tra import; cả hai không mở cửa sổ. CLI tự giải một puzzle, không chơi tương tác, không chạy uniqueness hoặc benchmark. Xem [Source/README.md](Source/README.md) để biết đường dẫn, exit code và timeout.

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

Dữ liệu có sáu puzzle 3×3/4×4. Tests gồm kiểm thử từng module, oracle/scripted ports độc lập, test_production_integration.py chạy toàn bộ lõi thật và test_cli.py kiểm tra entry point. Test GUI mới kiểm tra thao tác/worker/render với backend thật; nghiệm thu trực tiếp được ghi riêng trong docs/gui-integration-review.md. Chưa đo hiệu năng bằng runner.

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
