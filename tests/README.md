# Kế hoạch kiểm thử

Đã có test_sample_puzzle.py dùng vét cạn độc lập để kiểm chứng fixture và test_trace_export.py kiểm tra JSON trace. Các test này không gọi loader/Encoder/DPLL/Engine chưa triển khai, không phải bằng chứng chúng đã đúng. Thêm test thật cùng từng phần:

- Vùng: tọa độ, hàng/cột, góc/cạnh/tâm, loại chính ô trung tâm, tham chiếu không hợp lệ.
- Semantics và CNF: đối chiếu tất cả cách gán trên vùng nhỏ, bao gồm k=0 và k=n; xét tồn tại phép gán biến phụ khi có auxiliary variables.
- DPLL: SAT, UNSAT, clause rỗng, CNF rỗng, quay lui bắt buộc, nghiệm đầy đủ, giả sử không làm đổi đầu vào.
- Agent: kết luận chỉ đúng nếu mọi model đều đồng ý; UNKNOWN và INCONSISTENT phải tách biệt.
- Engine: đoán trúng chưa đủ chứng minh vẫn bị từ chối, không rò manh mối; Restart phục hồi ban đầu.
- Uniqueness: không nghiệm, duy nhất, nhiều nghiệm; chỉ block biến chính.
- Tích hợp: chạy một puzzle 3x3 theo reveal loop trước khi nối GUI.

Dùng brute-force trên bài nhỏ làm oracle độc lập. Dự kiến dùng `unittest` trong thư viện chuẩn.

## Người phụ trách và thời điểm

- Vinh: DPLL và uniqueness; Triệu review.
- Triệu: Encoder, semantics và PARITY; Vinh review.
- Phúc: regions, loader, Engine và COMMON_NEIGHBORS; Quỳnh review.
- Quỳnh: Agent/controller/trace và tích hợp; Vinh/Phúc review.
- Thái: GUI, controls, highlight và thử chạy trên môi trường mới; Phúc review.

Thêm test thật cùng từng chức năng, không tạo hàng loạt test bỏ qua hoặc test chỉ assert NotImplementedError. Core được kiểm tra ngày 3–5, tích hợp terminal ngày 6, regression hệ thống ngày 9–12, cài mới ngày 13.

Khi có test, chạy từ gốc repo với package path rõ ràng, ví dụ PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path Source).Path
python -m unittest discover -s tests -p "test_*.py" -v
```

Hiện discover chạy bộ kiểm tra fixture, export, mapping và hợp đồng A0. Test thuật toán chính được bổ sung khi từng thành viên triển khai; không dùng test bỏ qua hoặc assert NotImplementedError thay kiểm thử tính đúng.

## Nghiệm thu tích hợp chung

Input: data/puzzles/demo_3x3_chain.json. Reference: tests/fixtures/demo_3x3_chain_expected.json, chỉ dùng test, không dùng để giải game. Thứ tự clause có thể khác reference; so sánh ngữ nghĩa trước, không ép thứ tự để che lỗi.

Khi thuật toán thật hoàn thành cần test: load đúng; public ban đầu chỉ A1/clue_A1; Encoder sinh CNF tương đương reference; SAT(KB) và UNSAT(KB ∧ -2); Agent chỉ forced B1; accepted B1 mở đúng clue; verdict ngược bị CONTRADICTED; đoán C1 trúng nhưng chưa đủ dữ kiện bị NOT_PROVABLE. Mỗi ca từ chối chạy từ trạng thái ban đầu và so snapshot trước/sau. Chạy hết 8 reveal và kiểm tra trace, uniqueness full clue set riêng.

test_sample_puzzle.py hiện tự liệt kê 512 assignments và đánh giá bốn clue form có trong fixture, không cài sáu evaluator production thay Triệu. Bộ oracle chủ động báo lỗi khi gặp form chưa hỗ trợ. Mở rộng fixture phải bổ sung kiểm chứng tương ứng.

## Kiểm thử A0

- test_variables.py: mapping khớp acceptance fixture; row-major và song ánh cho 3×3/4×4/5×5; biên kích thước một chữ cột; input không hợp lệ, literal âm và ID auxiliary không bị nhận nhầm làm biến nhân vật.
- test_shared_contracts.py: kết quả từ chối không thể kèm clue; accepted bắt buộc có clue; query phải thuộc ENGINE và không giấu timeout dưới status; bảo toàn thống kê và các query trước timeout qua định dạng trace.

Đây là test hành vi của helper và kiểu dữ liệu biên, không test bằng cách assert hàm thuật toán ném NotImplementedError. Chưa xác nhận Engine thật kiểm tra proof, Agent thật gắn caller hoặc DPLL thật timeout đúng; các phần đó vẫn cần test khi triển khai.
