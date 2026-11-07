# Thí nghiệm — Task D

Phúc viết runner sau khi controller/solver hoạt động. Quỳnh cung cấp controller, Vinh cung cấp SAT stats, Triệu cung cấp CNF counts. Chưa có runner hay kết quả thực nghiệm trong bộ khung này.

## Dữ liệu và số đo

Dùng cùng tập puzzle cho mọi so sánh; ghi cấu hình, môi trường, giới hạn thời gian và failure/timeout, không bỏ ca khó khỏi kết quả.

Các trường dự kiến:

puzzle_id, size, configuration, outcome, primary_variables, peak_auxiliary_variables, initial_clauses, peak_clauses, sat_calls, decisions, propagations, backtracks, deduction_steps, runtime_seconds.

Quy ước primary/auxiliary/clause phải nhất quán khi KB tăng. Cộng stats của mọi SAT call thực sự được thực hiện trong workflow đo, kể cả Engine kiểm tra lại nếu có. Định nghĩa rõ decision/propagation/backtrack trong solver. Nếu có timeout, không trả UNSAT hoặc STUCK giả thay timeout.

Đo gameplay tách với kiểm tra uniqueness offline. Runtime logic không chứa thời gian GUI, hoạt ảnh hoặc thao tác con người. GUI và runner dùng chung controller, không cài bộ giải khác cho thí nghiệm.

## Lưu kết quả

results/ dành cho CSV/JSON đã kiểm tra và dùng trong báo cáo. Chạy tạm ghi vào outputs/ ở gốc repo (đã ignore). Kèm puzzle IDs, cấu hình và cách chạy lại khi runner được cài đặt. Chỉ tạo script/biểu đồ khi có dữ liệu thật.

Mốc: đủ dataset ngày 9; kết quả và nhận xét ngày 10–11. So sánh heuristic chỉ làm sau khi phần bắt buộc hoàn thành.
