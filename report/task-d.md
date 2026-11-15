# Quản lý Trạng thái Trò chơi, Phân giải Vùng, Tập Dữ liệu và Thực nghiệm

Phụ trách: Võ Gia Phúc — 24120413. Phần này trình bày thiết kế, hiện thực và kết quả thực nghiệm của Task D (Gói D) để ghép vào báo cáo chung, bao gồm bộ phân giải vùng (`resolve_region` và mở rộng `COMMON_NEIGHBORS`), bộ đọc/kiểm định dữ liệu (`load_puzzle`), bộ máy trạng thái trò chơi chống đoán mò (`GameEngine`), quy trình kiểm định tập 6 puzzle chuẩn ($3 \times 3$, $4 \times 4$), bộ chạy thực nghiệm (`experiments/runner.py`) cùng bảng số liệu và phân tích hạn chế.

---

## 1. Ranh giới Dữ liệu, Schema JSON và Bộ tải Puzzle (`game/models.py`, `game/loader.py`)

### 1.1. Phân tách dữ liệu ẩn và dữ liệu công khai

Để bảo đảm `LogicAgent` và giao diện người dùng tuyệt đối không thể truy cập đáp án gốc hay các manh mối chưa mở, tầng dữ liệu của trò chơi được chia thành hai cấu trúc độc lập:

- **Dữ liệu ẩn (`Card`, `Puzzle` trong `griductive/game/models.py`)**: Chỉ thuộc quyền sở hữu của `GameEngine`, bộ đọc dữ liệu (`load_puzzle`) và công cụ kiểm định offline. Mỗi `Card` lưu `character` (`cell`, `name`, `profession`), `hidden_status` (`CRIMINAL` hoặc `INNOCENT`) và `hidden_clue`.
- **Dữ liệu công khai (`PublicState` trong `griductive/core/models.py`)**: Là một bản chụp bất biến (immutable snapshot) bằng `tuple` chỉ chứa `size`, danh sách `characters`, các manh mối đã mở (`revealed_clues`) và các phán quyết đã công khai (`known_verdicts`). Không có bất kỳ tham chiếu nào từ `PublicState` ngược về `Puzzle`, `Card` hay `GameEngine`.

### 1.2. Kiểm định nghiêm ngặt khi tải dữ liệu (`load_puzzle`)

Hàm `load_puzzle(path)` đọc tệp JSON theo chuẩn UTF-8 và thực thi chuỗi kiểm tra hợp đồng trước khi tạo đối tượng `Puzzle`:

1. **Cấu trúc gốc và kiểu dữ liệu**: Yêu cầu chính xác 4 trường gốc `{"id", "size", "cards", "initially_revealed"}`. Từ chối mọi khóa thừa/thiếu, từ chối giá trị `bool` đội lốt `int` ở `size` và `k` (do trong Python `isinstance(True, int)` là `True`), và yêu cầu kích thước bàn cờ $1 \le N \le 26$.
2. **Thứ tự bàn cờ và nhân vật**: Danh sách `cards` phải có đúng $N^2$ phần tử sắp xếp khớp tuyệt đối với thứ tự `ordered_cells(size)` (row-major: `A1, B1, ..., C3`). Tên nhân vật bắt buộc không rỗng, duy nhất trên toàn bàn cờ và sắp xếp theo thứ tự bảng chữ cái (alphabetical order) dọc theo thứ tự row-major theo đúng quy tắc của trò chơi gốc.
3. **Trạng thái và thẻ mở ban đầu**: `hidden_status` và `FACT.status` chỉ chấp nhận `CRIMINAL` hoặc `INNOCENT` (từ chối `UNKNOWN`). Danh sách `initially_revealed` phải khác rỗng, không trùng lặp và mọi tọa độ đều nằm trong bàn cờ.
4. **Kiểm chứng chân lý manh mối dưới đáp án ẩn**: Dựng phép gán hoàn chỉnh $\alpha^*$ từ `hidden_status` của $N^2$ thẻ và gọi `evaluate_clue(card.hidden_clue, assignment, size)` cho từng thẻ. Nếu bất kỳ manh mối nào sai dưới $\alpha^*$ hoặc có tổ hợp tham số không hợp lệ, `load_puzzle` lập tức ném `PuzzleValidationError`. Các lỗi I/O hệ thống (`FileNotFoundError`, `PermissionError`, `UnicodeDecodeError`) được giữ nguyên để CLI và GUI xử lý đúng ngữ cảnh.

