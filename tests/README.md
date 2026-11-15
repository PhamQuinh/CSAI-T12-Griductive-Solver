# Kế hoạch kiểm thử

Đã có test_sample_puzzle.py dùng vét cạn độc lập để kiểm chứng fixture và test_trace_export.py kiểm tra JSON trace. Các test fixture/export cũ không thay kiểm thử thuật toán. Đã có test thật của B/C/D và bộ tích hợp production/CLI của A. Các nhóm kiểm tra gồm:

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

Checkpoint Task A trước PR #9 có 205 test trên base acbee5a, đã merge qua PR #8. Bản ghép thêm 53 test GUI của Thái và một test xác nhận CLI không tạo Tk (13 test CLI, 9 test production integration). Kết quả tổng hợp được ghi ở docs/gui-integration-review.md. Không dùng assert NotImplementedError hoặc skip để thay kiểm thử tính đúng.

## Nghiệm thu tích hợp chung

Input: data/puzzles/demo_3x3_chain.json. Reference: tests/fixtures/demo_3x3_chain_expected.json, chỉ dùng test, không dùng để giải game. Thứ tự clause có thể khác reference; so sánh ngữ nghĩa trước, không ép thứ tự để che lỗi.

test_production_integration.py đã nghiệm thu các ca sau bằng module thật: load đúng; public ban đầu chỉ A1/clue_A1; Encoder sinh CNF tương đương reference; SAT(KB) và UNSAT(KB ∧ -2); Agent chỉ forced B1; accepted B1 mở đúng clue; verdict ngược bị CONTRADICTED; đoán C1 trúng nhưng chưa đủ dữ kiện bị NOT_PROVABLE. Mỗi ca từ chối chạy từ trạng thái ban đầu và so snapshot trước/sau. Chạy hết 8 reveal và kiểm tra trace, uniqueness full clue set riêng.

test_sample_puzzle.py hiện tự liệt kê 512 assignments và đánh giá bốn clue form có trong fixture, không cài sáu evaluator production thay Triệu. Bộ oracle chủ động báo lỗi khi gặp form chưa hỗ trợ. Mở rộng fixture phải bổ sung kiểm chứng tương ứng.

## Kiểm thử A0

- test_variables.py: mapping khớp acceptance fixture; row-major và song ánh cho 3×3/4×4/5×5; biên kích thước một chữ cột; input không hợp lệ, literal âm và ID auxiliary không bị nhận nhầm làm biến nhân vật.
- test_shared_contracts.py: kết quả từ chối không thể kèm clue; accepted bắt buộc có clue; query phải thuộc ENGINE và không giấu timeout dưới status; bảo toàn thống kê và các query trước timeout qua định dạng trace.

Đây là test hành vi của helper và kiểu dữ liệu biên, không test bằng cách assert hàm thuật toán ném NotImplementedError. test_agent.py đã xác nhận Agent gắn caller và giữ queries khi một solver được truyền vào báo timeout. Test proof của Engine và deadline DPLL hiện nằm ở test_engine.py/test_dpll.py và tích hợp production riêng; không quy bằng chứng đó cho test hợp đồng A0.

## Kiểm thử Agent A1 đến A3

- test_agent.py gọi LogicAgent thật với Encoder được truyền vào và SAT oracle vét cạn độc lập. Có forced criminal/innocent/unknown, consistency, aux variables, thứ tự row-major, known verdicts, không mutate, metadata sai, loại kết quả sai và timeout.
- support_agent.py chỉ dành cho tests. Oracle thử tối đa 12 biến, trả model đầy đủ, ghi timeout được yêu cầu để kiểm tra forwarding nhưng không tự thực thi deadline production; các bộ đếm DPLL không được giả lập để làm số liệu.
- CNF reference trong test chỉ là đầu vào đối chiếu. Không dùng các formula/test helper này thay bộ Encoder production.
- Các test next_move kiểm tra đủ FORCED/SOLVED/STUCK/INCONSISTENT và không gọi classify/SAT hai lần chỉ để chọn bước.
- Các test Agent độc lập không tự chứng minh production pipeline. Bộ test_production_integration.py hiện nghiệm thu Encoder/DPLL/Engine/controller thật; GUI vẫn còn chờ.

## Kiểm thử controller A4 đến A6

- test_controller.py gọi controller thật với ScriptedGame và Agent thay thế; kiểm tra Hint không mutate, accepted/rejected transition, terminal states, timeout/query context, export, restart và quản lý phiên.
- Một ca dùng Agent thật + fixed CNF + ExhaustiveSatOracle, một ca theo đúng 8 reveal và clue payload của demo_3x3_chain bằng scripted decisions/submissions. Không gọi test giả là kết quả giải production.
- support_controller.py chỉ cho test: không kiểm tra proof hoặc đọc đáp án để thay Engine thật. Các queries/stats tạo sẵn là dữ liệu kiểm thử giao thức, không phải số liệu thí nghiệm.
- Có ca thread đồng bộ bằng Event để kiểm tra Hint/Restart/start_session bị từ chối trong khi step chạy; không phụ thuộc sleep. Iterator bị vô hiệu sau đổi phiên, trace cũ vẫn giữ được để xem lại.
- validate_public_state dùng chung cho Agent/controller, không phải validator đầy đủ cho mọi clue. Các test real Engine phải xác nhận không mutate trước proof và không lộ clue khi từ chối.


## Task A — production pipeline và CLI

- test_production_integration.py dùng dependency mặc định của LogicAgent, loader/Engine/controller thật; kiểm tra snapshot đầu, rejected/accepted, demo chain, sáu puzzle, trace và uniqueness offline riêng, Hint/Restart và iterator.
- STUCK dùng manh mối hợp lệ nhưng không đủ dữ kiện; INCONSISTENT tạo public KB lỗi ở tầng logic, không làm yếu loader. Timeout Agent/Engine dùng DPLL thật với clock điều khiển, kiểm tra partial queries và không reveal.
- test_cli.py chạy subprocess từ gốc repo, Source và thư mục ngoài; kiểm tra help/check, parser, success/trace, file thiếu/JSON sai, export failure và timeout có trace. Đã kiểm tra lỗi chuẩn hóa/so sánh đường dẫn không bắt đầu game hay ghi đè trace; lỗi bất ngờ sau một accepted reveal vẫn giữ bước thật và queries. Fault injection chỉ dùng cho clock, I/O đường dẫn, lỗi bất ngờ và status INCONSISTENT vốn bị loader chặn; không dùng để chứng minh các ca giải thông thường.
- Kiểm thử độc lập có oracle/scripted ports vẫn được giữ; không dùng stats của chúng làm benchmark. Thí nghiệm hiệu năng không được bộ test này nghiệm thu. GUI có test_gui_*.py riêng; nghiệm thu trực tiếp được ghi riêng với bộ test tự động.

~~~powershell
$env:PYTHONPATH = (Resolve-Path Source).Path
python -m unittest discover -s tests -p 'test_production_integration.py' -v
python -m unittest discover -s tests -p 'test_cli.py' -v
python -m unittest discover -s tests -p 'test_*.py' -q
~~~
