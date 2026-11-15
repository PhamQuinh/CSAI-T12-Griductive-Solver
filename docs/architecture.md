# Kiến trúc và hợp đồng giao tiếp

Cập nhật 14/11/2026: hợp đồng lõi đã được nối bằng Encoder/DPLL/Engine thật và nghiệm thu terminal trên sáu puzzle. GUI PR #9 được ghép ở nhánh codex/integrate-gui-cli; kết quả và giới hạn nghiệm thu ở gui-integration-review.md. Runner còn chờ. Test doubles vẫn chỉ phục vụ kiểm thử độc lập; xem tests/README.md và Source/README.md.

## Ranh giới dữ liệu

- GameEngine sở hữu Puzzle/Card với đáp án và clue ẩn. Loader/công cụ kiểm định offline được đọc chúng.
- PublicState chỉ có size, metadata nhân vật, revealed_clues và known_verdicts. Không chứa Puzzle/Card hoặc tham chiếu ngược đến Engine.
- LogicAgent chỉ nhận PublicState; không import game models hoặc truy cập hidden data. Encoder khi chơi cũng chỉ dùng public state.
- Controller giữ Engine và Agent nhưng chỉ truyền snapshot công khai sang Agent; không đọc trường private của Engine.
- GUI gọi Engine cho chơi thủ công, gọi controller cho Hint/Auto Solve. Runner thí nghiệm dùng cùng controller.

Luồng: GUI/controller → public_state → Agent → Encoder → DPLL → verdict → Engine.submit → cập nhật public state. Engine tự kiểm tra proof tại thời điểm submit, không dựa vào việc người gọi khẳng định đã chứng minh.

## Ownership

Quỳnh: Agent/controller/main và các hợp đồng chung core/models, core/errors, core/variables; Vinh: DPLL/uniqueness; Triệu: CNF/encoding/semantics; Phúc: Engine/loader/regions/dataset/experiments; Thái: GUI/hướng dẫn/video. Xem CONTRIBUTING.md để tránh sửa chồng file.

## Hợp đồng hiện có

| Giao tiếp | Người làm | Cam kết khi triển khai |
| --- | --- | --- |
| ordered_cells / cell_to_variable / variable_to_cell | Quỳnh, Triệu review | Mapping chung trong core/variables.py, không đánh số riêng |
| resolve_region(region, size) → tuple ô | Phúc | Validate, không trùng, row-major; hàng xóm có đường chéo và loại tâm |
| evaluate_clue(clue, assignment, size) → bool | Triệu | Assignment đầy đủ; độc lập CNF/SAT |
| encode_clues(clues, size, known_verdicts) → CNF | Triệu | Encoder dùng chung, tham số hợp lệ, số biến rõ ràng |
| encode_public_state(state) → CNF | Triệu | Chỉ encode revealed clues + public verdicts |
| solve(cnf, assumptions) → SatResult | Vinh | SAT có model đầy đủ; không mutate input; thống kê mỗi lời gọi |
| classify(state, caller=AGENT) → Classification | Quỳnh | Kiểm tra consistency trước, đủ mọi cell chưa giải; ghi nhãn caller cho queries |
| next_move(state) → MoveDecision | Quỳnh | FORCED có cell/verdict; các terminal state tách riêng |
| GameEngine(puzzle, classify_public=agent.classify) | Phúc / Quỳnh | Hàm phân loại được truyền vào, không đưa Puzzle vào Agent |
| public_state / submit / restart | Phúc | submit trả SubmissionResult; rejected submission không mutate |
| GameController(engine, agent, puzzle_id=...) | Quỳnh | Khởi tạo phiên từ public snapshot; không đọc private puzzle |
| hint / step / iter_solve | Quỳnh | Hint không reveal; step tối đa một accepted reveal; iterator dùng chung GUI/runner |
| start_session / restart / export_trace | Quỳnh | Reset phiên rõ ràng, không trộn trace và không replay SAT khi xuất |

Mapping và SubmissionResult đã có kiểm tra runtime ở A0. Encoder, solver và loader đã có validation riêng; không giả định mọi dataclass tự validate khi khởi tạo. Validator phải từ chối UNKNOWN ở hidden_status, known_verdicts và FACT; UNKNOWN chỉ dùng cho phân loại. Không dùng bool False làm trạng thái chưa biết.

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

