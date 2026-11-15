# Bàn giao Task A cho nhóm

Tài liệu ngắn để nối phần của Quỳnh với B/C/D/E. Chi tiết hợp đồng và lifecycle nằm trong [architecture.md](architecture.md). Đây không phải xác nhận toàn hệ thống đã chạy được.

## Trạng thái và thứ tự đưa lên main

Phần làm độc lập đã có: mapping/kiểu dữ liệu dùng chung, LogicAgent, controller, phiên trace và xuất JSON. Encoder/DPLL/Engine đã merge và nghiệm thu với Agent/controller thật; GUI đã có trong PR #9 và đang ghép tại nhánh codex/integrate-gui-cli, chưa merge main. Chưa suy ra tiến độ trên máy/nhánh riêng của thành viên.

Các nhánh Task A phụ thuộc theo thứ tự:

1. feature/task-a-contracts: hợp đồng A0 và mapping — đã merge qua PR #2.
2. feature/logic-agent: Agent, kế thừa A0 — đã merge qua PR #3.
3. feature/game-controller: controller, tài liệu bàn giao và báo cáo nguồn, kế thừa Agent — đã merge qua PR #4.

PR #4 controller, #5 Engine, #7 DPLL và #6 Encoder đã merge; Task A production/CLI đã merge qua PR #8 tại c225a54. Bản tích hợp ghép PR #9 head 8fee570 với main c225a54 được chuẩn bị trên codex/integrate-gui-cli để cập nhật feature/gui; chờ người dùng review/merge PR #9. Đối chiếu diff của nhánh trước khi sử dụng phần bổ sung này.

## Vinh — SAT solver

- Giữ solve(cnf, assumptions=(), *, timeout_seconds=None) → SatResult.
- Dùng CNF/SatResult/SolverStats hiện có, không tạo bản class cùng tên ở nơi khác.
- SAT phải có model đầy đủ; UNSAT không có model. Agent dựa vào SAT/UNSAT để kiểm tra hệ quả, không đọc một model làm verdict.
- Không mutate CNF, không giữ assumptions qua lần gọi sau. Biến phụ cũng phải có trong model đầy đủ.
- Hết hạn raise SolverTimeoutError(partial_stats); Agent sẽ gắn lịch sử queries và caller. Không chuyển timeout thành UNSAT.
- Quy tắc đếm nằm trong [experiments/README.md](../experiments/README.md). Không dùng số đo của oracle test làm benchmark DPLL.

Nghiệm thu trước khi ghép: CNF rỗng, clause rỗng, SAT/UNSAT nhỏ, quay lui, assumptions mâu thuẫn, model đầy đủ, timeout có stats và gọi lặp không nhiễm state.

## Triệu — Encoder và semantics

- Dùng ordered_cells/cell_to_variable/variable_to_cell từ core/variables.py; không đánh số lại theo thứ tự input.
- encode_public_state(state) → CNF: đúng N*N primary IDs, auxiliary sau đó, chỉ revealed clues và known verdicts.
- encode_clues(...) dùng lại cho kiểm định offline; không thêm hidden solution để ép nghiệm.
- Dữ liệu cấu trúc xem [puzzle README](../data/puzzles/README.md). Core phải validate khi được gọi trực tiếp, không chỉ tin loader.
- Semantics độc lập với Encoder/SAT. Với auxiliary, kiểm tra tồn tại phép gán phụ tương ứng từng assignment primary.

Nghiệm thu chung: public state đầu của demo_3x3_chain cho công thức tương đương (-1) ∧ (1 ∨ 2) ∧ (-1 ∨ -2), primary_count=9. Không dùng file reference trong tests để thay Encoder runtime. Thứ tự clause không bắt buộc giống reference.

## Phúc — Engine và thí nghiệm

Wiring production đã nghiệm thu:

```python
agent = LogicAgent()
engine = GameEngine(puzzle, classify_public=agent.classify)
controller = GameController(engine, agent, puzzle_id=puzzle.id)
```

Đây là wiring production đang được terminal sử dụng; không có fallback bằng oracle.

- public_state() trả PublicState bằng tuple, phủ đủ metadata nhân vật, không chứa Card/Puzzle hoặc hidden fields. Có thể dùng validate_public_state để kiểm tra hình dạng; nó không thay validator clue/puzzle đầy đủ.
- submit phải phân loại lại snapshot mới với caller=QueryCaller.ENGINE. Đừng tin verdict được controller/UI gửi vào là proof sẵn.
- submit trả SubmissionResult(status, queries, revealed_clue), không trả enum đơn lẻ.
- ACCEPTED: đúng verdict đã nộp được thêm, clue cũ giữ nguyên, thêm đúng một clue mới khớp result.revealed_clue. Metadata bảng giữ ổn định.
- NOT_PROVABLE/CONTRADICTED/INCONSISTENT không chứa clue mới. Hai trạng thái từ chối không mutate game. Sai thao tác dùng InvalidActionError.
- Timeout từ classifier phải truyền nguyên ngữ cảnh ENGINE và không mutate game. Proof trái đáp án lưu sẵn là lỗi dữ liệu/hệ thống, không phải cơ hội mở thẻ theo đáp án bí mật.
- Restart khôi phục cả status và clue mở ban đầu, không chỉ xóa màu trên GUI.

