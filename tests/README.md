# Kế hoạch kiểm thử

Chưa có test thuật toán vì các thuật toán chưa cài đặt. Thêm kiểm thử có ý nghĩa cùng từng phần:

- Vùng: tọa độ, hàng/cột, góc/cạnh/tâm, loại chính ô trung tâm, tham chiếu không hợp lệ.
- Semantics và CNF: đối chiếu tất cả cách gán trên vùng nhỏ, bao gồm k=0 và k=n; xét tồn tại phép gán biến phụ khi có auxiliary variables.
- DPLL: SAT, UNSAT, clause rỗng, CNF rỗng, quay lui bắt buộc, nghiệm đầy đủ, giả sử không làm đổi đầu vào.
- Agent: kết luận chỉ đúng nếu mọi model đều đồng ý; UNKNOWN và INCONSISTENT phải tách biệt.
- Engine: đoán trúng chưa đủ chứng minh vẫn bị từ chối, không rò manh mối; Restart phục hồi ban đầu.
- Uniqueness: không nghiệm, duy nhất, nhiều nghiệm; chỉ block biến chính.
- Tích hợp: chạy một puzzle 3x3 theo reveal loop trước khi nối GUI.

Dùng brute-force trên bài nhỏ làm oracle độc lập. Dự kiến dùng `unittest` trong thư viện chuẩn.
