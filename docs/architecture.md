# Kiến trúc và hợp đồng giao tiếp

Đây là hợp đồng phiên bản đầu đã được chốt cho nhóm triển khai. Nó không khẳng định thuật toán đã chạy; các thuật toán chính vẫn báo NotImplementedError.

## Ranh giới dữ liệu

- GameEngine sở hữu Puzzle/Card với đáp án và clue ẩn. Loader/công cụ kiểm định offline được đọc chúng.
- PublicState chỉ có size, metadata nhân vật, revealed_clues và known_verdicts. Không chứa Puzzle/Card hoặc tham chiếu ngược đến Engine.
- LogicAgent chỉ nhận PublicState; không import game models hoặc truy cập hidden data. Encoder khi chơi cũng chỉ dùng public state.
- Controller giữ Engine và Agent nhưng chỉ truyền snapshot công khai sang Agent; không đọc trường private của Engine.
- GUI gọi Engine cho chơi thủ công, gọi controller cho Hint/Auto Solve. Runner thí nghiệm dùng cùng controller.

Luồng: GUI/controller → public_state → Agent → Encoder → DPLL → verdict → Engine.submit → cập nhật public state. Engine tự kiểm tra proof tại thời điểm submit, không dựa vào việc người gọi khẳng định đã chứng minh.

## Ownership

Quỳnh: Agent/controller/main và điều phối core/models; Vinh: DPLL/uniqueness; Triệu: CNF/encoding/semantics; Phúc: Engine/loader/regions/dataset/experiments; Thái: GUI/hướng dẫn/video. Xem CONTRIBUTING.md để tránh sửa chồng file.

## Hợp đồng hiện có

| Giao tiếp | Người làm | Cam kết khi triển khai |
| --- | --- | --- |
| resolve_region(region, size) → tuple ô | Phúc | Validate, không trùng, row-major; hàng xóm có đường chéo và loại tâm |
| evaluate_clue(clue, assignment, size) → bool | Triệu | Assignment đầy đủ; độc lập CNF/SAT |
| encode_clues(clues, size, known_verdicts) → CNF | Triệu | Encoder dùng chung, tham số hợp lệ, số biến rõ ràng |
| encode_public_state(state) → CNF | Triệu | Chỉ encode revealed clues + public verdicts |
| solve(cnf, assumptions) → SatResult | Vinh | SAT có model đầy đủ; không mutate input; thống kê mỗi lời gọi |
| classify(state) → Classification | Quỳnh | Kiểm tra consistency trước, đủ mọi cell chưa giải |
| next_move(state) → MoveDecision | Quỳnh | FORCED có cell/verdict; các terminal state tách riêng |
| public_state / submit / restart | Phúc | Chỉ public data; rejected submission không mutate |
| GameController.hint / step | Quỳnh | Hint không reveal; step tối đa một reveal được chấp nhận, lưu trace |

Các hợp đồng là khung phối hợp, chưa có validation runtime cho mọi dataclass. Validator phải từ chối UNKNOWN ở hidden_status, known_verdicts và FACT; UNKNOWN chỉ dùng cho phân loại. Không dùng bool False làm trạng thái chưa biết.

## Biểu diễn manh mối và vùng

Các trường không liên quan để mặc định rỗng/None; validator từ chối tổ hợp tham số sai.

| Loại | Trường sử dụng |
| --- | --- |
| FACT | people: 1 cell; status: CRIMINAL hoặc INNOCENT |
| SAME / DIFFERENT | people: 2 cell |
| EXACTLY / AT_LEAST / AT_MOST | region và số nguyên k với 0 ≤ k ≤ số ô |
| PARITY | region và odd kiểu bool (True: lẻ, False: chẵn) |

| Vùng | Trường của Region |
| --- | --- |
| ROW | row: số hàng, bắt đầu từ 1 |
| COLUMN | column: chữ cột, bắt đầu từ A |
| NEIGHBORS | cells: đúng 1 cell làm tâm |
| EXPLICIT | cells: danh sách không trùng |
| COMMON_NEIGHBORS | cells: 2 cell khác nhau làm tâm, lấy giao tập hàng xóm |

