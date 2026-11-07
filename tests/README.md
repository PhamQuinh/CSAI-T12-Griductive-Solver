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

Hiện chưa có test_*.py; lệnh discover có thể báo 0 test. Không trình bày kết quả đó như bằng chứng thuật toán đã được kiểm thử.
