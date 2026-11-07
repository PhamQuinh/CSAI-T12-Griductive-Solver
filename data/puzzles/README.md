# Puzzle JSON — Task D

Chưa có puzzle hoàn chỉnh. Phúc chịu trách nhiệm loader/schema, Triệu review clue fields, Quỳnh dùng public snapshot, Thái dùng metadata để hiển thị.

## Dạng dữ liệu đề xuất để chốt ngày 1–2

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

Tên trường khớp dataclass hiện tại (kind, không dùng type xen kẽ). Phúc có thể đề xuất thay đổi trước khi viết loader, nhưng phải cập nhật contracts và báo các bên dùng.

Quy ước FACT/SAME/DIFFERENT/PARITY và Region nằm ở docs/architecture.md. Không lưu công thức CNF viết tay thay clue. Validator phải kiểm tra cả schema, tham chiếu, k và truth của clue dưới đáp án.

## Tập dữ liệu

Mục tiêu nhóm: 3 màn 3×3 và 3 màn 4×4, có minh họa đủ sáu clue/bốn vùng/hai mở rộng; 5×5 chỉ tùy chọn. Số lượng này là mục tiêu nhóm, không phải số lượng đề ấn định.

Mỗi puzzle dùng demo cần kiểm định: mọi clue đúng; tính duy nhất full clue set; reveal loop từ thông tin ban đầu giải được. Có nhiều model hoặc bị kẹt phải được phát hiện, không cho Agent đoán.

Fixture lỗi/thiếu thông tin dùng để kiểm thử có chủ đích, tách khỏi tập puzzle hợp lệ; không sửa validator để âm thầm chấp nhận dữ liệu hỏng.
