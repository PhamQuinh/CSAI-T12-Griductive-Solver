# Lộ trình theo yêu cầu đồ án

Ô đã đánh dấu là phần đã kiểm chứng trong phạm vi ghi rõ; ô trống là phần chưa nghiệm thu. Test độc lập không đồng nghĩa hệ thống thật đã hoàn thành. Kế hoạch hiện tại là [14 ngày](team-plan.md), phân công A–E theo năm thành viên đã chốt.

- [x] Chốt hợp đồng JSON, lỗi, SAT stats, trace và CSV; có sample chung và oracle độc lập.
- [x] Triển khai loader/validator, kiểm tra tham số và hợp đồng trong thuật toán thật.
- [x] Giải quyết ROW, COLUMN, NEIGHBORS, EXPLICIT theo thứ tự ổn định.
- [x] Viết semantic evaluator độc lập cho sáu clue bắt buộc.
- [x] A0: helper mapping row-major dùng chung, có kiểm tra và test.
- [x] A0: kiểu SubmissionResult, chữ ký PublicClassifier và ngữ cảnh queries khi timeout.
- [x] Tích hợp các hợp đồng A0 vào thuật toán Agent/Engine thật.
- [x] Viết encoder CNF tổng quát và thống kê biến/clause.
- [x] Tự viết DPLL: propagation, conflict, chọn biến ổn định, đệ quy, quay lui, nghiệm đầy đủ, thống kê.
- [x] A1–A3: Agent phân loại bằng entailment, chọn bước và xử lý consistency/timeout; đã kiểm thử độc lập.
- [x] Nghiệm thu Agent với Encoder/DPLL thật và public state của Engine thật.
- [x] A4–A6: controller Hint/Step/iter_solve, Restart, phiên và export trace; test bằng public-only scripted ports.
- [x] Ghép controller với Engine/Encoder/DPLL thật và nghiệm thu terminal, có CLI/trace.
- [ ] Ghép GUI/runner và nghiệm thu toàn ứng dụng.
- [x] Chuẩn bị [bàn giao Task A](task-a-handoff.md) và [bản nguồn chương báo cáo](../report/task-a.md).
- [x] Viết Engine, chấp nhận/từ chối theo proof, restart, public snapshot.
- [x] Chạy chuỗi điều phối 8 reveal của fixture 3×3 bằng scripted ports và kiểm tra trace.
- [x] Chạy vòng giải 3×3 với Encoder/DPLL/Engine thật trong terminal, ghi trace đầy đủ.
- [x] Kiểm tra duy nhất riêng trên toàn bộ clue.
- [x] PARITY và COMMON_NEIGHBORS ở tầng logic/vùng đã có test và puzzle; GUI/highlight còn chờ.
- [ ] GUI: bảng, tọa độ, tên/nghề, thẻ, hai verdict, highlight clue.
- [ ] GUI: Load, Restart, Hint, Auto Solve, phân biệt NOT_PROVABLE/CONTRADICTED.
- [x] Nhiều puzzle 3x3 và 4x4; 5x5 tùy chọn.
- [ ] Thí nghiệm, thống kê và nhận xét lỗi/timeout/hạn chế.
- [ ] Báo cáo PDF: phân công, mô hình, derivation CNF, thuật toán, thí nghiệm, tham khảo, phụ lục AI.
- [ ] Video 5–10 phút: chơi thủ công và tự giải, thuyết minh/phụ đề Việt hoặc Anh.
- [ ] Link Google Drive video xem được bằng cửa sổ ẩn danh, không dùng YouTube.
- [ ] Đóng gói MSSV, hướng dẫn chạy và requirements; kiểm tra giới hạn 20 MB.

Task A đã merge qua PR #8; checkpoint 14/11/2026: 205 test pass, sáu CLI run SOLVED, uniqueness offline riêng đều UNIQUE. Bản ghép GUI PR #9 đang ở nhánh codex/integrate-gui-cli; xem gui-integration-review.md để biết các kết quả mới và mục còn chờ. Chưa đánh dấu hoàn tất GUI/runner, thí nghiệm, PDF/video/gói nộp từ kết quả terminal.

## Chủ trì nghiệm thu theo rubric

| Mục của đề | Điểm | Người chủ trì | Mốc mục tiêu |
| --- | --- | --- | --- |
| Game và GUI | 10 | Phúc / Thái | Ngày 7–9 |
| Logic và CNF | 10 | Triệu | Core ngày 5; mở rộng ngày 9 |
| DPLL | 10 | Vinh | Ngày 5–6 |
| Logic Agent | 20 | Quỳnh | Terminal ngày 6; đầy đủ ngày 9 |
| Thí nghiệm | 10 | Phúc, các bên hỗ trợ | Ngày 10–11 |
| Báo cáo | 30 | Mỗi người viết phần mình, Quỳnh tổng hợp | Nháp ngày 11; PDF ngày 12 |
| Video | 10 | Thái, cả nhóm hỗ trợ | Ngày 13 |

Nhóm có 5 thành viên. Ngày bắt đầu và deadline chính thức cần đối chiếu thông báo lớp; không suy ra hạn chính thức từ thời gian tạo repo. Ngày 14 dành dự phòng/nộp.
