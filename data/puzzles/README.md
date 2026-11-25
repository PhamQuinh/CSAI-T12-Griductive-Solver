# Puzzle JSON — Task D

Đã có [demo_3x3_chain.json](demo_3x3_chain.json) làm puzzle tích hợp chung. Nó được kiểm chứng bằng vét cạn độc lập, chưa có nghĩa loader/Encoder/DPLL/Engine đã chạy được. Phúc phụ trách loader/schema; Triệu review clue, Quỳnh dùng public snapshot, Thái dùng metadata.

## Dạng JSON đã chốt phiên bản đầu

- id: mã màn duy nhất; size: kích thước N.
- cards: đúng N*N phần tử, mỗi phần tử có character, hidden_status, hidden_clue.
- character: cell, name, profession. Bố trí tên theo thứ tự alphabet như đề; tọa độ duy nhất và đầy đủ.
- hidden_status: CRIMINAL hoặc INNOCENT, không dùng UNKNOWN.
- hidden_clue: id duy nhất, kind và các tham số đúng kiểu.
- initially_revealed: danh sách cell không trùng; Engine công khai cả status và clue của các thẻ này.

Ví dụ **một thẻ**, không phải puzzle hoàn chỉnh để chơi:

```json
{
  "character": {"cell": "A1", "name": "Abel", "profession": "Cook"},
  "hidden_status": "INNOCENT",
  "hidden_clue": {
    "id": "clue_A1",
    "kind": "EXACTLY",
    "k": 1,
    "region": {"kind": "ROW", "row": 1}
  }
}
```

Tên trường khớp dataclass hiện tại: kind, không dùng type xen kẽ. Đọc UTF-8 bằng json trong thư viện chuẩn, không thêm dependency JSON Schema. Mảng JSON chuyển thành tuple khi dựng dataclass. Parser phải kiểm tra trường thừa/sai kiểu, không tự sửa chữ hoa, tọa độ hoặc tên trường. Không coi bool là số nguyên hợp lệ cho size/k. Muốn đổi hợp đồng phải báo các bên dùng.

Quy ước FACT/SAME/DIFFERENT/PARITY và Region nằm ở docs/architecture.md. Không lưu công thức CNF viết tay thay clue. Validator phải kiểm tra cả schema, tham chiếu, k và truth của clue dưới đáp án.

## Tập dữ liệu

Mục tiêu nhóm: 3 màn 3×3 và 3 màn 4×4, có minh họa đủ sáu clue/bốn vùng/hai mở rộng; 5×5 chỉ tùy chọn. Số lượng này là mục tiêu nhóm, không phải số lượng đề ấn định.

Mỗi puzzle dùng demo cần kiểm định: mọi clue đúng; tính duy nhất full clue set; reveal loop từ thông tin ban đầu giải được. Có nhiều model hoặc bị kẹt phải được phát hiện, không cho Agent đoán.

Fixture lỗi/thiếu thông tin dùng để kiểm thử có chủ đích, tách khỏi tập puzzle hợp lệ; không sửa validator để âm thầm chấp nhận dữ liệu hỏng.

## Puzzle tích hợp chung

ID demo_3x3_chain, ban đầu chỉ mở A1. Thứ tự row-major: A1, B1, C1, A2, B2, C2, A3, B3, C3; tên Abel, Bea, Clara, Derek, Eliza, Franz, Grant, Hannah, Ivy.

A1 vô tội và clue_A1 yêu cầu đúng một tội phạm trong A1/B1, nên B1 là tội phạm. Các clue tiếp theo nối SAME/DIFFERENT thành chuỗi. C3 chứa FACT A1 vô tội, làm full clue set có nghiệm duy nhất kể cả không thêm givens ban đầu.

Chuỗi 8 reveal: B1 CRIMINAL → C1 CRIMINAL → A2 INNOCENT → B2 INNOCENT → C2 CRIMINAL → A3 CRIMINAL → B3 INNOCENT → C3 INNOCENT.

Màn này cố ý đơn giản cho tích hợp, chưa bao phủ AT_LEAST/AT_MOST/PARITY hoặc mọi loại vùng. Những phần đó cần puzzle/test riêng.

