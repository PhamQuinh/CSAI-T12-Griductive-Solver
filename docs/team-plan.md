# Kế hoạch nhóm trong 14 ngày

Ngày 1 tính từ ngày nhóm bắt đầu; chưa chốt ngày bắt đầu hoặc hạn nộp chính thức trong tài liệu này. Các mốc là mục tiêu, chưa phải kết quả hoàn thành. Phân công A–E đã thống nhất, không còn giai đoạn tự chọn task.

## Phân công và đầu ra

| Task | Thành viên | Phần chịu trách nhiệm | Đầu ra nghiệm thu |
| --- | --- | --- | --- |
| A | Phạm Trường Quỳnh — Leader | Agent, controller, trace, tích hợp, tổng hợp báo cáo | Giải terminal theo reveal loop; GUI/experiments dùng chung vòng giải |
| B | Nguyễn Tấn Vinh | DPLL, thống kê SAT, uniqueness | Solver đúng theo oracle nhỏ; nghiệm đầy đủ; no solution/unique/multiple |
| C | Thân Nguyễn Quang Triệu | Tích hợp mapping chung, CNF, semantics, PARITY | Sáu clue tự mã hóa; evaluator độc lập; mở rộng có test và ví dụ |
| D | Võ Gia Phúc | Engine, loader, vùng, COMMON_NEIGHBORS, puzzle, experiments | Không lộ hidden data; submit/restart đúng; dataset đã kiểm định và số liệu |
| E | Nguyễn Việt Thái | GUI, hướng dẫn chạy, dependencies, video | Đủ controls, highlight, trace; chạy theo README từ môi trường mới |

Email và theo dõi kết quả thực tế: [contributions.md](contributions.md). Quyền sửa chính: [CONTRIBUTING.md](../CONTRIBUTING.md). Mỗi người viết code, kiểm thử và chương báo cáo của mình; leader biên tập, không viết thay mọi người.

## Phạm vi

- Python; GUI desktop dự kiến Tkinter; dữ liệu JSON.
- FACT, SAME, DIFFERENT, EXACTLY, AT_LEAST, AT_MOST; ROW, COLUMN, NEIGHBORS, EXPLICIT.
- Hai mở rộng PARITY và COMMON_NEIGHBORS đã có evaluator/encoding hoặc region resolver và test; nghiệm thu GUI/highlight còn chờ.
- No-guess, Load, Restart, Hint, Auto Solve, highlight, trace và uniqueness riêng.
- Mục tiêu nhóm: 3 màn 3×3, 3 màn 4×4 được kiểm định. Đây không phải số lượng thầy ấn định. 5×5 tùy chọn.
- Chưa làm tài khoản, database, NLP, triển khai online, bộ sinh puzzle tổng quát, animation cầu kỳ hoặc SAT nâng cao.

## Task A — Quỳnh

1. A0: chuẩn bị mapping chung, SubmissionResult, PublicClassifier và timeout query context; công bố hợp đồng trong architecture.md trước khi các phần tích hợp.
2. Kiểm tra SAT(KB) trước; phân loại mọi người chưa giải bằng giả sử hai phía.
3. Chọn verdict bắt buộc theo row-major; trả FORCED/SOLVED/STUCK/INCONSISTENT rõ ràng.
4. Hint không mutate; controller làm một bước, mở thẻ qua Engine, cập nhật KB và lặp cho Auto Solve.
5. Trace: step, active clue IDs, SAT queries, verdict, clue mới và stats.
6. Tích hợp terminal ngày 6, GUI ngày 7–8; tổng hợp báo cáo và kiểm tra gói nộp.

Nghiệm thu: Agent không nhận Puzzle/Card, không dùng một model làm proof; giải 3×3 theo quá trình mở thẻ và dừng đúng khi kẹt/mâu thuẫn.

Tiến độ kỹ thuật: A0 đã có hợp đồng và mapping; A1–A3 đã có dependency injection, classify/next_move và test oracle độc lập. A4–A6 đã có controller/Hint/phiên trace/Restart và test scripted reveal loop. Encoder/DPLL/Engine thật đã ghép với Agent/controller và nghiệm thu terminal sáu puzzle. Đợt hoàn thiện Task A có test production và CLI chạy lại được; GUI PR #9 đang được ghép với CLI và kiểm tra chung; runner còn chờ, không xem A7 toàn bộ đã hoàn thành.

Đã chuẩn bị [bàn giao theo người nhận](task-a-handoff.md) và [bản nguồn báo cáo A](../report/task-a.md). A7 lõi terminal đã đạt; A8 đã bổ sung kết quả chức năng thật. Còn chờ chốt nghiệm thu GUI PR #9, runner/thí nghiệm và nội dung báo cáo toàn nhóm; không dùng test doubles làm số liệu.

## Task B — Vinh

1. DPLL tự viết: unit propagation, conflict, chọn biến ổn định, branching/backtracking, model đầy đủ.
2. Assumptions không làm đổi CNF hoặc ảnh hưởng lời gọi sau.
3. Định nghĩa và ghi decisions, propagations, backtracks, runtime.
4. Uniqueness trên full clue CNF: tìm model, block biến chính, solve lại; không ép bằng hidden solution.
5. Test cả CNF rỗng, clause rỗng, nhánh phải quay lui và so sánh brute-force trên bài nhỏ.

Mốc: DPLL cơ bản ngày 5, tích hợp ngày 6, uniqueness/stats ngày 9. Vinh và Triệu review logic của nhau; phối hợp Phúc về số liệu runner.

## Task C — Triệu