---

## 2. Phân giải Vùng và Mở rộng `COMMON_NEIGHBORS` (`core/regions.py`)

Mọi manh mối đếm (`EXACTLY`, `AT_LEAST`, `AT_MOST`) và manh mối tính chẵn lẻ (`PARITY`) đều tham chiếu đến một đối tượng `Region`. Hàm `resolve_region(region, size) -> tuple[str, ...]` là nguồn chân lý duy nhất để chuyển một vùng cấu trúc thành danh sách tọa độ ô chuẩn hóa:

| Loại vùng (`RegionType`) | Tham số bắt buộc | Quy tắc phân giải trên bàn cờ $N \times N$ |
| --- | --- | --- |
| `ROW` | `row` $\in \{1, \dots, N\}$ | Toàn bộ $N$ ô thuộc hàng `row`: `(A{r}, B{r}, ...)` |
| `COLUMN` | `column` $\in \{\text{A}, \dots\}$ | Toàn bộ $N$ ô thuộc cột `column`: `({C}1, {C}2, ...)` |
| `NEIGHBORS` | `cells = (u,)` | Các ô lân cận 8 hướng (kể cả đường chéo) của tâm $u$, **loại trừ chính ô $u$** |
| `EXPLICIT` | `cells = (u_1, ..., u_m)` | Danh sách ô chỉ định tường minh ($m \ge 1$, không trùng lặp), chuẩn hóa lại theo thứ tự row-major |
| `COMMON_NEIGHBORS` *(Mở rộng)* | `cells = (u_1, u_2)` ($u_1 \neq u_2$) | Giao tập hai tập lân cận: $N(u_1) \cap N(u_2)$, loại trừ cả hai tâm nếu chúng kề nhau, sắp xếp theo row-major |

Các bất biến được bảo đảm bởi `resolve_region`:
- Kết quả trả về luôn là `tuple[str, ...]` không chứa ô trùng lặp, sắp xếp tăng dần theo `cell_to_variable(cell, size)` (row-major).
- Với `COMMON_NEIGHBORS`, nếu hai ô tâm cách xa nhau (ví dụ `A1` và `C3` ở hai góc đối diện trên bàn $3 \times 3$, hoặc `A1` và `D4` trên bàn $4 \times 4$), hàm trả về tuple rỗng `()` một cách hợp lệ; bộ đánh giá ngữ nghĩa và bộ mã hóa CNF xử lý nhất quán vùng rỗng này ($k=0$ hoặc số tội phạm chẵn).
- Mọi tổ hợp tham số dư thừa (như vùng `ROW` nhưng truyền thêm `column` hoặc `cells`, hay `COMMON_NEIGHBORS` truyền 2 ô trùng nhau) đều bị chặn bằng `PuzzleValidationError`.

---

## 3. Giao thức `GameEngine` và Cơ chế Chống Đoán Mò (`game/engine.py`)

`GameEngine` quản lý vòng đời của một ván chơi và chịu trách nhiệm bảo vệ nguyên tắc **Suy diễn chặt chẽ — Không đoán mò (Strict Entailment, No Guessing)**:

1. **Khởi tạo và Khôi phục (`__init__`, `restart`)**:
   - Nhận `puzzle: Puzzle` và hàm phân loại công khai `classify_public: PublicClassifier` (mặc định là `agent.classify`).
   - Khi khởi tạo hoặc gọi `restart()`, Engine đặt lại tập ô đã mở đúng bằng `puzzle.initially_revealed`, đồng thời chỉ công khai trạng thái và manh mối của các thẻ mở đầu này.