- Dùng core.variables. Cell cột c (đánh số từ 1), hàng r có ID (r-1)*N+c. Primary IDs là 1..N*N, kể cả biến chưa xuất hiện trong clause.
- ordered_cells(size) trả tuple ô row-major; cell_to_variable(cell, size) trả ID; variable_to_cell(variable, size) chỉ nhận ID chính dương, không nhận literal âm hoặc ID phụ.
- Helper hỗ trợ size nguyên 1..26 theo quy ước một chữ cột A..Z; thí nghiệm đề vẫn là 3×3/4×4, 5×5 tùy chọn. Không nhận bool/float thay int. Cell phải viết hoa và không có số 0 đầu, khoảng trắng hay chuẩn hóa ngầm; sai thì PuzzleValidationError.
- True là tội phạm; False là vô tội. Literal dương/âm tương ứng biến/phủ định; không dùng literal 0.
- CNF không clause là True; có clause rỗng là UNSAT. Auxiliary IDs bắt đầu sau N*N, được quản lý chung trong mỗi KB để không va chạm.
- Cardinality cơ bản dùng mã hóa tổ hợp; PARITY đã dùng XOR chain với auxiliary; counting có giới hạn một triệu clause mỗi clue để từ chối vùng quá lớn rõ ràng. Encoder phải tự validate cả khi được gọi ngoài loader.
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

Controller.step trả quyết định FORCED đã được nộp thành công, hoặc terminal status. Lần gọi sau có thể trả SOLVED. Controller lấy clue mới từ SubmissionResult.revealed_clue và có thể đối chiếu snapshot sau; không đọc Engine._puzzle. Auto Solve lặp step. Restart/Load phải tạo lại hoặc reset controller/trace để không giữ lịch sử từ màn cũ.

Agent/controller hiện chuyển đủ queries/stats cho trace, kể cả truy vấn consistency. Không tái chạy SAT chỉ để bịa lại nhật ký sau bước chơi.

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
- Controller lưu snapshot ban đầu, gom steps và final_queries để tạo DeductionTrace. Không giữ lịch sử màn cũ sau Load/Restart.
- JSON UTF-8, enum xuất tên chuỗi, tuple xuất mảng, không ghi NaN/Infinity. Clue có thể chứa trường không sử dụng với giá trị null; parser puzzle và GUI cần giữ cùng ngữ nghĩa.

Ví dụ pipeline ban đầu của demo_3x3_chain: public biết A1 vô tội và clue_A1; reference CNF (-1) ∧ (1 ∨ 2) ∧ (-1 ∨ -2). KB SAT; giả sử -2 UNSAT; B1 CRIMINAL, các ô khác UNKNOWN. Chọn B1 để mở clue_B1. Nộp B1 INNOCENT trả CONTRADICTED; nộp C1 CRIMINAL trả NOT_PROVABLE dù trùng hidden answer. Các ca từ chối không được đổi public state.

Reference CNF chỉ ở tests/fixtures để nghiệm thu, runtime vẫn tự encode. Xem tests/README.md để phân biệt kiểm chứng fixture với test thuật toán thật. Quy tắc đếm và CSV/metadata chính thức nằm trong experiments/README.md.

## A0 — Hướng dẫn dùng hợp đồng chung

A0 triển khai mapping, kết quả submit và ngữ cảnh timeout; không triển khai Agent, DPLL, Encoder hoặc luật Engine. Thay đổi chữ ký dưới đây cần dùng đồng bộ khi các thành viên triển khai.

### Gọi Engine và Agent

```python
agent = LogicAgent()
engine = GameEngine(puzzle, classify_public=agent.classify)
```

Đây là wiring production đã được kiểm tra trên sáu puzzle. Agent.classify sử dụng Encoder/DPLL thật, Engine tự verify trước reveal. PublicClassifier là Protocol mô tả hàm nhận PublicState và keyword caller; không nhận Puzzle/Engine. Engine sau khi kiểm tra thao tác phải gọi:

```python
classification = self._classify_public(
    self.public_state(), caller=QueryCaller.ENGINE
)
```

