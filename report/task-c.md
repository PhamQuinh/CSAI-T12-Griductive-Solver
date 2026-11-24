# Biểu diễn Logic Mệnh đề, Ngữ nghĩa Manh mối và Mã hóa CNF

Phụ trách: Thân Nguyễn Quang Triệu — 24120475. Phần này trình bày cơ sở toán học và triển khai của Task C (Gói C), bao gồm biểu diễn biến mệnh đề, bộ đánh giá ngữ nghĩa trực tiếp (`evaluate_clue`), bộ mã hóa tự động sang dạng chuẩn hội CNF (`encode_clues`, `encode_public_state`), phép biến đổi chi tiết (CNF derivations) cho manh mối nhị phân, manh mối đếm và phần mở rộng tính chẵn lẻ `PARITY`.

## 1. Biểu diễn Biến Mệnh đề (Propositional Variables)

Trên bàn cờ kích thước $N \times N$, mỗi ô ứng với một nhân vật ở cột $c \in \{1, \dots, N\}$ (tương ứng chữ cái `A..Z`) và hàng $r \in \{1, \dots, N\}$. Ta định nghĩa biến mệnh đề chính (primary Boolean variable) $C_{r,c}$ thông qua ánh xạ song ánh theo thứ tự row-major:

$$\text{id}(r, c) = (r - 1) \times N + c \in \{1, 2, \dots, N^2\}$$

Ý nghĩa của mỗi biến chính $C_i$ ($1 \le i \le N^2$):
- $C_i = \text{True}$ (literal dương $+i$): Nhân vật tại ô tương ứng là **Tội phạm (`CRIMINAL`)**.
- $C_i = \text{False}$ (literal âm $-i$): Nhân vật tại ô tương ứng là **Vô tội (`INNOCENT`)**.

### Phân tách biến chính và biến phụ (Auxiliary Variables)
- **Biến chính (`primary_count`)**: Luôn cố định bằng $N^2$ cho bàn cờ $N \times N$, bất kể biến đó đã xuất hiện trong các mệnh đề hiện tại hay chưa.
- **Biến phụ (`auxiliary_count`)**: Khi mã hóa các ràng buộc phức tạp như chuỗi cổng XOR của manh mối `PARITY`, bộ mã hóa cấp phát tuần tự các biến phụ bắt đầu từ $N^2 + 1, N^2 + 2, \dots$ trong phạm vi từng cơ sở tri thức (KB).
- Việc tách bạch dải ID $[1, N^2]$ và $[N^2 + 1, N^2 + \text{auxiliary\_count}]$ giúp `LogicAgent` chỉ phân loại trên các nhân vật thật và giúp bộ kiểm tra tính duy nhất (`check_uniqueness`) chỉ chặn nghiệm trên các biến chính.

---

## 2. Ngữ nghĩa Trực tiếp của Ngôn ngữ Manh mối (Direct Semantics)

Cho một phép gán hoàn chỉnh $\alpha: \text{Cells} \to \{\text{False}, \text{True}\}$ (trong đó $\text{True} = 1, \text{False} = 0$). Mọi manh mối đã mở đều là **đúng**, bất kể chủ sở hữu thẻ là tội phạm hay vô tội. Hàm `evaluate_clue(clue, assignment, size)` kiểm tra trực tiếp giá trị chân lý của manh mối trên $\alpha$ mà không thông qua CNF hay SAT solver:

| Loại manh mối (`ClueType`) | Tham số | Điều kiện đúng trên phép gán hoàn chỉnh $\alpha$ |
| --- | --- | --- |
| `FACT` | `people = (p,)`, `status = s` | $\alpha(p) = \text{True}$ nếu $s = \text{CRIMINAL}$; $\alpha(p) = \text{False}$ nếu $s = \text{INNOCENT}$ |
| `SAME` | `people = (p, q)` ($p \neq q$) | $\alpha(p) = \alpha(q)$ |
| `DIFFERENT` | `people = (p, q)` ($p \neq q$) | $\alpha(p) \neq \alpha(q)$ |
| `EXACTLY` | `region = R`, $0 \le k \le \|R\|$ | $\sum_{u \in R} \mathbb{I}[\alpha(u) = \text{True}] = k$ |
| `AT_LEAST` | `region = R`, $0 \le k \le \|R\|$ | $\sum_{u \in R} \mathbb{I}[\alpha(u) = \text{True}] \ge k$ |
| `AT_MOST` | `region = R`, $0 \le k \le \|R\|$ | $\sum_{u \in R} \mathbb{I}[\alpha(u) = \text{True}] \le k$ |
| `PARITY` *(Mở rộng)* | `region = R`, `odd` $\in \{\text{True}, \text{False}\}$ | $\left(\sum_{u \in R} \mathbb{I}[\alpha(u) = \text{True}] \bmod 2 = 1\right) \iff \text{odd}$ |

Tập ô $R$ được phân giải thành danh sách ô không trùng theo thứ tự row-major thông qua `resolve_region(region, size)` cho cả 4 vùng chuẩn (`ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT`) và vùng mở rộng `COMMON_NEIGHBORS`.

---

## 3. Xây dựng Cơ sở Tri thức ($KB_t$) và Biến đổi CNF (CNF Derivations)

Tại bước suy luận $t$, cơ sở tri thức công khai $KB_t$ được xây dựng tự động từ trạng thái công khai `PublicState`:

$$KB_t = \left( \bigwedge_{(u, s) \in \text{known\_verdicts}} \text{UnitClause}(u, s) \right) \land \left( \bigwedge_{c \in \text{revealed\_clues}} \text{CNF}(c) \right)$$

Trong đó mỗi trạng thái đã biết $(u, \text{CRIMINAL})$ sinh mệnh đề đơn `(var(u),)` và $(u, \text{INNOCENT})$ sinh mệnh đề đơn `(-var(u),)`.

### 3.1. Biến đổi CNF cho Manh mối Đơn và Nhị phân (`FACT`, `SAME`, `DIFFERENT`)

- **`FACT(p, status)`**: Gọi $x = \text{var}(p)$.
  - Nếu `status == CRIMINAL`: mệnh đề đơn $(x)$.
  - Nếu `status == INNOCENT`: mệnh đề đơn $(\neg x)$.

- **Derivation cho Binary Clue 1 — `SAME(p, q)`**:
  Gọi $x = \text{var}(p), y = \text{var}(q)$ với $p \neq q$. Hai nhân vật có cùng trạng thái khi và chỉ khi $x \leftrightarrow y$:
  $$\begin{aligned}
  x \leftrightarrow y &\equiv (x \to y) \land (y \to x) \\
  &\equiv (\neg x \lor y) \land (x \lor \neg y)
  \end{aligned}$$
  Biểu diễn CNF gồm 2 mệnh đề 2-literal: `(-x, y)` và `(x, -y)`.

- **Derivation cho Binary Clue 2 — `DIFFERENT(p, q)`**:
  Hai nhân vật có trạng thái khác nhau khi và chỉ khi $x \oplus y$ (một người là tội phạm, một người vô tội):
  $$\begin{aligned}
  x \oplus y &\equiv \neg(x \leftrightarrow y) \\
  &\equiv (x \lor y) \land (\neg x \lor \neg y)
  \end{aligned}$$
  Biểu diễn CNF gồm 2 mệnh đề 2-literal: `(x, y)` và `(-x, -y)`.

### 3.2. Biến đổi CNF cho Manh mối Đếm (`AT_LEAST`, `AT_MOST`, `EXACTLY`)

Giả sử vùng $R$ sau khi phân giải có $n = |R|$ ô với các biến mệnh đề tương ứng $V = (v_1, v_2, \dots, v_n)$ và tham số nguyên $k$ thỏa $0 \le k \le n$.