2. **Tự thẩm định bằng chứng trước khi mở thẻ (`submit`)**:
   - Kiểm tra hợp lệ đầu vào: ô phải thuộc bàn cờ, chưa được mở, và phán quyết nộp vào phải là `CRIMINAL` hoặc `INNOCENT` (nếu sai ném `InvalidActionError` mà không gọi SAT hay đổi trạng thái).
   - Gọi `self._classify_public(self.public_state(), caller=QueryCaller.ENGINE)` để phân loại lại từ bản chụp công khai hiện tại. Engine **không bao giờ** tin tưởng mù quáng vào phán quyết do GUI hay Controller gửi tới, cũng không đối chiếu trực tiếp với `hidden_status` để cho qua một phán quyết đoán mò.
   - Ánh xạ kết quả phân loại sang `SubmissionResult(status, queries, revealed_clue)`:
     - Nếu `not classification.consistent` $\rightarrow$ trả về `INCONSISTENT` (`revealed_clue=None`).
     - Nếu ô nộp vào có trạng thái phân loại là `UNKNOWN` (cả hai giả định Tội phạm và Vô tội đều khả thỏa dưới $KB_t$) $\rightarrow$ trả về `NOT_PROVABLE` (`revealed_clue=None`), kể cả khi phán quyết người chơi chọn trùng khớp với `hidden_status`.
     - Nếu ô nộp vào đã được chứng minh nhưng ngược với phán quyết gửi lên $\rightarrow$ trả về `CONTRADICTED` (`revealed_clue=None`).
     - Nếu kết quả chứng minh từ $KB_t$ mâu thuẫn với `card.hidden_status` lưu sẵn $\rightarrow$ ném `RuntimeError` báo lỗi dữ liệu/hệ thống, tuyệt đối không mở thẻ.
     - Chỉ khi phán quyết được chứng minh chặt chẽ và khớp `card.hidden_status`, Engine mới khởi tạo `SubmissionResult(ACCEPTED, queries, card.hidden_clue)` rồi cập nhật `_revealed_set`, `_known_verdicts`, `_revealed_clues`.
3. **Bảo toàn trạng thái khi Timeout hoặc Từ chối**:
   - Nếu `SolverTimeoutError` xảy ra trong lúc Engine thẩm định, ngoại lệ mang theo lịch sử truy vấn `QueryCaller.ENGINE` được truyền nguyên vẹn ra ngoài trước khi bất kỳ trường trạng thái nào bị thay đổi.

---

## 4. Tập Dữ liệu Chuẩn và Quy trình Kiểm định 3 Lớp (`data/puzzles/`)