Đây phải là một lần phân loại mới, không dùng kết quả Agent/GUI gửi sẵn. Agent không giữ queries/state của lời gọi trước. Phúc ánh xạ classification sang SubmissionStatus, đối chiếu stored solution và chỉ sau đó cập nhật thẻ. Dùng lại classify đầy đủ là lựa chọn đơn giản ban đầu; tối ưu kiểm tra một cell chỉ làm sau khi có test và số liệu.

### SubmissionResult thay enum trả về đơn lẻ

submit(cell, verdict) trả đối tượng trong game/models.py gồm status, queries, revealed_clue. Bên dùng đọc result.status, không so sánh cả result với enum cũ.

- ACCEPTED phải có Clue mới được công khai.
- NOT_PROVABLE/CONTRADICTED/INCONSISTENT phải có revealed_clue=None.
- queries là tuple SatQuery có caller=ENGINE, kết quả SAT/UNSAT; timeout phải raise, không trả một kết quả giả.
- Constructor kiểm tra hình dạng dữ liệu, không chứng minh verdict đúng. Engine vẫn phải triển khai verify thực tế. Các queries rỗng ở đối tượng test không phải lý do bỏ kiểm tra proof trong production.
- Sai loại đối tượng nội bộ gây TypeError/ValueError; khác InvalidActionError dành cho thao tác người dùng sai.

Controller đưa decision.queries của Agent và result.queries của Engine vào step một lần. Thái đọc result.status cho phản hồi thủ công. Phúc dùng cùng dữ liệu để cộng stats, không chạy lại SAT chỉ để ghi log.

### Giữ lịch sử khi timeout

SolverTimeoutError(stats, queries=()) vẫn tương thích với SolverTimeoutError(stats) của Vinh. stats luôn là partial stats của đúng một SAT call bị timeout, không phải tổng các call trước.

Vinh chỉ raise SolverTimeoutError(partial_stats). Tầng Agent bao lời gọi solver; nếu timeout, nó tạo một SatQuery(caller, assumptions, TIMEOUT, error.stats), rồi raise lỗi có queries của lần classify hiện tại, gồm các query hoàn thành và query timeout cuối. Có thể tạo lỗi mới từ lỗi gốc để giữ nguyên nguyên nhân:

```python
raise SolverTimeoutError(
    error.stats, queries=(*completed_queries, timeout_query)
) from error
```

Đoạn này đã được hiện thực trong bộ bọc truy vấn của LogicAgent; bộ bọc mới không viết thay thuật toán DPLL. Khi được Engine gọi, tất cả queries của lần classify đó gắn ENGINE; Engine truyền lỗi tiếp và không mutate state.

- Timeout tại Agent: controller ghi error.queries vào final_queries.
- Timeout khi Engine verify: controller ghi decision.queries của Agent + error.queries của Engine.
- Không cộng error.stats một lần nữa vì nó đã nằm trong query TIMEOUT cuối.
- Không gộp queries từ Hint, phiên trước hoặc lời gọi classify trước. Không dựa vào biến toàn cục last_queries.
- Với lỗi bất ngờ chỉ báo số liệu đã biết, không tạo stats 0 giả hoặc giả kết luận UNSAT.

Test mapping/biên trả kết quả/timeout nằm trong tests/test_variables.py và tests/test_shared_contracts.py. Agent/controller/Engine có kiểm thử hành vi riêng và test_production_integration.py nối các module thật.

## LogicAgent — A1 đến A3

LogicAgent nhận keyword encoder, sat_solver, sat_timeout_seconds. Bỏ qua hai dependency đầu thì dùng encode_public_state và solve của dự án; cả hai đã triển khai; lỗi được truyền ra, không có nhánh giải giả.

StateEncoder/SatSolver là Protocol mô tả chữ ký hàm; không cần thư viện DI. Có thể truyền hàm hoặc callable object. sat_timeout_seconds là giới hạn cho **từng SAT call**, None là không giới hạn; không phải giới hạn toàn phiên. Runner có thể truyền solver wrapper giới hạn thêm theo thời gian còn lại của toàn phiên khi Phúc triển khai.

classify chỉ nhận PublicState đúng kiểu, kiểm tra metadata phủ đủ bảng và known verdict xác định/không trùng. Không đánh giá lại semantics của clue, việc đó thuộc Encoder. Thứ tự characters đầu vào không quyết định thứ tự phân loại. Encoder được gọi một lần cho mỗi classify; primary_count bắt buộc size*size, auxiliary_count không âm.