Runner dùng controller.iter_solve, không viết vòng giải khác. Ghi số liệu từ các queries trong trace.steps và trace.final_queries đúng một lần; đừng cộng lại error.stats khi nó đã nằm trong query TIMEOUT cuối. Trace outcome ERROR có thể thiếu measurements ở lỗi bất ngờ; số chưa biết để trống, không báo tổng từng phần thành tổng đầy đủ.

Nghiệm thu Engine thật: đoán C1 CRIMINAL lúc đầu phải NOT_PROVABLE, B1 INNOCENT phải CONTRADICTED; snapshot không đổi sau cả hai. B1 CRIMINAL được ACCEPTED và mở đúng clue_B1.

## Thái — GUI

| Thao tác | Cách gọi |
| --- | --- |
| Chơi thủ công | engine.submit(cell, verdict), đọc result.status |
| Hint | controller.hint(), không tự submit theo gợi ý |
| Bắt đầu tự giải sau thao tác thủ công | controller.start_session() trước khi tạo iterator mới |
| Tự giải | Duyệt controller.iter_solve(); có cả FORCED và terminal decision cuối |
| Restart | controller.restart(), không gọi Engine.restart riêng khi controller đang giữ phiên |
| Lịch sử | Đọc controller.trace.steps, không sửa trace |
| Xuất JSON | controller.export_trace(path); tạo thư mục cha trước nếu cần |
| Load puzzle khác | Tạo candidate Engine/controller mới, chỉ thay UI sau khi load/khởi tạo thành công |

Iterator không tự tạo thread hoặc delay; widget chỉ cập nhật ở main thread. Giữ một lượt Auto Solve hoạt động, vô hiệu manual/Load/Restart trong khi worker đang xử lý bước. Controller có khóa không chờ, thao tác chồng sẽ nhận InvalidActionError thay vì làm GUI block.

Ngừng lấy phần tử iterator là pause. Restart/start_session làm iterator cũ hết hiệu lực; không tiếp tục dùng nó trong phiên mới. Hint không được gộp queries vào số liệu phiên Auto Solve.

Phân biệt: UNKNOWN là trạng thái nhân vật; STUCK là phiên không có bước; INCONSISTENT là KB mâu thuẫn; TIMEOUT/ERROR là sự cố vận hành. Hiển thị lỗi và cho Restart/phiên mới phù hợp, không đổi chúng thành kết luận vô tội.

## Các cổng nghiệm thu A7 — cập nhật 14/11/2026

- [x] B/C: Encoder + DPLL thật cho SAT(KB), UNSAT(KB ∧ -2) ở snapshot đầu.
- [x] A/B/C: Agent thật chỉ forced B1 ở đầu; các ô khác UNKNOWN.
- [x] D: Loader/Engine thật vượt kiểm thử public boundary, từ chối, accepted và Restart.
- [x] A/B/C/D: demo 3×3 mở B1 → C1 → A2 → B2 → C2 → A3 → B3 → C3 bằng các module thật.
- [x] B/D: uniqueness full clue set được kiểm tra riêng, không ép hidden labels.
- [ ] A/E: GUI manual/Hint/Auto Solve/highlight và xử lý trạng thái/lỗi.
- [ ] D: runner thống kê thật, cùng dataset/cấu hình, failure và timeout giữ trong kết quả.
- [ ] Cả nhóm: chạy từ môi trường mới, báo cáo/PDF/video và gói nộp.

Không đánh dấu những ô trên chỉ vì test oracle/scripted ports đã pass. Các bộ test độc lập nằm trong [tests/README.md](../tests/README.md).

## Phần báo cáo Task A

Bản nguồn tại [report/task-a.md](../report/task-a.md). Quỳnh có thể đưa nội dung kiến trúc, entailment, giả mã, trace và kiểm thử vào báo cáo chung. Chương DPLL/CNF/uniqueness/GUI/thí nghiệm vẫn do người phụ trách viết. Đã cập nhật kết quả chức năng terminal thật của A7 lõi. Ảnh GUI, benchmark và bài báo cáo toàn nhóm còn chờ; không dùng scripted results làm số liệu thực nghiệm.


## Checklist giao tiếp còn chờ — không triển khai thay B/D/E

- [ ] Thái: manual gọi engine.submit; Hint gọi controller.hint và không reveal. Auto Solve dùng duy nhất controller.iter_solve.
- [ ] Thái: sau manual gọi start_session trước auto; Restart qua controller; Load tạo candidate Engine/controller mới, chỉ thay UI sau khi load thành công.
- [ ] Thái: widget ở main thread, khóa thao tác ngoài controller khi worker chạy; bỏ kết quả/iterator phiên cũ; hiển thị riêng STUCK/INCONSISTENT/TIMEOUT/ERROR và highlight cả hai mở rộng.
- [ ] Phúc: runner dùng cùng controller; cộng queries trong steps và final_queries đúng một lần, không cộng lại stats timeout hoặc queries Hint.
- [ ] Phúc/Vinh: uniqueness offline dùng full clues, không hidden labels; khi timeout đọc completed_results và partial stats riêng; không gộp vào gameplay trace.
- [ ] Phúc: xử lý giới hạn toàn phiên bằng thời gian còn lại cho SAT call nếu có; CLI hiện chỉ có hạn mỗi call. Số liệu chưa biết để trống, giữ failures/timeouts.
- [ ] Quỳnh: nghiệm thu GUI/runner sau bàn giao rồi cập nhật báo cáo/gói nộp.

Để tự kiểm tra trước bàn giao: chạy test_production_integration.py và test_cli.py, hoặc CLI một puzzle với --trace. Không cần GUI để kiểm tra wiring lõi.