Nhóm xây dựng 6 màn chơi chuẩn hóa (3 màn $3 \times 3$ và 3 màn $4 \times 4$), bao phủ toàn bộ 6 loại manh mối cơ bản (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`), 4 loại vùng cơ bản (`ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT`) và 2 phần mở rộng (`PARITY`, `COMMON_NEIGHBORS`):

| Puzzle ID | Kích thước | Ô mở đầu | Số bước mở | Các loại manh mối và vùng được kiểm tra trọng tâm |
| --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | `A1` | 8 | Chuỗi suy diễn liên hoàn: `EXACTLY`, `SAME`, `DIFFERENT`, `FACT`, vùng `EXPLICIT` |
| `puzzle_3x3_counting` | $3 \times 3$ | `A1` | 8 | Manh mối đếm tổ hợp: `EXACTLY`, `AT_LEAST`, `AT_MOST` trên `ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT` |
| `puzzle_3x3_extensions` | $3 \times 3$ | `A1` | 8 | Mở rộng `PARITY` (chuỗi XOR) kết hợp `COMMON_NEIGHBORS` (giao của `A1`–`C3` trên 3×3 là ô `B2`), `ROW`, `COLUMN` |
| `puzzle_4x4_basic` | $4 \times 4$ | `A1` | 15 | Bàn 16 ô với chuỗi `DIFFERENT`, `SAME`, `EXACTLY`, `FACT` trên `ROW`, `COLUMN` |
| `puzzle_4x4_mixed` | $4 \times 4$ | `A1` | 15 | Phối hợp mật độ cao các ràng buộc đếm `EXACTLY`, `AT_LEAST`, `AT_MOST`, `FACT` trên `NEIGHBORS`, `ROW`, `COLUMN`, `EXPLICIT` |
| `puzzle_4x4_extensions` | $4 \times 4$ | `A1` | 15 | Tích hợp đầy đủ 6 loại manh mối cơ bản cùng `PARITY` (`odd=True` và `odd=False`) và `COMMON_NEIGHBORS` |

Toàn bộ 6 puzzle đều vượt qua pipeline kiểm định tự động 3 lớp trong `tests/test_dataset_verification.py`:
- **Lớp 1 — Schema & Clue Truth**: Mọi manh mối trên cả $N^2$ thẻ đều đúng dưới nghiệm ẩn lưu sẵn.
- **Lớp 2 — Full-Clue Uniqueness ($N=1$)**: Khi xét toàn bộ $N^2$ manh mối mà không thêm nhãn ẩn, chỉ có **duy nhất 1 phép gán** trên $2^{N^2}$ phép gán thỏa mãn tất cả manh mối, và phép gán đó trùng khớp nghiệm ẩn.
- **Lớp 3 — Sequential Solvability**: Xuất phát từ `initially_revealed`, tại mọi bước luôn tồn tại ít nhất một ô chưa mở có giá trị chân lý bất biến trên toàn bộ các mô hình thỏa $KB_t$, cho phép giải tuần tự đến hết bàn cờ mà không cần đoán.

---

## 5. Thiết lập Thực nghiệm và Kết quả Đánh giá (`experiments/`)

### 5.1. Phương pháp đo đạc trong `experiments/runner.py`

Bộ chạy thực nghiệm được thiết kế tuân thủ hợp đồng phiên bản 1 trong `experiments/README.md`:
- **Dùng chung vòng điều phối**: Runner khởi tạo `LogicAgent`, `GameEngine`, `GameController` và duyệt `controller.iter_solve()`, không cài đặt vòng giải riêng.
- **Tách bạch phạm vi đo**: Thời gian `runtime_seconds` của lượt chơi chỉ đo từ ngay trước khi xây dựng $KB$ đầu tiên đến khi kết thúc vòng giải (`SOLVED`, `STUCK`, `INCONSISTENT`, `TIMEOUT`, `ERROR`), bao gồm mã hóa CNF, phân loại ở Agent, thẩm định lại ở Engine và cập nhật trạng thái; không tính thời gian đọc tệp `load_puzzle`, xuất trace JSON hay kiểm tra tính duy nhất offline.
- **Đếm truy vấn SAT chính xác một lần**: Tổng hợp mọi `SatQuery` của cả `QueryCaller.AGENT` và `QueryCaller.ENGINE` trong `trace.steps` và `trace.final_queries` đúng một lần. Khi xảy ra `SolverTimeoutError`, thống kê từng phần (`partial_stats`) đã nằm trong bản ghi `TIMEOUT` cuối cùng của `trace.final_queries` nên tuyệt đối không cộng lặp lần thứ hai.
- **Theo dõi kích thước CNF thực tế**: Bộ bọc `_CnfTracker` quanh `encode_public_state` ghi nhận `initial_clauses` (số mệnh đề của $KB$ ở bước đầu tiên), `peak_clauses` (số mệnh đề lớn nhất trong các $KB$ thực sự được xây dựng) và `peak_auxiliary_variables` (số biến phụ Tseitin lớn nhất trong một $KB$), không tính các mệnh đề đơn giả định tạm thời (`assumptions`).
- **Xử lý giới hạn thời gian và lỗi**: Hỗ trợ cả giới hạn mỗi lời gọi (`sat_timeout_seconds`) và giới hạn toàn lượt (`run_timeout_seconds`, truyền thời gian còn lại vào từng lời gọi `solve`). Các lượt `TIMEOUT` giữ nguyên thống kê từng phần đã đo được; các lượt `ERROR` bất ngờ để trống (`""`) những tổng chưa hoàn chỉnh trong CSV thay vì ghi số `0` giả, đồng thời lưu chi tiết lỗi vào `run_metadata.json`.

### 5.2. Kết quả thực nghiệm Gameplay trên 6 Puzzle chuẩn

Bảng dưới đây được sinh từ experiments/results/results.csv của đợt official-v1 đo lại bằng --require-clean-source. Source commit: 35682b6bf095a6bdf9fd91e75894f2f4b767ac69; git_dirty=false; thời điểm đo 2026-11-15T23:34:10+07:00, Python 3.11.9, cấu hình default, --sat-timeout 5. Metadata trỏ tới commit code sạch trước khi các artifacts kết quả được ghi và commit trong bước tiếp theo.

| Puzzle ID | Size | Outcome | Primary Vars | Peak Aux Vars | Initial Clauses | Peak Clauses | SAT Calls | Decisions | Propagations | Backtracks | Deduction Steps | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | `SOLVED` | 9 | 0 | 3 | 26 | 161 | 0 | 689 | 0 | 8 | 0.007579 |
| `puzzle_3x3_counting` | $3 \times 3$ | `SOLVED` | 9 | 0 | 4 | 135 | 161 | 10 | 783 | 0 | 8 | 0.017734 |
| `puzzle_3x3_extensions` | $3 \times 3$ | `SOLVED` | 9 | 3 | 2 | 37 | 161 | 0 | 730 | 0 | 8 | 0.006918 |
| `puzzle_4x4_basic` | $4 \times 4$ | `SOLVED` | 16 | 0 | 3 | 59 | 511 | 0 | 3418 | 0 | 15 | 0.029031 |
| `puzzle_4x4_extensions` | $4 \times 4$ | `SOLVED` | 16 | 2 | 3 | 58 | 511 | 0 | 3584 | 0 | 15 | 0.032965 |
| `puzzle_4x4_mixed` | $4 \times 4$ | `SOLVED` | 16 | 0 | 4 | 99 | 511 | 488 | 4108 | 0 | 15 | 0.053988 |

### 5.3. Kết quả kiểm định tính duy nhất Offline (`check_uniqueness_detailed`)

Bảng dưới đây trích xuất từ `experiments/results/uniqueness.csv` (mã hóa toàn bộ $N^2$ manh mối qua `encode_clues` không kèm nhãn ẩn, tìm nghiệm đầu rồi chặn duy nhất các biến chính $1 \dots N^2$):

| Puzzle ID | Size | Status | Primary Vars | Aux Vars | Full-Clue Clauses | SAT Calls | Decisions | Propagations | Backtracks | Solver Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | `UNIQUE` | 9 | 0 | 17 | 2 | 0 | 18 | 0 | 0.000168 |
| `puzzle_3x3_counting` | $3 \times 3$ | `UNIQUE` | 9 | 0 | 126 | 2 | 0 | 18 | 0 | 0.000536 |
| `puzzle_3x3_extensions` | $3 \times 3$ | `UNIQUE` | 9 | 3 | 28 | 2 | 0 | 24 | 0 | 0.000156 |
| `puzzle_4x4_basic` | $4 \times 4$ | `UNIQUE` | 16 | 0 | 43 | 2 | 0 | 32 | 0 | 0.000259 |
| `puzzle_4x4_extensions` | $4 \times 4$ | `UNIQUE` | 16 | 2 | 42 | 2 | 0 | 36 | 0 | 0.000239 |
| `puzzle_4x4_mixed` | $4 \times 4$ | `UNIQUE` | 16 | 0 | 83 | 2 | 0 | 32 | 0 | 0.000378 |

> **Nhận xét đối chiếu:** Ở trạng thái cuối của lượt chơi Gameplay (khi toàn bộ $N^2$ thẻ đã được mở để thực hiện truy vấn kiểm tra tính nhất quán cuối cùng), số mệnh đề đỉnh `peak_clauses` luôn bằng đúng `full_clue_clauses` $+ N^2$ (ví dụ $17 + 9 = 26$ trên `demo_3x3_chain`, $126 + 9 = 135$ trên `puzzle_3x3_counting`, $83 + 16 = 99$ trên `puzzle_4x4_mixed`), do $KB$ công khai lúc đó chứa toàn bộ $N^2$ manh mối cộng thêm $N^2$ mệnh đề đơn từ `known_verdicts`.

---

## 6. Phân tích Hiệu năng, Lỗi, Timeout và Hạn chế

1. **Quy luật tăng số lượng lời gọi SAT theo kích thước bàn cờ ($O(N^4)$ SAT calls)**:
   - Tại một bước có $U$ ô chưa mở, `LogicAgent.classify` thực hiện $1$ truy vấn nhất quán cộng $2U$ truy vấn phản chứng. Khi nộp bước đi `FORCED` sang `GameEngine.submit`, Engine thực hiện lại một lượt `classify` độc lập trên cùng trạng thái với $1 + 2U$ truy vấn nữa. Khi toàn bộ thẻ đã mở ($U=0$), Agent thực hiện thêm $1$ truy vấn nhất quán cuối cùng để xác nhận `SOLVED`.
   - Do đó, với bàn cờ $N \times N$ bắt đầu từ $1$ thẻ mở đầu ($U$ giảm dần từ $N^2 - 1$ về $1$), tổng số lời gọi SAT trong một ván giải thành công là hằng số theo $N$:
     $$\text{SAT Calls}(N) = 1 + \sum_{U=1}^{N^2 - 1} 2(1 + 2U) = 2N^4 - 2N^2 + 1$$
     Thay số: với $N=3 \implies 2(81) - 18 + 1 = 161$ calls; với $N=4 \implies 2(256) - 32 + 1 = 511$ calls; với $N=5 \implies 2(625) - 50 + 1 = 1201$ calls. Kết quả thực nghiệm khớp tuyệt đối với công thức lý thuyết này.
2. **Hiệu quả của Unit Propagation so với Branching (`decisions`)**:
   - Trên 4/6 màn chơi (`demo_3x3_chain`, `puzzle_3x3_extensions`, `puzzle_4x4_basic`, `puzzle_4x4_extensions`), bộ giải DPLL đạt `decisions = 0` và `backtracks = 0` trong suốt 161–511 lời gọi SAT: mọi suy luận phản chứng (kể cả trên chuỗi cổng XOR 3-CNF có biến phụ của `PARITY`) đều được giải quyết triệt để ngay ở bước lan truyền đơn vị (`_propagate`).
   - Trên hai màn tập trung nhiều manh mối đếm tổ hợp (`puzzle_3x3_counting` với 135 mệnh đề và `puzzle_4x4_mixed` với 99 mệnh đề), các mệnh đề tổ hợp có độ dài $\ge 3$ literals chưa rút gọn ngay thành mệnh đề đơn khi mới mở ít thẻ, nên DPLL cần phân nhánh (`decisions = 10` ở $3 \times 3$ và `decisions = 488` ở $4 \times 4$), làm thời gian chạy cao gấp khoảng $3.2$ lần ở $3 \times 3$ ($0.0255\text{s}$ so với $0.0079\text{s}$) và $1.4$ lần ở $4 \times 4$ ($0.0612\text{s}$ so với $0.0427\text{s}$).
3. **Các trường hợp dừng và lỗi đã kiểm chứng**:
   - **Thiếu thông tin (`STUCK`)**: Khi các manh mối đã mở không đủ ép buộc bất kỳ ô chưa mở nào (ví dụ `clue_A1` chỉ lặp lại `FACT A1 = INNOCENT`), vòng giải dừng an toàn ở trạng thái `STUCK` sau 17 truy vấn SAT đầu tiên mà không đoán mò.
   - **Hết thời gian (`TIMEOUT`) và lỗi vận hành (`ERROR`)**: Khi vượt ngưỡng `sat_timeout_seconds` hoặc `run_timeout_seconds`, `SolverTimeoutError` dừng lượt giải mà không làm hỏng trạng thái Engine hay mất lịch sử truy vấn trước đó.
4. **Hạn chế hiện tại và hướng cải tiến**:
   - *Chi phí thẩm định lại toàn bảng ở Engine*: Việc `GameEngine.submit` gọi lại `classify` trên toàn bộ $U$ ô chưa mở giúp tái sử dụng trọn vẹn giao diện `PublicClassifier`, nhưng làm nhân đôi số lời gọi SAT mỗi bước. Nếu cần tối ưu cho bàn cờ lớn, Engine chỉ cần chạy tối đa 2 truy vấn SAT (`KB` và `KB \land \neg\text{lit}(\text{cell}, \text{verdict})`) cho đúng ô đang được nộp.
   - *Mã hóa tổ hợp cho manh mối đếm*: Số mệnh đề $\binom{|R|}{k+1}$ tăng nhanh nếu vùng $R$ lớn (trên 20 ô). Trên các lưới $3 \times 3$ và $4 \times 4$, riêng vùng `NEIGHBORS` tâm bàn cờ có tối đa 8 ô ($\binom{8}{4} = 70$ mệnh đề) trong khi `EXPLICIT` có thể lớn hơn (fixture counting có vùng 9 ô). Encoder hiện từ chối một clue cần hơn một triệu clause. Ở đợt đo lại trên sáu puzzle, thời gian được ghi nhận đều dưới $0.07\text{s}$.

---

## 7. Tệp triển khai và Lệnh tái lập kết quả

- [Phân giải vùng và COMMON_NEIGHBORS](../Source/griductive/core/regions.py)
- [Mô hình Puzzle, Card và SubmissionResult](../Source/griductive/game/models.py)
- [Bộ tải và kiểm định JSON Puzzle](../Source/griductive/game/loader.py)
- [GameEngine và giao thức mở thẻ](../Source/griductive/game/engine.py)
- [Tập 6 puzzle chuẩn và tài liệu dữ liệu](../data/puzzles/README.md)
- [Experiment Runner và xuất CSV/Metadata](../experiments/runner.py)
- [Kết quả đo lại từ source commit sạch (`results.csv`, `run_metadata.json`, `uniqueness.csv`)](../experiments/results/results.csv)
- [Kiểm thử vùng, loader, Engine, dataset và runner](../tests/test_experiments.py)

Chạy kiểm thử và tái tạo bộ kết quả thực nghiệm từ thư mục gốc repository:

```powershell
$env:PYTHONPATH = "Source"
python -m unittest discover -s tests -p "test_*.py" -q
python experiments/runner.py --out-dir experiments/results --configuration default --run-id official-v1 --sat-timeout 5 --require-clean-source --uniqueness-out experiments/results/uniqueness.csv
```


### Bổ sung sau review runner

Run-level timeout trước khi DPLL được gọi không phải một SAT call; trace không xuất query TIMEOUT giả cho trường hợp đó. Khi DPLL đã bắt đầu thì giữ partial stats thật. Test kiểm tra cả budget hết ngay sau encode (0 SAT calls), trong Agent (3 calls thật thay vì 4 request) và khi Engine bắt đầu verify (giữ 17 AGENT queries, không reveal).

Pha uniqueness không còn bỏ qua Exception: ghi ERROR/TIMEOUT rõ trong CSV offline/metadata, để trống measurements chưa biết, không giữ CSV cũ và báo CLI thất bại khi pha offline yêu cầu lỗi. Các kết quả gameplay được giữ riêng.

Metadata bổ sung git_dirty và CLI có --require-clean-source để chỉ đo chính thức từ revision đã commit, sạch. Các bảng phía trên đã được đồng bộ từ CSV đo trên commit code sạch 35682b6; metadata ghi git_dirty=false. Thời gian đo là giá trị quan sát của đợt chạy này, không thay bằng runtime của lần cũ.
