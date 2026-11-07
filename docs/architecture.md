# Kiến trúc dự kiến

## Ranh giới dữ liệu

`game.models.Puzzle` chứa các `Card` với đáp án và clue ẩn. Chỉ GameEngine và công cụ kiểm định offline được đọc chúng.

`core.models.PublicState` chỉ chứa metadata nhân vật, clue đã mở và trạng thái công khai. LogicAgent và encoder nhận kiểu này; không truyền nguyên Puzzle rồi hy vọng agent bỏ qua dữ liệu ẩn.

GUI gọi Engine để nộp kết luận. Engine tự kiểm tra entailment trên snapshot hiện tại trước khi thay đổi trạng thái. Controller điều phối auto-solve: lấy snapshot → classify → chọn trạng thái chắc chắn → submit → lấy snapshot mới → ghi trace. Hint không được mở thẻ.

## Logic

- Biến chính đánh số theo hàng từ 1 đến N*N. Biến phụ bắt đầu sau đó.
- `True` nghĩa là tội phạm; `False` nghĩa là vô tội; UNKNOWN không phải False.
- CNF `()` là đúng; có clause rỗng `()` bên trong tập clauses là mâu thuẫn.
- Kiểm tra SAT(KB) trước khi thử giả sử hai phía. Giả sử tạm không được lưu vào KB.
- Khi nhiều người bị buộc trạng thái, chọn theo thứ tự hàng/cột ổn định.
- Phân loại mọi người chưa giải; trạng thái quá trình là SOLVED, STUCK hoặc INCONSISTENT. Cần bổ sung các kiểu kết quả này khi triển khai controller.
- Kiểm tra duy nhất bằng toàn bộ clue và quy ước dữ kiện ban đầu được ghi rõ; tuyệt đối không thêm toàn bộ hidden solution thành unit clauses. Block nghiệm theo biến chính.

## Thuật toán dự kiến

Sáu clue cơ bản dùng mã hóa trực tiếp, cardinality dùng tổ hợp. DPLL cơ bản chọn ID chưa gán nhỏ nhất, thử True rồi False; tối ưu sau khi có dữ liệu. Semantics đánh giá clue trực tiếp, không gọi encoder hoặc SAT.

Hai mở rộng dự kiến là PARITY và COMMON_NEIGHBORS; đây mới là kế hoạch. Cần thêm validator, semantics, encoder, hiển thị, puzzle mẫu và test cho chúng.