Kết quả nghiệm thu máy đọc nằm ở tests/fixtures/demo_3x3_chain_expected.json. Reference CNF trong tests chỉ để đối chiếu, không được dùng trong runtime thay Encoder. Mỗi ca submit ban đầu phải chạy từ game mới/Restart.

## Danh Sách 6 Puzzle Chuẩn Hóa Đã Được Kiểm Định (Day 1 Task D)

Toàn bộ 6 puzzle dưới đây đã vượt qua pipeline kiểm định 3 lớp trong `tests/test_dataset_verification.py` (Clue Truth, Full Clue Uniqueness $N=1$, và Sequential Solvability từ `initially_revealed`):

1. **`demo_3x3_chain.json` (3×3):** Chuỗi 8 reveals liên hoàn, tích hợp cơ bản giữa FACT, SAME, DIFFERENT và EXPLICIT.
2. **`puzzle_3x3_counting.json` (3×3):** Khai thác các manh mối đếm số lượng tội phạm (`EXACTLY`, `AT_LEAST`, `AT_MOST`) trên các vùng `ROW`, `COLUMN`, `NEIGHBORS`, và `EXPLICIT`.
3. **`puzzle_3x3_extensions.json` (3×3):** Khai thác chuyên sâu 2 tính năng mở rộng: vùng giao nhau `COMMON_NEIGHBORS` và manh mối tính chẵn lẻ `PARITY`.
4. **`puzzle_4x4_basic.json` (4×4):** Bàn cờ 16 ô kết hợp `FACT`, `SAME`, `DIFFERENT`, `ROW`, và `COLUMN`.
5. **`puzzle_4x4_mixed.json` (4×4):** Bàn cờ 16 ô phối hợp các manh mối đếm (`EXACTLY`, `AT_LEAST`, `AT_MOST`) và vùng lân cận `NEIGHBORS`.
6. **`puzzle_4x4_extensions.json` (4×4):** Bàn cờ 16 ô bao phủ đầy đủ toàn bộ 6 loại manh mối cơ bản cùng 2 phần mở rộng `PARITY` và `COMMON_NEIGHBORS`.

## Bổ sung 5×5 và Danh sách Bộ nộp (`submission.txt`)

7. **`puzzle_5x5_chain.json` (5×5):** Bàn cờ 25 ô, mở đầu duy nhất thẻ `A1` (`INNOCENT`), giải tuần tự 24 bước liên hoàn qua 12 clue `SAME`, 12 clue `DIFFERENT` và 1 clue `FACT` neo nghiệm tại `E5`.
8. **`puzzle_5x5_mixed.json` (5×5):** Bàn cờ 25 ô, mở đầu duy nhất thẻ `A1` (`INNOCENT`), giải tuần tự 24 bước, kết hợp 7 loại manh mối (`EXACTLY`, `AT_MOST`, `AT_LEAST`, `SAME`, `DIFFERENT`, `PARITY`, `FACT`) và toàn bộ 5 loại vùng (`ROW`, `COLUMN`, `NEIGHBORS`, `EXPLICIT`, `COMMON_NEIGHBORS`).

Vì không gian $2^{25}$ không phù hợp duyệt vét cạn, hai màn 5×5 được kiểm định 3 lớp bằng SAT trong `tests/test_dataset_verification.py`, đồng thời bộ nộp 6 màn được kiểm định nghiệm duy nhất độc lập trong `tests/test_submission_uniqueness.py`.

Danh sách 6 màn dùng cho bộ nộp chính thức (2 màn 3×3, 2 màn 4×4, 2 màn 5×5) đã được khóa trong [`submission.txt`](submission.txt): `demo_3x3_chain.json`, `puzzle_3x3_counting.json`, `puzzle_4x4_extensions.json`, `puzzle_4x4_mixed.json`, `puzzle_5x5_chain.json`, `puzzle_5x5_mixed.json`. Hai màn cũ còn lại (`puzzle_3x3_extensions.json`, `puzzle_4x4_basic.json`) được giữ lại trong thư mục này để phục vụ kiểm thử nội bộ.