Sau consistency query (), Agent gọi (-variable,) rồi (variable,) cho mọi người chưa giải, kể cả đã tìm được một bước forced trước đó. Base KB UNSAT thì dừng với consistent=False; không dùng các phép phản chứng tiếp. Khi KB SAT, cả hai giả sử UNSAT là lỗi hợp đồng solver, báo RuntimeError thay vì trả một verdict tùy ý.

Mỗi query ghi lại caller, assumptions, outcome và stats thật. Input state/CNF không bị Agent sửa; queries được tạo riêng từng classify. Timeout tạo lỗi mới có ngữ cảnh và giữ nguyên nguyên nhân qua `raise ... from error`. Lỗi encoder/solver khác được truyền ra, không đổi thành UNKNOWN.

next_move gọi classify đúng một lần, ưu tiên INCONSISTENT trước SOLVED, rồi chọn forced đầu tiên theo row-major hoặc STUCK. Kết quả mang lại toàn bộ queries đã chạy, không replay SAT để ghi log. Snapshot có mọi status nhưng KB mâu thuẫn phải là INCONSISTENT, không SOLVED.

Các kiểm thử test_agent.py dùng CNF nhỏ cố định và ExhaustiveSatOracle từ tests/support_agent.py, không gọi Encoder/DPLL thật. Oracle giới hạn 12 biến, không triển khai deadline production và không tạo thống kê DPLL giả. Tuyệt đối không import tests vào Source hoặc đưa các stats của oracle vào bảng thí nghiệm.

## Controller — A4 đến A6

GameController nằm trong application/controller.py. PublicGame và MoveAgent là Protocol cho các phương thức công khai; Engine/Agent thật hoặc test doubles đều dùng được, không dùng test doubles làm fallback.

```python
controller = GameController(engine, agent, puzzle_id=puzzle.id)
hint = controller.hint()
for decision in controller.iter_solve():
    # GUI cập nhật trạng thái giữa các bước; runner không có delay.
    pass
controller.export_trace(path)
```

Giao tiếp này đã được nghiệm thu terminal bằng DPLL/Encoder/Engine thật; GUI PR #9 dùng wiring này; runner còn chờ. puzzle_id do bên khởi tạo truyền từ metadata đã load; controller không đọc engine._puzzle.

### Phiên và các phương thức

- Constructor kiểm tra puzzle_id, đọc snapshot và tự gọi start_session. trace hiện là DeductionTrace, không còn là list đơn thuần; đọc controller.trace.steps để lấy các bước.
- start_session lấy public state hiện tại, tạo mapping/trace mới nhưng không Restart Engine. Dùng sau khi người dùng chơi thủ công rồi chuyển sang Auto Solve, hoặc muốn đo một lượt mới.
- hint lấy snapshot hiện tại và gọi Agent, không submit hoặc sửa trace. Timeout từ Hint truyền cho UI và không tính vào lượt Auto Solve.
- step gọi Agent một lần, submit tối đa một verdict, kiểm tra kết quả/public snapshot sau rồi ghi đúng một step. FORCED trả về là bước vừa thực hiện; lần gọi tiếp có thể kết thúc SOLVED.
- iter_solve trả iterator cho cùng phiên tại lúc tạo. Mỗi lần lấy phần tử thực hiện một step, gồm cả terminal decision cuối. Không tự tạo thread, delay hoặc gọi Tkinter. Ngừng lấy phần tử là tạm dừng; tiếp tục iterator để đi tiếp.
- terminal decision được cache sau khi ghi final_queries, gọi lại step không lặp SAT hoặc thêm final queries lần nữa. Khi trace đã TIMEOUT/ERROR, phải start_session hoặc restart trước khi thử lại.
- restart gọi Engine.restart trước, đọc snapshot hợp lệ rồi mới thay trace. Nếu Engine lỗi, không xóa lịch sử đã có. Controller không rollback nội bộ Engine bị lỗi.
- export_trace dùng write_trace dưới khóa, không chạy lại SAT. Bên gọi tạo thư mục cha nếu chưa có; lỗi I/O được truyền ra.

### Kiểm tra và ngăn trộn phiên

