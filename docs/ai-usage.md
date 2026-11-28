# Khai báo sử dụng AI - Griductive Solver

Nhóm T12, Project 02. Nội dung dưới đây tương ứng với Mục 8.2 của báo cáo. Các yêu cầu tiêu biểu được trình bày dưới dạng diễn ý.

## Phạm Trường Quỳnh (24120426)

- **Công cụ và model** - OpenAI Codex với GPT-6.1 Sol và GPT-6.2 Sol.
- **Phạm vi** - Tôi dùng AI để hỗ trợ phản biện thiết kế, kiểm thử và biên tập.
- **Trách nhiệm** - Tôi trực tiếp phụ trách phần việc được giao, phối hợp tích hợp với nhóm và quyết định các thay đổi sau khi đối chiếu mã nguồn, kết quả chạy và yêu cầu của đề bài.

Các yêu cầu dưới đây được diễn ý.

### 1. Phân tích đề bài và rà soát thiết kế ban đầu

> “Dựa trên đề bài Griductive Solver và bản thiết kế sơ bộ của nhóm, hãy giúp tôi xác định các yêu cầu bắt buộc và rà soát cách chia trách nhiệm giữa Game Engine, Logic Agent, bộ mã hóa CNF, bộ giải SAT và giao diện. Hãy chỉ ra các điểm còn mơ hồ, đặc biệt là ranh giới giữa dữ liệu ẩn và thông tin công khai. Đề xuất tiêu chí nghiệm thu cho từng phần để tôi cân nhắc khi chốt kiến trúc và phân công với nhóm.”

- **Codex hỗ trợ** - Đối chiếu đề bài, phần hỏi đáp của giảng viên và phân công hiện có. Codex tóm tắt luồng Engine–Agent–SAT và chỉ ra hai yêu cầu cần kiểm tra riêng là suy luận từ dữ liệu công khai và kiểm định nghiệm duy nhất trên toàn bộ clue.
- **Kết quả** - Tôi dùng phần rà soát để làm rõ trách nhiệm của từng module và tiêu chí nghiệm thu. Khi giảng viên làm rõ số màn ở từng kích thước, tôi cập nhật kế hoạch nhóm theo bộ sáu màn 2–2–2.

### 2. Phản biện thuật toán suy luận trong quá trình triển khai

> “Hãy đọc giả mã vòng suy luận và thiết kế kiểm tra verdict mà tôi đã chuẩn bị. Kiểm tra xem mỗi lần mở thẻ có dựa trên kết luận suy ra từ cơ sở tri thức hiện tại hay không. Dùng một ví dụ nhỏ để giải thích cách phân biệt verdict được chứng minh, verdict chưa xác định và cơ sở tri thức mâu thuẫn. Chỉ ra các trường hợp tôi cần xem lại để tôi tự điều chỉnh giả mã và triển khai.”

- **Codex hỗ trợ** - Rà luồng từ `PublicState` đến `classify` và `submit`, rồi đối chiếu cách diễn giải kết quả SAT với ví dụ mở đầu của `demo_3x3_chain`.
- **Kết quả** - Tôi dùng ba tình huống để rà mô tả thuật toán và tiêu chí kiểm thử.
  - `B1 = CRIMINAL` được chứng minh. Engine chỉ mở thẻ sau khi kiểm tra lại verdict từ thông tin công khai.
  - C1 vẫn là `UNKNOWN`.
  - Nếu KB mâu thuẫn, truy vấn nhất quán phát hiện trước khi xét từng ô.

### 3. Hỗ trợ kiểm thử và tích hợp các phần của nhóm

> “Với mã nguồn và bộ kiểm thử hiện tại, hãy giúp tôi rà các tình huống có thể phát sinh khi ghép Engine, Agent và GUI. Tập trung vào nộp verdict, mở clue, Hint, Restart và Auto Solve. Nếu có test thất bại, hãy tái hiện riêng, ghi rõ đầu vào, kết quả mong đợi và kết quả quan sát được. Đề xuất phạm vi sửa nhỏ nhất để tôi xem xét trước khi đưa thay đổi vào nhánh chính.”

- **Codex hỗ trợ** - Chạy bộ kiểm thử tích hợp và tái hiện lỗi khi cửa sổ 5×5 thấp hơn mức test yêu cầu. Bản sửa chuyển ca kiểm tra sang đổi kích thước trực tiếp trên thẻ.
- **Kết quả** - Bản sao sau khi áp dụng bản sửa đạt 299/299 test. Tôi duyệt phạm vi thay đổi và merge PR #16, chỉ sửa test đổi kích thước thẻ.

