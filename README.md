# CSAI T12 - Griductive Solver

Đồ án 2 môn Cơ sở Trí tuệ nhân tạo tại HCMUS. Griductive Solver có giao diện Tkinter để chơi hoặc tự giải. Nhóm dùng logic mệnh đề, CNF và bộ giải DPLL tự cài đặt để chỉ mở thẻ khi chứng minh được verdict từ thông tin công khai.

## Chạy nhanh

Dùng Python 3.11 trở lên. GUI cần Tkinter/Tcl-Tk và môi trường desktop. Chương trình chỉ dùng thư viện chuẩn.

Từ thư mục gốc repo:

~~~powershell
python Source/main.py --check
python Source/main.py
~~~

Để tự giải bằng CLI và xuất trace:

~~~powershell
python Source/main.py --puzzle data/puzzles/demo_3x3_chain.json --trace outputs/demo-trace.json --sat-timeout 5
~~~

Xem cách chạy từ thư mục khác, cách chạy test và đường dẫn trong ZIP tại [hướng dẫn GUI và CLI](Source/README.md).

## Bộ nộp và kết quả

Repo có tám puzzle. Bộ nộp gồm hai màn 3×3, hai màn 4×4 và hai màn 5×5 theo [danh sách submission.txt](data/puzzles/submission.txt). Hai màn còn lại phục vụ kiểm thử nội bộ.

Lượt đo `official-v2` ghi nhận **6/6 SOLVED** khi giải tuần tự và **6/6 UNIQUE** khi kiểm định offline trên toàn bộ clue. Mã nguồn tại thời điểm đo là commit sạch `c96422f`. [Kết quả gameplay](experiments/results/results.csv) · [Kiểm định nghiệm duy nhất](experiments/results/uniqueness.csv) · [Metadata lần đo](experiments/results/run_metadata.json)

Báo cáo và video đã hoàn thành. ZIP cuối chứa `Report.pdf` và `Source/` cùng đúng sáu JSON theo manifest. Nhóm đã kiểm thử ZIP sau khi giải nén từ source `8ffdc74`. [Báo cáo, video và cấu trúc gói nộp](report/README.md) · [Khai báo AI của nhóm](docs/ai-usage.md)

## Cấu trúc dự án

| Đường dẫn | Vai trò |
| --- | --- |
| [Source/main.py](Source/main.py) | Điểm khởi chạy GUI và CLI |
| [Source/griductive/](Source/griductive/) | Encoder CNF, DPLL, Agent, Engine, controller, trace và GUI |
| [data/puzzles/](data/puzzles/) | Puzzle JSON, schema và danh sách bộ nộp |
| [tests/](tests/) | Kiểm thử đơn vị, tích hợp, CLI và GUI |
| [experiments/](experiments/) | Runner, cách tái lập và số liệu chính thức |
| [docs/](docs/) và [report/](report/) | Kiến trúc, tài liệu nhóm và nguồn báo cáo thành phần |

## Quy tắc suy luận

- Agent và encoder chỉ dùng clue đã mở và verdict công khai. Mọi clue đã mở đều đúng, bất kể verdict của chủ thẻ.
- Agent kiểm tra KB nhất quán trước, rồi chứng minh verdict đúng trong mọi nghiệm. Engine kiểm tra lại trước khi mở thẻ. Hint giữ nguyên trạng thái.
- GUI và runner dùng chung vòng giải của controller. Bài toán hỗ trợ clue `PARITY` và vùng `COMMON_NEIGHBORS`.
- Kiểm định nghiệm duy nhất chạy offline trên toàn bộ clue. Clause chặn chỉ dùng biến chính.

## Thành viên

| Task | Thành viên | Phần chính |
| --- | --- | --- |
| A | Phạm Trường Quỳnh (nhóm trưởng) | Agent, controller, tích hợp và tổng hợp báo cáo |
| B | Nguyễn Tấn Vinh | DPLL và kiểm định nghiệm duy nhất |
| C | Thân Nguyễn Quang Triệu | Encoder, semantics và PARITY |
| D | Võ Gia Phúc | Engine, vùng, puzzle và thực nghiệm |
| E | Nguyễn Việt Thái | GUI, hướng dẫn chạy và video |

[Kiến trúc và hợp đồng giao tiếp](docs/architecture.md) · [Đóng góp](docs/contributions.md) · [Quy trình đóng góp](CONTRIBUTING.md)
