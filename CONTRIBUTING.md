# Quy ước làm việc nhóm

## Quyền sửa chính

| Người | File/thư mục phụ trách |
| --- | --- |
| Quỳnh — A | agent/, application/, Source/main.py; core/variables.py và điều phối core/models.py |
| Vinh — B | sat/, logic/uniqueness.py |
| Triệu — C | logic/cnf.py, logic/encoder.py, logic/semantics.py |
| Phúc — D | game/, core/regions.py, data/puzzles/, experiments/ |
| Thái — E | gui/, hướng dẫn chạy, Source/requirements.txt, video/hình minh họa |

Đường dẫn module tính từ Source/griductive/. Mỗi người viết test và chương báo cáo phần mình. Quyền sửa chính là cách phối hợp, không cấm hỗ trợ nhau.

## Phần dùng chung

- Áp dụng hợp đồng PublicState/Clue/Region/CNF/SAT result, lỗi và trạng thái đã ghi trong docs/architecture.md. SatQuery dùng caller/assumptions/outcome/stats; không tự tạo định dạng riêng.
- Quỳnh gom thay đổi core/models.py, core/errors.py và core/variables.py; Triệu review mapping, Phúc/Vinh review lỗi dùng chung. Triệu sửa CNF sau khi thống nhất với Vinh. Cả Encoder và Agent phải gọi mapping helper chung, không sao chép công thức đánh số sang bản khác.
- Phúc viết region resolver; Triệu/Thái gọi cùng hàm, không tự đếm vùng theo cách khác.
- Quỳnh viết controller; Phúc dùng cho thí nghiệm, Thái dùng cho GUI. Không viết nhiều vòng giải độc lập.
- Engine phải kiểm tra proof trên snapshot hiện tại. Agent không import game models hoặc đọc hidden data.
- Khi đổi API, báo bên dùng và cập nhật docs/architecture.md cùng PR.

## Nhánh và PR

1. Sau khi repo mới được duyệt đưa lên dùng chung, lấy bản main mới nhất trước khi tạo nhánh.
2. Nhánh gợi ý: feature/logic-agent, feature/dpll, feature/cnf-encoder, feature/game-engine, feature/gui.
3. PR nhỏ theo chức năng, nêu thay đổi và cách kiểm tra; không giữ hết code đến cuối kỳ mới ghép.
4. Review chéo: B/C kiểm tra logic; A/D kiểm tra protocol; D/E kiểm tra hiển thị và thao tác.
5. Chạy `python Source/main.py --check`, kiểm tra cú pháp và test liên quan. Import pass không thay thế test thuật toán.
6. Báo cuối ngày: đã xong / tiếp theo / blocker / link PR. Chủ module chịu trách nhiệm sửa lỗi phần mình.

Không commit môi trường ảo, cache, mật khẩu, token, video lớn hoặc kết quả tạm. Giữ file đề gốc tại máy. Không thay NotImplementedError bằng kết quả giả.

Python dùng tên tiếng Anh và type hints. Chỉ dùng thư viện hỗ trợ, không thay thuật toán chính bằng thư viện có sẵn. docs/ai-usage.md tiếp tục để trống theo yêu cầu nhóm trưởng.