1. **`AT_LEAST(k, R)` ($\sum_{i=1}^n v_i \ge k$)**:
   - **Lập luận**: Để có ít nhất $k$ biến nhận giá trị `True`, không được phép có $(n - k + 1)$ biến nào cùng nhận giá trị `False`. Nói cách khác, trong mọi tập con $S \subseteq V$ có kích thước $|S| = n - k + 1$, phải có ít nhất một biến trong $S$ bằng `True`:
     $$\text{CNF}(\text{AT\_LEAST}(k, R)) = \bigwedge_{\substack{S \subseteq V \\ |S| = n - k + 1}} \left( \bigvee_{v \in S} v \right)$$
   - Số lượng mệnh đề sinh ra là $\binom{n}{n - k + 1} = \binom{n}{k - 1}$, mỗi mệnh đề có độ dài $n - k + 1$.
   - **Trường hợp biên**:
     - Khi $k = 0$: $\binom{n}{n + 1} = 0$ mệnh đề (ràng buộc $\sum v_i \ge 0$ luôn đúng, trả về danh sách clause rỗng).
     - Khi $k = n$: $\binom{n}{1} = n$ mệnh đề đơn $(v_1) \land (v_2) \land \dots \land (v_n)$.

2. **`AT_MOST(k, R)` ($\sum_{i=1}^n v_i \le k$)**:
   - **Lập luận**: Để có nhiều nhất $k$ biến nhận giá trị `True`, không được phép có $(k + 1)$ biến nào cùng nhận giá trị `True`. Tức là trong mọi tập con $S \subseteq V$ có kích thước $|S| = k + 1$, phải có ít nhất một biến bằng `False`:
     $$\text{CNF}(\text{AT\_MOST}(k, R)) = \bigwedge_{\substack{S \subseteq V \\ |S| = k + 1}} \left( \bigvee_{v \in S} \neg v \right)$$
   - Số lượng mệnh đề sinh ra là $\binom{n}{k + 1}$, mỗi mệnh đề có độ dài $k + 1$.
   - **Trường hợp biên**:
     - Khi $k = 0$: $\binom{n}{1} = n$ mệnh đề đơn $(\neg v_1) \land (\neg v_2) \land \dots \land (\neg v_n)$.
     - Khi $k = n$: $\binom{n}{n + 1} = 0$ mệnh đề (ràng buộc $\sum v_i \le n$ luôn đúng).

3. **`EXACTLY(k, R)` ($\sum_{i=1}^n v_i = k$)**:
   - Được hợp thành trực tiếp từ cận dưới và cận trên:
     $$\left(\sum_{i=1}^n v_i = k\right) \equiv \text{AT\_LEAST}(k, R) \land \text{AT\_MOST}(k, R)$$
   - Tổng số mệnh đề sinh ra là $\binom{n}{n - k + 1} + \binom{n}{k + 1}$.

- **Ví dụ minh họa cụ thể (Derivation cho Counting Clue)**:
  Xét manh mối `EXACTLY(k = 1, ROW 1)` trên bàn cờ $3 \times 3$.
  - Vùng `ROW 1` gồm 3 ô `(A1, B1, C1)` ứng với các biến $V = (1, 2, 3)$, $n = 3, k = 1$.
  - Phần `AT_LEAST(1, {1, 2, 3})`: kích thước tập con $n - k + 1 = 3 - 1 + 1 = 3$, sinh $\binom{3}{3} = 1$ mệnh đề:
    $$(1 \lor 2 \lor 3)$$
  - Phần `AT_MOST(1, {1, 2, 3})`: kích thước tập con $k + 1 = 2$, sinh $\binom{3}{2} = 3$ mệnh đề:
    $$(\neg 1 \lor \neg 2) \land (\neg 1 \lor \neg 3) \land (\neg 2 \lor \neg 3)$$
  - Kết hợp lại, `EXACTLY(1, ROW 1)` tạo ra 4 mệnh đề: `(1, 2, 3)`, `(-1, -2)`, `(-1, -3)`, `(-2, -3)`.

### 3.3. Biến đổi CNF cho Mở rộng `PARITY` bằng Chuỗi XOR và Biến phụ Tseitin

Manh mối `PARITY(region = R, odd)` ràng buộc tính chẵn/lẻ của số tội phạm trong vùng $V = (v_1, v_2, \dots, v_n)$:
$$v_1 \oplus v_2 \oplus \dots \oplus v_n \leftrightarrow \text{odd}$$