FACT/SAME/DIFFERENT không tự gắn ý nghĩa với chủ thẻ. Clue luôn đúng dù chủ thẻ là tội phạm. Tên/nghề không mang ràng buộc nếu clue không nhắc đến.

## CNF và mapping

- Cell cột c (đánh số từ 1), hàng r có ID (r-1)*N+c. Primary IDs là 1..N*N, kể cả biến chưa xuất hiện trong clause.
- True là tội phạm; False là vô tội. Literal dương/âm tương ứng biến/phủ định; không dùng literal 0.
- CNF không clause là True; có clause rỗng là UNSAT. Auxiliary IDs bắt đầu sau N*N, được quản lý chung trong mỗi KB để không va chạm.
- Cardinality cơ bản dùng mã hóa tổ hợp; PARITY dự kiến XOR chain với auxiliary. Encoder phải tự validate cả khi được gọi ngoài loader.
- Tính tương đương với auxiliary là tồn tại phép gán auxiliary cho mỗi assignment primary, không yêu cầu mọi assignment auxiliary đều thỏa.

## Phân loại và trạng thái

Classification.consistent=False khi KB UNSAT, verdicts rỗng. Khi nhất quán, verdicts chứa mọi người chưa giải: CRIMINAL/INNOCENT/UNKNOWN.

MoveDecision:

- FORCED: có cell và verdict chắc chắn, không được UNKNOWN.
- SOLVED: mọi thẻ đã giải; không mang cell/verdict.
- STUCK: còn thẻ chưa giải nhưng không có verdict bắt buộc.
- INCONSISTENT: KB mâu thuẫn, không chọn bước.

Assumptions chỉ thuộc một truy vấn SAT. Agent kiểm tra KB nhất quán trước để không kết luận từ một KB đã mâu thuẫn.

Engine.submit chỉ nhận verdict xác định và cell chưa giải hợp lệ: ACCEPTED thì mở và thêm status/clue; NOT_PROVABLE nếu hai phía còn có thể; CONTRADICTED nếu phía đối lập được chứng minh; INCONSISTENT nếu KB lỗi. Đầu vào sai/already-revealed cần xử lý rõ ở Engine/GUI, không lẫn với kết luận logic. Proof không khớp stored solution là lỗi dữ liệu/hệ thống.

Controller.step trả quyết định FORCED đã được nộp thành công, hoặc terminal status. Lần gọi sau có thể trả SOLVED. Controller ghi trace sau accepted reveal và so sánh snapshot trước/sau để lấy clue mới; không đọc Engine._puzzle. Auto Solve lặp step. Restart/Load phải tạo lại hoặc reset controller/trace để không giữ lịch sử từ màn cũ.

Khi triển khai cần chuyển đủ queries/stats từ Agent sang controller cho trace, kể cả truy vấn consistency. Không tái chạy SAT chỉ để bịa lại nhật ký sau bước chơi.

## Kiểm định offline

Loader kiểm tra mọi clue đúng dưới hidden solution bằng evaluator. Đây không phải proof dùng cho chơi.

Uniqueness kiểm tra full clue set, không thêm toàn bộ hidden labels hoặc toàn bộ verdict đã suy ra vì sẽ ép sẵn nghiệm. Nếu nhóm đánh giá thêm tính duy nhất khi có givens ban đầu, ghi riêng rõ quy ước. Blocking clause chỉ chứa primary variables.

Unique khi có đủ clue chưa bảo đảm giải tuần tự được; mỗi puzzle demo còn phải chạy reveal loop từ thẻ mở đầu. Fixture inconsistent có thể kiểm tra trực tiếp ở tầng logic, không cần cho loader thường nhận puzzle hỏng.

## Thống kê và đường dẫn

Mỗi SAT call phải trả stats; runner cộng các lần gọi thật (kể cả Engine kiểm tra lại nếu có). Đo uniqueness offline riêng gameplay. Báo cáo initial/peak clause counts và tổng SAT calls; runtime logic không chứa delay GUI.

