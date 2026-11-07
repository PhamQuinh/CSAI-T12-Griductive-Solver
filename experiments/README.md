# Thí nghiệm

Viết runner sau khi solver hoạt động. Dùng cùng tập puzzle và cấu hình đo cho mọi so sánh. Đo solver tách khỏi hoạt ảnh GUI. Giữ cả trường hợp lỗi và timeout.

Các cột dự kiến: puzzle_id, size, configuration, outcome, primary_variables, auxiliary_variables, initial_clauses, peak_clauses, sat_calls, decisions, propagations, backtracks, deduction_steps, runtime_seconds.

Quy ước đếm decisions/propagations/backtracks và tổng số SAT calls phải được ghi rõ khi cài đặt. Phân biệt số đo lúc chơi với số đo kiểm tra duy nhất offline.