Nếu khai triển trực tiếp không dùng biến phụ, công thức XOR của $n$ biến cần $2^{n-1}$ mệnh đề độ dài $n$. Để giữ kích thước mệnh đề tối đa là 3 literals (3-CNF) và số mệnh đề tuyến tính theo $n$, nhóm áp dụng phép biến đổi Tseitin theo chuỗi cổng XOR:

- **Trường hợp $n = 0$ (vùng rỗng, ví dụ `COMMON_NEIGHBORS` của hai ô không giao nhau)**:
  Tổng số tội phạm bằng $0$ (chẵn). Nếu `odd == False` thì luôn đúng (sinh $0$ clause); nếu `odd == True` thì mâu thuẫn (sinh mệnh đề rỗng `()` biểu thị UNSAT).
- **Trường hợp $n = 1$ ($V = (v_1)$)**:
  Sinh 1 mệnh đề đơn `(v_1,)` nếu `odd == True`, hoặc `(-v_1,)` nếu `odd == False` (0 biến phụ).
- **Trường hợp $n = 2$ ($V = (v_1, v_2)$)**:
  - Nếu `odd == True` ($v_1 \oplus v_2$): `(v_1, v_2)` và `(-v_1, -v_2)` (0 biến phụ).
  - Nếu `odd == False` ($v_1 \leftrightarrow v_2$): `(-v_1, v_2)` và `(v_1, -v_2)` (0 biến phụ).
- **Trường hợp $n \ge 3$ ($V = (v_1, v_2, \dots, v_n)$)**:
  Cấp phát $n - 2$ biến phụ mới $a_1, a_2, \dots, a_{n-2}$ (với ID $> N^2$) để lưu tổng XOR trung gian:
  $$\begin{aligned}
  a_1 &\leftrightarrow (v_1 \oplus v_2) \\
  a_2 &\leftrightarrow (a_1 \oplus v_3) \\
  &\;\;\vdots \\
  a_{n-2} &\leftrightarrow (a_{n-3} \oplus v_{n-1})
  \end{aligned}$$
  Mỗi cổng $z \leftrightarrow (x \oplus y)$ được chuyển thành **4 mệnh đề 3-CNF**:
  $$\begin{aligned}
  z \leftrightarrow (x \oplus y) &\equiv \big(z \to (x \oplus y)\big) \land \big((x \oplus y) \to z\big) \\
  &\equiv (\neg x \lor \neg y \lor \neg z) \land (\neg x \lor y \lor z) \land (x \lor \neg y \lor z) \land (x \lor y \lor \neg z)
  \end{aligned}$$
  Cuối cùng, kết nối biến trung gian cuối $a_{n-2}$ với biến $v_n$ bằng 2 mệnh đề 2-literal:
  - Nếu `odd == True` ($a_{n-2} \oplus v_n$): `(a_{n-2}, v_n)` và `(-a_{n-2}, -v_n)`.
  - Nếu `odd == False` ($a_{n-2} \leftrightarrow v_n$): `(-a_{n-2}, v_n)` và `(a_{n-2}, -v_n)`.

  Như vậy, với mọi $n \ge 2$, một manh mối `PARITY` trên vùng $n$ ô sử dụng đúng $n - 2$ biến phụ và $4(n - 2) + 2 = 4n - 6$ mệnh đề. Với mỗi phép gán biến chính $(v_1, \dots, v_n)$, các biến phụ $a_i$ được xác định duy nhất theo giá trị cổng XOR, bảo đảm tính tương đương thỏa mãn (equisatisfiability) hoàn toàn trên tập biến chính.

---

## 4. Thống kê Biến và Mệnh đề CNF trên Tập Dữ liệu của Nhóm

Bảng dưới đây thống kê số biến chính (`primary_count`), số biến phụ (`auxiliary_count`) và số mệnh đề (`clauses`) được sinh tự động bởi `encode_public_state` (ở trạng thái khởi đầu `initial_clauses` và đỉnh `peak_clauses`) cùng `encode_clues` (trên toàn bộ tập manh mối `full_clue_clauses`) đối với các màn chơi $3 \times 3$, $4 \times 4$ và $5 \times 5$:

| Puzzle ID | Kích thước | Vai trò trong bộ nộp | Biến chính ($N^2$) | Biến phụ (`full_clue_aux`) | Clauses ban đầu (`initial_clauses`) | Clauses toàn màn (`full_clue_clauses`) | Clauses đỉnh (`peak_clauses`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `demo_3x3_chain` | $3 \times 3$ | Bộ nộp 2–2–2 | 9 | 0 | 3 | 17 | 26 |
| `puzzle_3x3_counting` | $3 \times 3$ | Bộ nộp 2–2–2 | 9 | 0 | 4 | 126 | 135 |
| `puzzle_3x3_extensions` | $3 \times 3$ | Kiểm thử nội bộ | 9 | 3 | 2 | 28 | 37 |
| `puzzle_4x4_basic` | $4 \times 4$ | Kiểm thử nội bộ | 16 | 0 | 3 | 43 | 59 |
| `puzzle_4x4_mixed` | $4 \times 4$ | Bộ nộp 2–2–2 | 16 | 0 | 4 | 83 | 99 |
| `puzzle_4x4_extensions` | $4 \times 4$ | Bộ nộp 2–2–2 | 16 | 2 | 3 | 42 | 58 |
| `puzzle_5x5_chain` | $5 \times 5$ | Bộ nộp 2–2–2 | 25 | 0 | 3 | 49 | 74 |
| `puzzle_5x5_mixed` | $5 \times 5$ | Bộ nộp 2–2–2 | 25 | 14 | 5 | 186 | 211 |

Trên bàn cờ $5 \times 5$ (`puzzle_5x5_mixed`):
- Các manh mối đếm `EXACTLY(k=2)` hoặc `EXACTLY(k=3)` trên một hàng hoặc một cột ($n = 5$ ô) sinh $\binom{5}{4} + \binom{5}{3} = 5 + 10 = 15$ mệnh đề; `AT_LEAST(k=3)` trên hàng 5 ô sinh $\binom{5}{3} = 10$ mệnh đề.
- Mỗi manh mối `PARITY` trên một hàng hoặc một cột ($n = 5$ ô) cấp phát $n - 2 = 3$ biến phụ Tseitin và sinh $4(5 - 2) + 2 = 14$ mệnh đề; mỗi manh mối `PARITY` trên vùng `COMMON_NEIGHBORS` gồm $n = 3$ ô (ví dụ giao hàng xóm của `A2` và `C2` là `B1, B2, B3`) cấp phát $3 - 2 = 1$ biến phụ và sinh $4(3 - 2) + 2 = 6$ mệnh đề. Tổng cộng 4 manh mối `PARITY` hàng/cột và 2 manh mối `PARITY` giao hàng xóm trên `puzzle_5x5_mixed` sử dụng $4 \times 3 + 2 \times 1 = 14$ biến phụ (IDs `26..39`), hoàn toàn tách biệt với 25 biến chính (`1..25`).
- Ở bước cuối của lượt giải khi cả $N^2$ thẻ đều đã mở, cơ sở tri thức công khai chứa toàn bộ manh mối cộng thêm $N^2$ mệnh đề đơn từ `known_verdicts`, nên luôn thỏa mãn bất biến $\text{peak\_clauses} = \text{full\_clue\_clauses} + N^2$ (ví dụ $186 + 25 = 211$ trên `puzzle_5x5_mixed`).

---

## 5. Kiểm thử và Xác minh Độc lập

Toàn bộ phần triển khai Gói C được kiểm thử tự động trong `tests/test_semantics.py` và `tests/test_encoder.py`:
- **Kiểm chứng vét cạn (Exhaustive Equivalence Verification)**: Đối chiếu kết quả của `evaluate_clue(clue, A, 3)` với sự tồn tại nghiệm của `encode_clues((clue,), 3)` trên toàn bộ $2^9 = 512$ phép gán biến chính cho mọi loại manh mối (`FACT`, `SAME`, `DIFFERENT`, `EXACTLY`, `AT_LEAST`, `AT_MOST`, `PARITY`), mọi loại vùng (`ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT`, `COMMON_NEIGHBORS`) và **mọi** $k \in [0, |R|]$ (với $|R|$ lấy từ `resolve_region`, không suy ra từ encoder).
- **Vùng rỗng ($|R| = 0$)**: Có test riêng cho cả ba manh mối đếm (`EXACTLY`, `AT_LEAST`, `AT_MOST` với $k=0$, và $k=\pm 1$ bị từ chối) và cho `PARITY` (chẵn: không sinh clause; lẻ: clause rỗng), ở cả `evaluate_clue` lẫn `encode_clues` trên bàn $4 \times 4$ (`COMMON_NEIGHBORS` của `A1` và `D4`).
- **Kiểm tra kiểu `Verdict`**: `FACT.status` và `known_verdicts` bắt buộc là enum `Verdict` xác định; chuỗi `"CRIMINAL"`, `"INNOCENT"`, `UNKNOWN`, `None`, `bool`, `int` bị từ chối bằng `PuzzleValidationError` ở cả Encoder lẫn evaluator (không chuẩn hóa ngầm).
- **Kiểm chứng nhiều manh mối `PARITY` đồng thời**: Xác nhận các biến phụ được cấp phát tuần tự bắt đầu từ $N^2 + 1$ không va chạm ID và giao của các tập nghiệm khớp tuyệt đối với bộ đánh giá ngữ nghĩa trực tiếp.
- **Đối chiếu acceptance reference**: So sánh tập mệnh đề của trạng thái đầu `demo_3x3_chain` với `initial_cnf_reference` không phụ thuộc thứ tự mệnh đề/literal.
- **Bàn $4 \times 4$**: Nghiệm lưu sẵn được ánh xạ qua `cell_to_variable` (không giả định thứ tự `puzzle.cards`), biến phụ bắt đầu tại `primary_count + 1`; đổi giá trị bất kỳ một ô làm CNF vô nghiệm.

> **Phạm vi của test tích hợp:** test `test_encoder_with_test_oracle_solves_all_3x3_puzzles` dùng `ExhaustiveSatOracle` (công cụ chỉ dành cho test, giới hạn 12 biến), **không** dùng DPLL của Gói B, nên chỉ chứng minh việc nối Encoder–Agent–Engine–Controller trên bàn $3 \times 3$. Việc ghép với DPLL thật (6/6 puzzle $3\times3$ và $4\times4$ đều `UNIQUE` và `SOLVED`) được chạy riêng trong lượt review chung của nhóm và không được tính là kết quả của riêng Gói C.

### Giới hạn của mã hóa tổ hợp

`AT_LEAST`/`AT_MOST`/`EXACTLY` dùng mã hóa tổ hợp trực tiếp nên số mệnh đề là hệ số nhị thức (ví dụ `EXACTLY` $k=12$ trên 25 ô cần khoảng 9,7 triệu mệnh đề). `encode_clues` từ chối một manh mối cần hơn `MAX_COMBINATORIAL_CLAUSES = 1\,000\,000` mệnh đề bằng `PuzzleValidationError` có nêu clue ID, thay vì cạn bộ nhớ. Mọi manh mối trong bộ dữ liệu của nhóm (bàn $3\times3$, $4\times4$ và hàng/cột/lân cận của $5\times5$) nằm xa dưới ngưỡng này; nếu cần vùng lớn hơn, phải đổi sang mã hóa dùng biến phụ (bộ đếm tuần tự).

## 6. Tệp triển khai

- [Cấu trúc dữ liệu CNF](../Source/griductive/logic/cnf.py)
- [Đánh giá ngữ nghĩa trực tiếp](../Source/griductive/logic/semantics.py)
- [Bộ mã hóa CNF và mở rộng PARITY](../Source/griductive/logic/encoder.py)
- [Kiểm thử ngữ nghĩa](../tests/test_semantics.py)
- [Kiểm thử bộ mã hóa CNF](../tests/test_encoder.py)