JSON dùng json của thư viện chuẩn và UTF-8; dữ liệu mẫu nằm ở data/puzzles/demo_3x3_chain.json. Phúc triển khai parser theo data/puzzles/README.md; Thái chọn file GUI nhưng phải giữ game cũ khi Load thất bại. Quy ước đường dẫn chạy và đóng gói nằm ở Source/README.md; tránh phụ thuộc vào current working directory.

## Bộ lỗi chung đã chốt

core/errors.py do Quỳnh điều phối, Phúc/Vinh dùng chung. PuzzleValidationError cho JSON/clue/region hoặc tham chiếu sai, kể cả clue không đúng dưới đáp án lưu sẵn; InvalidActionError cho cell sai, UNKNOWN hoặc submit thẻ đã mở. Lỗi I/O như không tìm thấy file giữ exception chuẩn và GUI hiển thị dễ hiểu. Encoder/region resolver trực tiếp cũng dùng PuzzleValidationError khi tham số clue/region sai.

NOT_PROVABLE, CONTRADICTED là kết quả logic bình thường, không phải exception. INCONSISTENT nghĩa là KB UNSAT. SolverTimeoutError có partial SolverStats, phải được phân biệt với UNSAT/UNKNOWN/STUCK; solver đầu vào CNF/assumptions sai dùng ValueError. Proof ngược stored solution dùng RuntimeError và không mutate/reveal. Không bắt mọi exception rồi đổi thành UNKNOWN. Thông báo validation cần có puzzle/clue/cell liên quan, ví dụ clue_A1: k=3 vượt vùng có 2 ô.

## Trace JSON phiên bản 1

Các kiểu và write_trace nằm trong agent/trace.py, Quỳnh phụ trách. Vinh/Phúc ghi SatQuery từ các call thật, Thái chỉ hiển thị.

- DeductionTrace có schema_version=1, puzzle_id, variable_map, initial_state, steps, final_queries, outcome.
- initial_state chỉ metadata công khai, revealed_clues, known_verdicts; không serialize Puzzle/Engine/Card. known_verdicts xuất thành object cell → verdict. Nội bộ vẫn giữ tuple theo PublicState.
- SatQuery có caller=AGENT/ENGINE, assumptions (mảng literal; rỗng cho consistency), outcome=SAT/UNSAT/TIMEOUT và stats.
- Mỗi accepted step có step (bắt đầu 1), active_clue_ids trước reveal, queries, cell, verdict, revealed_clue_id và nội dung revealed_clue mới. Nội dung clue mới cho phép dựng lại KB tiếp theo mà không đọc secret file.
- Queries Agent và Engine của một accepted step đều được ghi đúng một lần. final_queries giữ query kết thúc STUCK/INCONSISTENT hoặc query dở dang dẫn đến timeout/error không tạo reveal. Không bỏ mất call cuối.
- outcome toàn phiên thuộc SOLVED/STUCK/INCONSISTENT/TIMEOUT/ERROR; null khi chưa kết thúc. TIMEOUT/ERROR là trạng thái vận hành, không phải kết luận logic.
- Controller khi triển khai cần lưu snapshot ban đầu, gom steps và final_queries để tạo DeductionTrace. Không giữ lịch sử màn cũ sau Load/Restart.
- JSON UTF-8, enum xuất tên chuỗi, tuple xuất mảng, không ghi NaN/Infinity. Clue có thể chứa trường không sử dụng với giá trị null; parser puzzle và GUI cần giữ cùng ngữ nghĩa.

Ví dụ pipeline ban đầu của demo_3x3_chain: public biết A1 vô tội và clue_A1; reference CNF (-1) ∧ (1 ∨ 2) ∧ (-1 ∨ -2). KB SAT; giả sử -2 UNSAT; B1 CRIMINAL, các ô khác UNKNOWN. Chọn B1 để mở clue_B1. Nộp B1 INNOCENT trả CONTRADICTED; nộp C1 CRIMINAL trả NOT_PROVABLE dù trùng hidden answer. Các ca từ chối không được đổi public state.

Reference CNF chỉ ở tests/fixtures để nghiệm thu, runtime vẫn tự encode. Xem tests/README.md để phân biệt kiểm chứng fixture với test thuật toán thật. Quy tắc đếm và CSV/metadata chính thức nằm trong experiments/README.md.