### 4. Kiểm tra số liệu và biên tập báo cáo chung

> “Dựa trên nội dung các thành viên đã bàn giao và các tệp kết quả do runner xuất, hãy giúp tôi rà tính nhất quán của báo cáo. Đối chiếu mô tả thuật toán với mã nguồn, kiểm tra bảng số liệu theo CSV và phân biệt số đo thực nghiệm với kết quả kiểm thử. Đánh dấu những nhận xét còn thiếu bằng chứng hoặc cần thành viên xác nhận để tôi rà lại trước khi chốt bản nộp.”

- **Codex hỗ trợ** - Biên tập phần DPLL và uniqueness do Vinh bàn giao, đối chiếu mã nguồn và thay các bảng cũ bằng số liệu `official-v2` do Phúc đo. Checklist ghi các mục cần nhóm xác nhận.
- **Kết quả** - Các bảng gameplay và uniqueness khớp sáu màn của bộ nộp. Báo cáo ghi riêng số đo thực nghiệm và kết quả kiểm thử. Tôi tiếp tục rà nội dung nhóm bàn giao và chốt bản nộp sau khi đủ xác nhận.

## Nguyễn Tấn Vinh (24120492)

- **Công cụ và model** - Claude trên web, Claude Sonnet 5.5.
- **Phạm vi** - Soạn bản đầu DPLL và kiểm định nghiệm duy nhất, hỗ trợ sửa lỗi theo review, rà PR mã hóa CNF và soạn phần DPLL của báo cáo cùng lời dẫn video.

### Yêu cầu tiêu biểu (diễn ý)

1. Viết DPLL bằng Python theo hợp đồng của nhóm, hỗ trợ assumptions theo từng lượt, trả mô hình đầy đủ và giữ thống kê từng phần khi timeout. Kiểm định duy nhất bằng cách chặn nghiệm trên biến chính rồi giải lại.
2. Tái hiện hai lỗi PR #7 về bỏ qua kiểm tra deadline trên một đường trả `UNSAT` và mất kết quả lần gọi đầu khi lần gọi thứ hai timeout. Viết test hồi quy bằng đồng hồ có điều khiển.
3. Kiểm tra nghiệm duy nhất của đúng sáu màn trong `submission.txt`, hai màn mỗi kích thước. Dùng đáp án ẩn để đối chiếu nghiệm đầu tiên và kiểm tra các danh sách đầu vào sai.
4. Đối chiếu công thức tổng số truy vấn SAT với số đo 161, 511 và 1.249. Soạn mục 4.1 từ CSV và metadata `official-v2` và chuẩn bị hướng dẫn quay Auto Solve 5×5.

### Kiểm chứng của thành viên

- **Mã nguồn** - Đọc và chạy test trên repo, đối chiếu DPLL với vét cạn, kiểm tra quy ước thống kê và bổ sung test cho hai lỗi timeout trước khi merge PR #7.
- **Dữ liệu và báo cáo** - Chạy PR #13 trên sáu màn thật và kiểm tra CLI 5×5 mở 24 thẻ. Đối chiếu kết quả và công thức `2N^4 - 1` với `results.csv`, `uniqueness.csv` và `run_metadata.json`.

## Thân Nguyễn Quang Triệu (24120475)

- **Công cụ và model** - Google Antigravity với hai dòng model Gemini và Claude.
- **Phạm vi** - Rà hợp đồng của encoder và evaluator, kiểm chứng mã hóa tổ hợp và XOR Tseitin cho `PARITY`, viết test, thiết kế `puzzle_5x5_mixed.json` và biên tập phần biểu diễn logic.

### Yêu cầu tiêu biểu (diễn ý)

1. Đọc repo, lập kế hoạch Gói C và đối chiếu API của `evaluate_clue`, `encode_clues` và `encode_public_state` với kiến trúc nhóm.
2. Rà encoder và evaluator, bổ sung unit test và soạn phần dẫn xuất CNF. Ghép thử encoder với DPLL để kiểm tra tương thích.
3. Kiểm tra lỗi C-01 của PR #6 khi chuỗi `CRIMINAL` qua được phép kiểm kiểu. Bổ sung kiểm thử kiểu `Verdict`, các giá trị k theo kích thước vùng và trường hợp vùng rỗng.
4. Thiết kế màn 5×5 mixed theo yêu cầu của bộ nộp, kết hợp các loại clue và vùng. Chạy kiểm định trước khi ghi kết quả vào báo cáo.

### Kiểm chứng của thành viên

