# Quản lý Trạng thái Trò chơi, Phân giải Vùng, Tập Dữ liệu và Thực nghiệm

Phụ trách: Võ Gia Phúc — 24120413. Phần này trình bày thiết kế, hiện thực và kết quả thực nghiệm của Task D (Gói D) để ghép vào báo cáo chung, bao gồm bộ phân giải vùng (`resolve_region` và mở rộng `COMMON_NEIGHBORS`), bộ đọc/kiểm định dữ liệu (`load_puzzle`), bộ máy trạng thái trò chơi chống đoán mò (`GameEngine`), quy trình kiểm định tập 8 puzzle ($3 \times 3$, $4 \times 4$, $5 \times 5$) và bộ nộp 6 màn (`data/puzzles/submission.txt`), cùng bộ chạy thực nghiệm (`experiments/runner.py`), bảng số liệu `official-v2` và phân tích hạn chế.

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

## 4. Tập Dữ liệu Chuẩn, Bộ Nộp 6 Màn và Quy trình Kiểm định 3 Lớp (`data/puzzles/`)

Kho lưu trữ gồm 8 màn chơi đã kiểm định (3 màn $3 \times 3$, 3 màn $4 \times 4$ và 2 màn $5 \times 5$), bao phủ toàn bộ 7 loại manh mối (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`, và mở rộng `PARITY`) cùng 5 loại vùng (`ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT`, và mở rộng `COMMON_NEIGHBORS`). Trong đó, **6 màn thuộc bộ nộp chính thức** (2 màn $3 \times 3$, 2 màn $4 \times 4$, 2 màn $5 \times 5$) được khóa trong `data/puzzles/submission.txt`, còn 2 màn (`puzzle_3x3_extensions`, `puzzle_4x4_basic`) được giữ lại cho kiểm thử nội bộ:

| Puzzle ID | Kích thước | Ô mở đầu | Số bước mở | Thuộc `submission.txt` | Các loại manh mối và vùng được kiểm tra trọng tâm |
| --- | --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | `A1` | 8 | Có | Chuỗi suy diễn liên hoàn: `EXACTLY`, `SAME`, `DIFFERENT`, `FACT`, vùng `EXPLICIT` |
| `puzzle_3x3_counting` | $3 \times 3$ | `A1` | 8 | Có | Manh mối đếm tổ hợp: `EXACTLY`, `AT_LEAST`, `AT_MOST` trên `ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT` |
| `puzzle_3x3_extensions` | $3 \times 3$ | `A1` | 8 | Không (nội bộ) | Mở rộng `PARITY` (chuỗi XOR) kết hợp `COMMON_NEIGHBORS` (giao của `A1`–`C3` trên 3×3 là ô `B2`), `ROW`, `COLUMN` |
| `puzzle_4x4_basic` | $4 \times 4$ | `A1` | 15 | Không (nội bộ) | Bàn 16 ô với chuỗi `DIFFERENT`, `SAME`, `EXACTLY`, `FACT` trên `ROW`, `COLUMN` |
| `puzzle_4x4_extensions` | $4 \times 4$ | `A1` | 15 | Có | Tích hợp đầy đủ 6 loại manh mối cơ bản cùng `PARITY` (`odd=True` và `odd=False`) và `COMMON_NEIGHBORS` |
| `puzzle_4x4_mixed` | $4 \times 4$ | `A1` | 15 | Có | Phối hợp mật độ cao các ràng buộc đếm `EXACTLY`, `AT_LEAST`, `AT_MOST`, `FACT` trên `NEIGHBORS`, `ROW`, `COLUMN`, `EXPLICIT` |
| `puzzle_5x5_chain` | $5 \times 5$ | `A1` | 24 | Có | Chuỗi suy diễn liên hoàn 24 bước với 12 `SAME`, 12 `DIFFERENT` và 1 `FACT` neo nghiệm tại `E5` |
| `puzzle_5x5_mixed` | $5 \times 5$ | `A1` | 24 | Có | Bàn 25 ô kết hợp 7 loại manh mối (`EXACTLY`, `AT_MOST`, `AT_LEAST`, `SAME`, `DIFFERENT`, `PARITY`, `FACT`) và cả 5 loại vùng |

Toàn bộ 8 puzzle đều vượt qua pipeline kiểm định tự động 3 lớp trong `tests/test_dataset_verification.py` (duyệt vét cạn cho các màn $3 \times 3$, $4 \times 4$ và dùng SAT/DPLL cho các màn $5 \times 5$), đồng thời bộ 6 màn trong `data/puzzles/submission.txt` vượt qua kiểm định bắt buộc trong `tests/test_submission_uniqueness.py`:
- **Lớp 1 — Schema & Clue Truth**: Mọi manh mối trên cả $N^2$ thẻ đều đúng dưới nghiệm ẩn lưu sẵn.
- **Lớp 2 — Full-Clue Uniqueness ($N=1$)**: Khi xét toàn bộ $N^2$ manh mối mà không thêm nhãn ẩn, chỉ có **duy nhất 1 phép gán** trên các biến chính $1 \dots N^2$ thỏa mãn tất cả manh mối, và phép gán đó trùng khớp nghiệm ẩn.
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

### 5.2. Kết quả thực nghiệm Gameplay trên Bộ nộp 6 Puzzle (`official-v2`)

Bảng dưới đây được sinh từ `experiments/results/results.csv` của đợt `official-v2` đo trên đúng 6 màn trong `data/puzzles/submission.txt` bằng `--require-clean-source`. Source commit: `c96422fa14536d9fd28776ea35b91f497d65dcc6`; `git_dirty=false`; thời điểm đo `2026-11-25T18:42:38+07:00`, Python 3.11.9, cấu hình `default`, `--sat-timeout 5`. Metadata trỏ tới commit code sạch trước khi các artifacts kết quả được ghi và commit trong bước tiếp theo.

| Puzzle ID | Size | Outcome | Primary Vars | Peak Aux Vars | Initial Clauses | Peak Clauses | SAT Calls | Decisions | Propagations | Backtracks | Deduction Steps | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | `SOLVED` | 9 | 0 | 3 | 26 | 161 | 0 | 689 | 0 | 8 | 0.007073 |
| `puzzle_3x3_counting` | $3 \times 3$ | `SOLVED` | 9 | 0 | 4 | 135 | 161 | 10 | 783 | 0 | 8 | 0.018237 |
| `puzzle_4x4_extensions` | $4 \times 4$ | `SOLVED` | 16 | 2 | 3 | 58 | 511 | 0 | 3584 | 0 | 15 | 0.037131 |
| `puzzle_4x4_mixed` | $4 \times 4$ | `SOLVED` | 16 | 0 | 4 | 99 | 511 | 488 | 4108 | 0 | 15 | 0.065243 |
| `puzzle_5x5_chain` | $5 \times 5$ | `SOLVED` | 25 | 0 | 3 | 74 | 1249 | 0 | 12177 | 0 | 24 | 0.115122 |
| `puzzle_5x5_mixed` | $5 \times 5$ | `SOLVED` | 25 | 14 | 5 | 211 | 1249 | 1122 | 17089 | 0 | 24 | 0.322461 |

### 5.3. Kết quả kiểm định tính duy nhất Offline (`check_uniqueness_detailed`)

Bảng dưới đây trích xuất từ `experiments/results/uniqueness.csv` của đợt `official-v2` (mã hóa toàn bộ $N^2$ manh mối qua `encode_clues` không kèm nhãn ẩn, tìm nghiệm đầu rồi chặn duy nhất các biến chính $1 \dots N^2$):

| Puzzle ID | Size | Status | Primary Vars | Aux Vars | Full-Clue Clauses | SAT Calls | Decisions | Propagations | Backtracks | Solver Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | `UNIQUE` | 9 | 0 | 17 | 2 | 0 | 18 | 0 | 0.000088 |
| `puzzle_3x3_counting` | $3 \times 3$ | `UNIQUE` | 9 | 0 | 126 | 2 | 0 | 18 | 0 | 0.000588 |
| `puzzle_4x4_extensions` | $4 \times 4$ | `UNIQUE` | 16 | 2 | 42 | 2 | 0 | 36 | 0 | 0.000332 |
| `puzzle_4x4_mixed` | $4 \times 4$ | `UNIQUE` | 16 | 0 | 83 | 2 | 0 | 32 | 0 | 0.000476 |
| `puzzle_5x5_chain` | $5 \times 5$ | `UNIQUE` | 25 | 0 | 49 | 2 | 0 | 50 | 0 | 0.000492 |
| `puzzle_5x5_mixed` | $5 \times 5$ | `UNIQUE` | 25 | 14 | 186 | 2 | 0 | 75 | 0 | 0.001490 |

> **Nhận xét đối chiếu:** Ở trạng thái cuối của lượt chơi Gameplay (khi toàn bộ $N^2$ thẻ đã được mở để thực hiện truy vấn kiểm tra tính nhất quán cuối cùng), số mệnh đề đỉnh `peak_clauses` luôn bằng đúng `full_clue_clauses` $+ N^2$ trên cả 6 màn bộ nộp ($17 + 9 = 26$ trên `demo_3x3_chain`, $126 + 9 = 135$ trên `puzzle_3x3_counting`, $42 + 16 = 58$ trên `puzzle_4x4_extensions`, $83 + 16 = 99$ trên `puzzle_4x4_mixed`, $49 + 25 = 74$ trên `puzzle_5x5_chain`, và $186 + 25 = 211$ trên `puzzle_5x5_mixed`), do $KB$ công khai lúc đó chứa toàn bộ $N^2$ manh mối cộng thêm $N^2$ mệnh đề đơn từ `known_verdicts`. Tương tự, `peak_auxiliary_variables` trong Gameplay khớp với `auxiliary_variables` của Uniqueness Offline (`0, 0, 2, 0, 0, 14`) vì các mệnh đề đơn từ phán quyết đã biết không sinh thêm biến phụ.

---

## 6. Phân tích Hiệu năng, Lỗi, Timeout và Hạn chế

1. **Quy luật tăng số lượng lời gọi SAT theo kích thước bàn cờ ($O(N^4)$ SAT calls)**:
   - Tại một bước có $U$ ô chưa mở, `LogicAgent.classify` thực hiện $1$ truy vấn nhất quán cộng $2U$ truy vấn phản chứng. Khi nộp bước đi `FORCED` sang `GameEngine.submit`, Engine thực hiện lại một lượt `classify` độc lập trên cùng trạng thái với $1 + 2U$ truy vấn nữa. Khi toàn bộ thẻ đã mở ($U=0$), Agent thực hiện thêm $1$ truy vấn nhất quán cuối cùng để xác nhận `SOLVED`.
   - Do đó, với bàn cờ $N \times N$ bắt đầu từ $1$ thẻ mở đầu ($U$ giảm dần từ $N^2 - 1$ về $1$), tổng số lời gọi SAT trong một ván giải thành công là hằng số theo $N$:
     $$\text{SAT Calls}(N) = 1 + \sum_{U=1}^{N^2 - 1} 2(1 + 2U) = 2N^4 - 1$$
     Thay số: với $N=3 \implies 2(81) - 1 = 161$ calls; với $N=4 \implies 2(256) - 1 = 511$ calls; với $N=5 \implies 2(625) - 1 = 1249$ calls. Kết quả thực nghiệm khớp tuyệt đối với công thức lý thuyết này.
2. **Hiệu quả của Unit Propagation so với Branching (`decisions`)**:
   - Trên 3/6 màn bộ nộp (`demo_3x3_chain`, `puzzle_4x4_extensions`, `puzzle_5x5_chain`), bộ giải DPLL đạt `decisions = 0` và `backtracks = 0` trong suốt 161–1249 lời gọi SAT: mọi suy luận phản chứng (kể cả trên chuỗi cổng XOR 3-CNF có biến phụ của `PARITY` ở `puzzle_4x4_extensions` và chuỗi dài 24 bước trên `puzzle_5x5_chain`) đều được giải quyết triệt để ngay ở bước lan truyền đơn vị (`_propagate`).
   - Trên ba màn tập trung nhiều manh mối đếm tổ hợp (`puzzle_3x3_counting` với 135 mệnh đề đỉnh, `puzzle_4x4_mixed` với 99 mệnh đề đỉnh và `puzzle_5x5_mixed` với 211 mệnh đề đỉnh cùng 14 biến phụ XOR), các mệnh đề tổ hợp có độ dài $\ge 3$ literals chưa rút gọn ngay thành mệnh đề đơn khi mới mở ít thẻ, nên DPLL cần phân nhánh (`decisions = 10` ở $3 \times 3$, `488` ở $4 \times 4$, `1122` ở $5 \times 5$; vẫn giữ `backtracks = 0`), làm thời gian chạy cao hơn khoảng $2.58\times$ ở $3 \times 3$ ($0.018237\text{s}$ so với $0.007073\text{s}$), $1.76\times$ ở $4 \times 4$ ($0.065243\text{s}$ so với $0.037131\text{s}$) và $2.80\times$ ở $5 \times 5$ ($0.322461\text{s}$ so với $0.115122\text{s}$).
3. **Các trường hợp dừng và lỗi đã kiểm chứng**:
   - **Thiếu thông tin (`STUCK`)**: Khi các manh mối đã mở không đủ ép buộc bất kỳ ô chưa mở nào (ví dụ `clue_A1` chỉ lặp lại `FACT A1 = INNOCENT`), vòng giải dừng an toàn ở trạng thái `STUCK` sau 17 truy vấn SAT đầu tiên mà không đoán mò.
   - **Hết thời gian (`TIMEOUT`) và lỗi vận hành (`ERROR`)**: Khi vượt ngưỡng `sat_timeout_seconds` hoặc `run_timeout_seconds`, `SolverTimeoutError` dừng lượt giải mà không làm hỏng trạng thái Engine hay mất lịch sử truy vấn trước đó.
4. **Hạn chế hiện tại và hướng cải tiến**:
   - *Chi phí thẩm định lại toàn bảng ở Engine*: Việc `GameEngine.submit` gọi lại `classify` trên toàn bộ $U$ ô chưa mở giúp tái sử dụng trọn vẹn giao diện `PublicClassifier`, nhưng làm nhân đôi số lời gọi SAT mỗi bước. Nếu cần tối ưu cho bàn cờ lớn, Engine chỉ cần chạy tối đa 2 truy vấn SAT (`KB` và `KB \land \neg\text{lit}(\text{cell}, \text{verdict})`) cho đúng ô đang được nộp.
   - *Mã hóa tổ hợp cho manh mối đếm*: Số mệnh đề $\binom{|R|}{k+1}$ tăng nhanh nếu vùng $R$ lớn (trên 20 ô). Trên các lưới $3 \times 3$, $4 \times 4$ và $5 \times 5$ hiện tại, vùng `NEIGHBORS` có tối đa 8 ô (như tâm `B2` trong `puzzle_3x3_counting` sinh $\binom{8}{6} + \binom{8}{4} = 98$ mệnh đề cho `EXACTLY` $k=3$), các vùng `ROW`/`COLUMN` có tối đa 5 ô trên lưới $5 \times 5$, và `EXPLICIT` trong tập dữ liệu có tối đa 4 ô (`puzzle_3x3_counting`), trong khi Encoder kiểm tra và từ chối tường minh mọi clue vượt ngưỡng một triệu mệnh đề (được kiểm thử biên với vùng 25 ô, $k=12$ trong `tests/test_encoder.py`). Trong đợt `official-v2`, cả 6 màn bộ nộp đều chạy tốt dưới ngưỡng 5s mỗi SAT call với tổng thời gian gameplay dưới $0.33\text{s}$ (cao nhất $0.322461\text{s}$ trên `puzzle_5x5_mixed`) và uniqueness offline dưới $0.002\text{s}$ (cao nhất $0.001490\text{s}$).

---

## 7. Tệp triển khai và Lệnh tái lập kết quả

- [Phân giải vùng và COMMON_NEIGHBORS](../Source/griductive/core/regions.py)
- [Mô hình Puzzle, Card và SubmissionResult](../Source/griductive/game/models.py)
- [Bộ tải và kiểm định JSON Puzzle](../Source/griductive/game/loader.py)
- [GameEngine và giao thức mở thẻ](../Source/griductive/game/engine.py)
- [Tập 8 puzzle, bộ nộp `submission.txt` và tài liệu dữ liệu](../data/puzzles/README.md)
- [Danh sách 6 màn bộ nộp 2–2–2](../data/puzzles/submission.txt)
- [Experiment Runner và xuất CSV/Metadata](../experiments/runner.py)
- [Kết quả đo `official-v2` từ source commit sạch (`results.csv`, `run_metadata.json`, `uniqueness.csv`)](../experiments/results/results.csv)
- [Kiểm thử vùng, loader, Engine, dataset và runner](../tests/test_experiments.py)
- [Kiểm định bắt buộc bộ nộp 6 màn bằng SAT](../tests/test_submission_uniqueness.py)

Chạy kiểm thử và tái tạo bộ kết quả thực nghiệm `official-v2` từ thư mục gốc repository:

```powershell
$env:PYTHONPATH = "Source"
python -m unittest discover -s tests -p "test_*.py" -q
$puzzles = @(Get-Content -LiteralPath "data/puzzles/submission.txt" | ForEach-Object {
    $name = $_.Trim()
    if ($name -and -not $name.StartsWith("#")) { "data/puzzles/$name" }
})
$outDir = "outputs/official-v2"
python experiments/runner.py --puzzles $puzzles --out-dir $outDir --configuration default --run-id official-v2 --sat-timeout 5 --require-clean-source --uniqueness-out "$outDir/uniqueness.csv"
if ($LASTEXITCODE -ne 0) { throw "Runner thất bại. Dừng cập nhật kết quả." }
Copy-Item "$outDir/results.csv", "$outDir/uniqueness.csv", "$outDir/run_metadata.json" -Destination "experiments/results/" -Force
```


### Bổ sung sau review runner

Run-level timeout trước khi DPLL được gọi không phải một SAT call; trace không xuất query TIMEOUT giả cho trường hợp đó. Khi DPLL đã bắt đầu thì giữ partial stats thật. Test kiểm tra cả budget hết ngay sau encode (0 SAT calls), trong Agent (3 calls thật thay vì 4 request) và khi Engine bắt đầu verify (giữ 17 AGENT queries, không reveal).

Pha uniqueness không còn bỏ qua Exception: ghi ERROR/TIMEOUT rõ trong CSV offline/metadata, để trống measurements chưa biết, không giữ CSV cũ và báo CLI thất bại khi pha offline yêu cầu lỗi. Các kết quả gameplay được giữ riêng.

Metadata bổ sung git_dirty và CLI có --require-clean-source để chỉ đo chính thức từ revision đã commit, sạch. Các bảng phía trên đã được đồng bộ từ CSV của đợt `official-v2` đo trên commit code sạch `c96422f` (`c96422fa14536d9fd28776ea35b91f497d65dcc6`, thời điểm `2026-11-25T18:42:38+07:00`); metadata ghi `git_dirty=false`. Thời gian đo là giá trị quan sát của đợt chạy này, không thay bằng runtime của lần cũ.