1. Dùng core.variables do Quỳnh chuẩn bị ở A0, không đánh số lại theo thứ tự input. Quản lý auxiliary sau N*N và thống kê biến/clause.
2. Sáu encoder cơ bản, counting dùng tổ hợp; k=0/k=n và validation cả khi gọi Encoder trực tiếp.
3. encode_clues dùng chung; encode_public_state chỉ dùng revealed clues và known verdicts.
4. Evaluator trực tiếp không gọi CNF/SAT; đối chiếu assignment nhỏ.
5. PARITY đã triển khai chuỗi XOR với biến phụ, có kiểm tra từng cổng và cả chuỗi.

Mốc: core ngày 5, tích hợp ngày 6, PARITY ngày 9. Nghiệm thu: không có CNF viết tay riêng từng màn; với biến phụ, clue đúng tương đương tồn tại cách gán phụ thỏa CNF.

## Task D — Phúc

1. JSON/loader: kiểm tra ID, tọa độ, vùng, tham số, thứ tự tên và thẻ mở đầu; dùng evaluator của Triệu kiểm tra clue đúng dưới đáp án.
2. Bốn vùng cơ bản và COMMON_NEIGHBORS; không trùng ô, không tính tâm là hàng xóm; thứ tự ổn định.
3. Engine: public snapshot, submit, Restart. Tự kiểm tra proof từ snapshot hiện tại trước khi mutate; không chỉ tin verdict do GUI gửi.
4. NOT_PROVABLE/CONTRADICTED không đổi state hoặc mở clue. Proof ngược đáp án là lỗi dữ liệu/hệ thống.
5. Có puzzle tích hợp trước ngày 6; tập mục tiêu ngày 9; kiểm tra semantics, unique và giải tuần tự.
6. Runner dùng controller của A; ghi số liệu thật, failures/timeouts, cùng dataset nếu so sánh.

Nếu D quá tải, mỗi người hỗ trợ soạn một puzzle; Phúc chuẩn hóa và kiểm định. Fixture mâu thuẫn kiểm thử ở tầng logic, không làm yếu validator để nhận puzzle hỏng.

## Task E — Thái

1. Dựng GUI bằng public fixture song song, không chờ solver; bỏ đường chạy giả khi ghép thật.
2. Bảng, tọa độ, tên/nghề, status bằng chữ và màu, clue và hai verdict.
3. Load/Restart/Hint/Auto Solve, highlight cả vùng mở rộng, trace và trạng thái kết thúc.
4. Gọi Engine/controller, không tự viết Agent thứ hai hoặc đọc hidden solution để hiển thị.
5. Giữ GUI phản hồi; widget chỉ cập nhật ở main thread, không áp kết quả cũ sau Load/Restart.
6. README/requirements, thử cài mới, ảnh và video 5–10 phút; kiểm tra Drive bằng cửa sổ riêng tư.

Mốc: GUI mẫu ngày 5, tích hợp ngày 7–8, đủ phần mở rộng ngày 9, video/gói chạy ngày 13.

## Lịch 14 ngày

| Ngày | Đầu ra chung |
| --- | --- |
| 1–2 | Chốt schema JSON, PublicState, CNF, solver result, API và ownership; chuẩn bị input/output mẫu |
| 3–5 | Module nền tảng phát triển song song, có test độc lập; GUI từ public fixture |
| 6 | Terminal giải trọn một puzzle 3×3 theo reveal loop |
| 7–8 | GUI chơi thủ công và tự giải; Hint/Restart/highlight/trace hoạt động |
| 9 | Đủ hai mở rộng, uniqueness, tập puzzle; khóa phạm vi tính năng |
| 10–11 | Thí nghiệm, kiểm thử hệ thống, số liệu và báo cáo nháp đủ chương |
| 12 | Sửa lỗi, PDF hoàn chỉnh, diễn tập video |
| 13 | Video, kiểm tra môi trường mới và bản nộp hoàn chỉnh |
| 14 | Dự phòng và nộp trước hạn chính thức |

Nếu trễ mốc, bỏ 5×5, trang trí và heuristic; không bỏ sáu clue, hai mở rộng hay no-guess. Chủ module sửa lỗi của mình; leader điều phối.

## Báo cáo và review

Viết song song từ giai đoạn module; không đợi thí nghiệm mới bắt đầu.

| Nội dung | Viết chính | Review |
| --- | --- | --- |
| Kế hoạch, kiến trúc, Agent, reveal loop, tổng hợp | Quỳnh | Vinh / Phúc |
| DPLL, uniqueness, stats | Vinh | Triệu |
| Variables, semantics, CNF derivation, PARITY | Triệu | Vinh |
| Dữ liệu, vùng, Engine, thí nghiệm và hạn chế | Phúc | Quỳnh |
| GUI, hướng dẫn, hình và video | Thái | Phúc |

Mỗi người bổ sung nguồn và nội dung phụ lục cho phần mình. Video có lời/phụ đề Việt hoặc Anh, demo GUI/chơi thủ công/tự giải; nên thể hiện thêm từ chối verdict, highlight, Hint, Restart và trace. URL Drive nằm trong PDF, không dùng YouTube.

## Theo dõi

- PR nhỏ; cuối ngày báo đã xong / tiếp theo / blocker / link PR.
- Hoàn thành là chạy thật, test phù hợp, ghép đúng hợp đồng và có nội dung báo cáo; không chỉ import pass.
- Chưa ghi tỷ lệ hoàn thành khi chưa có bằng chứng. Không chia tỷ lệ hoàn thành thành mỗi người 20%.
- Checklist nằm ở roadmap.md. Biên bản Word có trong report/; không suy ra ngày họp từ thời gian tạo file.