validate_public_state trong core/models.py dùng chung cho Agent/controller: metadata phủ đủ bảng, known verdict xác định và không trùng, clue IDs không trùng, các collection ngoài là tuple. Nó không kiểm tra semantics của clue hoặc tính duy nhất, những phần đó vẫn thuộc Encoder/loader/validator.

Controller kiểm tra decision có trạng thái/ô/verdict hợp lệ và đúng query caller. Một verdict FORCED bị Engine từ chối là lỗi tích hợp (ERROR), không phải bước hợp lệ. Controller giữ queries đã biết, không ghi accepted step giả. Các lỗi không cung cấp đầy đủ measurements chỉ giữ phần có được; runner phải để trống số liệu chưa biết, không xem tổng trace từng phần là số đo đầy đủ của lượt lỗi.

Sau ACCEPTED, snapshot phải giữ nguyên board metadata, thêm đúng verdict đã nộp, giữ nguyên clue cũ và thêm đúng một clue khớp SubmissionResult. Không suy ra clue owner từ ID (ID không bắt buộc mang tên ô). Không đúng thì ERROR; controller không đọc secret state để sửa hoặc rollback.

Nếu Engine bị đổi ngoài controller, step từ chối trước khi suy luận và yêu cầu start_session. Không tự reset vì sẽ làm mất lịch sử không báo trước. Hint vẫn có thể đọc snapshot hiện tại mà không thay phiên.

Các thao tác controller dùng khóa không chờ: lời gọi đồng thời/reentrant nhận InvalidActionError để GUI không bị block. Khóa chỉ bảo vệ thao tác đi qua controller; Thái phải vô hiệu thao tác manual/Load trong lúc worker đang chạy. Không cập nhật widget từ worker.

Restart/start_session tăng định danh phiên. Iterator cũ không được tiếp tục sang phiên mới, kể cả nó chưa từng được next. Load puzzle khác phải tạo Engine/controller mới rồi thay UI sau khi khởi tạo thành công; không đổi engine/puzzle_id trên controller đang dùng.

Timeout phải mang query context đúng caller, chỉ một query TIMEOUT ở cuối, stats của query cuối khớp partial stats trong exception. Thiếu/sai context là lỗi hợp đồng ERROR; phần context không đáng tin bị loại khỏi trace và giữ nguyên nguyên nhân trong exception chain, không bịa assumptions/thống kê để lấp chỗ trống. Với timeout hợp lệ, final_queries giữ Agent + Engine queries đúng một lần và giữ nguyên exception gốc cho caller xử lý.

Nếu public snapshot không đọc/validate được trước khi bắt đầu step, phiên phải là ERROR thay vì giữ outcome rỗng hoặc trả terminal decision đã cache. Khác với snapshot hợp lệ bị thay đổi do thao tác ngoài phiên: trường hợp đó vẫn báo InvalidActionError và yêu cầu start_session rõ ràng.

### Phạm vi kiểm thử

Test controller thực thi luồng với public snapshots/scripted responses; có một ca dùng LogicAgent thật + fixed CNF + SAT oracle, và một ca đi đủ chuỗi 8 reveal với fixture thật nhưng quyết định/submit scripted. Chúng kiểm tra điều phối, không chứng minh Encoder/DPLL/Engine production đã hoạt động hoặc puzzle được giải bằng toàn bộ module thật. Không dùng stats của test doubles trong báo cáo thí nghiệm.


## Entry point GUI và terminal

Source/main.py có main(argv=None), parse/validate trước khi chọn chế độ: không tham số gọi gui.app.launch; --puzzle chọn CLI; --help/--check không mở cửa sổ. Giữ --check import-only và --puzzle/--trace/--sat-timeout. Parser không đổi API core. CLI gọi controller.iter_solve, chỉ hiển thị accepted steps và outcome, tạo thư mục trace ở tầng gọi. Timeout áp dụng mỗi SAT call. Exit code 0: SOLVED/check/help; 1: terminal không SOLVED hoặc lỗi; 2: tham số sai. CLI không chạy uniqueness, batch thí nghiệm hoặc GUI. Import launch chỉ ở nhánh GUI; không xóa parser/validation CLI khi ghép. Chi tiết và ví dụ ở Source/README.md.