- **Mã hóa** - Đối chiếu bảng chân lý XOR và vét cạn 512 phép gán trên bảng 3×3. So sánh nghiệm của CNF với kết quả evaluator và kiểm tra đầu vào sai kiểu, sai tọa độ hoặc vượt ngưỡng clause.
- **Màn 5×5 mixed** - Chạy loader, kiểm định `UNIQUE` và vòng giải `SOLVED` sau 24 bước. Đối chiếu 25 biến chính, 14 biến phụ, 186 clause toàn bộ clue và 1.249 truy vấn gameplay với `official-v2`.

## Võ Gia Phúc (24120413)

- **Công cụ và model** - Môi trường IDE. Tên model theo khai báo của thành viên là Gemini 4 Neon và Gemini 4 Carbon.
- **Phạm vi** - Neon hỗ trợ rà Engine, dữ liệu puzzle và thống kê timeout. Carbon hỗ trợ kiểm định loader và vùng, phác thảo test và đối chiếu CSV. Cả hai hỗ trợ rà runner thực nghiệm.

### Yêu cầu tiêu biểu (diễn ý)

1. Rà các trường hợp biên của `resolve_region` và `load_puzzle`, gồm vùng giao hàng xóm rỗng, thứ tự ô, kiểu `bool` ở trường số nguyên và lỗi I/O.
2. Kiểm tra `GameEngine.submit` dùng snapshot công khai để chứng minh verdict. Khi timeout hoặc verdict bị từ chối, Engine phải giữ trạng thái và giữ kín clue chưa mở.
3. Đề xuất cấu trúc ràng buộc cho một màn 5×5 và kiểm định qua ba lớp gồm evaluator trên nghiệm dữ liệu, uniqueness trên toàn bộ clue và khả năng mở tuần tự qua Agent và Engine. Bản khai báo dùng `puzzle_5x5_mixed.json` làm ví dụ trong yêu cầu. Màn mixed của bộ nộp do Triệu phụ trách.
4. Rà phạm vi đo gameplay, đỉnh số clause và cách ghi thống kê timeout trong `experiments/runner.py`. Đối chiếu số truy vấn SAT theo kích thước bảng với CSV.

### Kiểm chứng của thành viên

- **Mã nguồn và dữ liệu** - Chạy bộ kiểm thử, dùng vét cạn cho các bảng 3×3 và 4×4, dùng DPLL của dự án cho bảng 5×5. Kiểm tra ca đoán đúng nghiệm ẩn khi thiếu chứng cứ và ca vùng hàng xóm chung rỗng.
- **Thực nghiệm** - Chạy `official-v2` từ mã nguồn sạch với `--require-clean-source`, kiểm tra cách tính thống kê và lấy số đo từ CSV do runner xuất.

## Nguyễn Việt Thái (24120441)

- **Công cụ và model** - OpenAI Codex. Bản khai báo không ghi tên model cụ thể.
- **Phạm vi** - Thiết kế Tkinter, thẻ và highlight, tích hợp thao tác chơi, rà Deduction Trace và Solver Metrics, viết README và chuẩn bị video.

### Yêu cầu tiêu biểu (diễn ý từ bản khai báo tiếng Anh)

1. Xây dựng GUI Tkinter bằng API của `GameEngine`, `GameController` và `PublicState`. Bàn chơi chỉ hiển thị verdict công khai và clue đã mở.
2. Cải thiện thẻ cho bảng 3×3 đến 5×5. Thêm mặt clue, kiểu chữ gọn, Light/Dark mode và highlight qua bộ phân giải vùng dùng chung.
3. Nối nút nộp verdict, Hint và Auto Solve với Engine và Controller. Chạy SAT ngoài luồng Tk, cập nhật widget trên luồng Tk và bỏ kết quả từ phiên cũ.
4. Ghi thao tác thủ công và bước của Agent theo thứ tự trong Deduction Trace. Hiển thị thống kê của lượt Auto Solve và viết test cho Load, Restart, Hint, Auto Solve, xuất trace và vòng đời worker.

### Kiểm chứng của thành viên

- **Giao diện** - Chạy `--check` và các test GUI. Thử từ chối verdict chưa chứng minh, verdict mâu thuẫn và verdict hợp lệ trên `demo_3x3_chain.json`, rồi kiểm tra bố cục và khả năng đọc clue trên bảng 4×4 và 5×5.
- **Trace và video** - Đối chiếu Solver Metrics với truy vấn SAT thực tế, kiểm tra worker và kết quả phiên cũ, rồi đối chiếu hướng dẫn và lời thuyết minh với giao diện chạy thật.
