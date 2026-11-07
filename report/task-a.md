# Logic Agent và điều phối quá trình suy luận

Phụ trách: Phạm Trường Quỳnh — 24120426. Phần này trình bày thiết kế và triển khai Task A để ghép vào báo cáo chung. Kết quả thí nghiệm toàn hệ thống và ảnh GUI được bổ sung sau khi tích hợp các thành phần thật.

## Bài toán suy luận từ thông tin công khai

Trong Griductive, trạng thái của mỗi nhân vật là Criminal hoặc Innocent. Tuy nhiên, tại một thời điểm, người chơi chỉ biết các trạng thái đã được công khai và manh mối trên những thẻ đã mở. Bộ giải phải xác định được kết luận bắt buộc từ lượng thông tin này trước khi yêu cầu mở thêm thẻ.

Mỗi nhân vật i được biểu diễn bằng biến Boolean C_i: True nghĩa là Criminal, False nghĩa là Innocent. UNKNOWN biểu thị chưa đủ thông tin để kết luận, không phải một giá trị False khác.

Cơ sở tri thức tại bước t được xây dựng như sau:

```text
KB_t = CNF(các manh mối đã mở)
       AND các unit clause của trạng thái công khai
```

Logic Agent không nhận đáp án bí mật, Card hoặc Puzzle đầy đủ. Đầu vào là PublicState, gồm kích thước bảng, metadata nhân vật, revealed_clues và known_verdicts. GameEngine giữ puzzle đầy đủ và kiểm soát việc mở thẻ.

## Phân tách thành phần

| Thành phần | Trách nhiệm | Phạm vi thông tin |
| --- | --- | --- |
| Encoder | Chuyển manh mối và verdict công khai thành CNF | PublicState khi chơi |
| SAT solver | Kiểm tra công thức dưới assumptions | CNF và các literal tạm |
| LogicAgent | Kiểm tra hệ quả logic, phân loại và chọn bước | Chỉ public state |
| GameEngine | Quản lý trạng thái game, kiểm tra trước khi mở thẻ | Puzzle đầy đủ; chỉ công khai phần được mở |
| GameController | Điều phối Agent/Engine và ghi trace | Gọi public methods, không đọc secret fields |

Encoder và DPLL được truyền vào Agent thông qua các hàm có chữ ký thống nhất. Khi chạy production, các dependency mặc định là Encoder và DPLL do nhóm tự cài đặt. Khi kiểm thử Task A, có thể thay chúng bằng công cụ độc lập nhỏ để xác định lỗi của Agent mà không bị phụ thuộc vào tiến độ hoặc lỗi của module khác.

Không có nhánh fallback dùng công cụ kiểm thử để giải game thật.

## Mapping biến ổn định

Nhân vật được ánh xạ theo vị trí hàng/cột, không theo thứ tự input hoặc nghề nghiệp. Với cột c đánh số từ 1, hàng r và bảng N×N:

```text
variable_id = (r - 1) * N + c
```

Biến chính có ID 1..N*N; biến phụ bắt đầu sau phạm vi đó. Bộ helper dùng chung xác định thứ tự ô, chuyển cell thành biến và đổi biến chính về cell. Literal âm hoặc ID phụ không được nhận nhầm là ID nhân vật.

Ví dụ bảng 3×3: A1=1, B1=2, C1=3, A2=4, ..., C3=9. Nhờ dùng chung mapping, Encoder, Agent và công cụ kiểm định không tự tạo các thứ tự đánh số khác nhau.

## Kiểm tra hệ quả logic bằng SAT

Một model của KB chỉ mô tả một cách gán hợp lệ, không đủ để khẳng định trạng thái. Một verdict được chứng minh khi mọi model của KB đều đồng ý với verdict đó.

Với KB nhất quán:

```text
KB entails C_i      iff KB AND NOT C_i is UNSAT
KB entails NOT C_i  iff KB AND C_i is UNSAT
```

Agent kiểm tra SAT(KB) trước. Nếu KB đã UNSAT, kết quả là INCONSISTENT và không tiếp tục suy ra verdict bằng phản chứng.

| Giả sử Innocent | Giả sử Criminal | Kết quả phân loại |
| --- | --- | --- |
| UNSAT | SAT | CRIMINAL |
| SAT | UNSAT | INNOCENT |
| SAT | SAT | UNKNOWN |

Khi KB trước đó SAT nhưng cả hai giả sử đều UNSAT, các kết quả solver không tương thích. Chương trình báo lỗi hợp đồng thay vì chọn một verdict tùy ý.

### Thuật toán phân loại

```text
CLASSIFY(public_state, caller):
    kiểm tra hình dạng public_state và xác định các ô chưa giải
    cnf <- encode_public_state(public_state)
    kiểm tra primary_count = N*N, auxiliary_count không âm
    queries <- danh sách rỗng

    nếu SAT(cnf) là UNSAT:
        trả consistent=False, verdicts rỗng, queries

    với từng ô i chưa giải theo row-major:
        can_be_innocent <- SAT(cnf, assumptions=(-i,))
        can_be_criminal <- SAT(cnf, assumptions=(i,))
        phân loại theo bảng kết quả
        lưu verdict cho ô i

    trả consistent=True, toàn bộ verdicts và queries
```

CNF được xây một lần trong mỗi lượt phân loại. Assumptions chỉ có hiệu lực trong truy vấn hiện tại; Agent không thêm vĩnh viễn chúng vào KB. Toàn bộ ô chưa giải được phân loại, kể cả khi Agent đã tìm được một người forced ở đầu lượt.

Nếu có U ô chưa giải và không gặp lỗi, classify thực hiện 1 + 2U SAT calls khi KB SAT. KB UNSAT chỉ cần consistency call. Đây là số lời gọi theo thuật toán, không phải đánh giá thời gian chạy của DPLL.

### Chọn bước tiếp theo

```text
NEXT_MOVE(public_state):
    result <- CLASSIFY(public_state)
    nếu không nhất quán: trả INCONSISTENT
    nếu không còn ô chưa giải: trả SOLVED
    chọn ô đầu tiên có CRIMINAL/INNOCENT theo row-major
    nếu có: trả FORCED cùng cell, verdict và queries
    nếu không: trả STUCK cùng queries
```

next_move chỉ phân loại một lần, không gọi SAT lại chỉ để chọn bước hoặc dựng nhật ký. SOLVED vẫn phải được kiểm tra sau consistency; một trạng thái có đủ labels nhưng KB mâu thuẫn không được báo giải xong.

## Giao thức mở thẻ và controller

Controller nhận Engine, Agent và puzzle ID từ bên khởi tạo. Khi bắt đầu phiên, controller lưu snapshot công khai ban đầu, mapping và trace rỗng. Snapshot chỉ chứa thông tin được phép biết tại thời điểm này; có thể là trạng thái sau một số thao tác thủ công.

### Một bước suy luận

```text
STEP:
    đọc public snapshot trước bước
    kiểm tra snapshot còn khớp phiên hiện tại
    decision <- Agent.next_move(snapshot)

    nếu decision là terminal:
        ghi final_queries và outcome
        trả decision

    submission <- Engine.submit(cell, verdict)
    yêu cầu ACCEPTED và nội dung clue mới
    đọc public snapshot sau bước
    kiểm tra đúng một verdict và một clue được thêm
    ghi một DeductionStep với queries của Agent và Engine
    trả decision FORCED vừa thực hiện
```

Engine kiểm tra lại bằng snapshot hiện tại trước khi mở thẻ, không chỉ tin quyết định được gửi tới. Kết quả submit chứa status, queries và revealed_clue. ACCEPTED mới được kèm clue vừa mở; các kết quả từ chối không được chứa thông tin ẩn.

Sau ACCEPTED, controller kiểm tra metadata bảng không đổi, các verdict/clue cũ được giữ nguyên và dữ liệu mới khớp kết quả submit. Nếu hợp đồng bị vi phạm, phiên kết thúc ERROR, không ghi một bước thành công giả và không đọc nội bộ Engine để tự sửa đáp án.

Việc kiểm tra ở controller không thay thế trách nhiệm Engine thực hiện cập nhật nguyên tử và proof chính xác. Controller không rollback được nội bộ một Engine đã cập nhật sai.

### Hint, Auto Solve và phiên mới

Hint chỉ gọi Agent trên snapshot hiện tại, không submit, không mở thẻ và không làm thay đổi trace của phiên Auto Solve.

Auto Solve dùng iterator gọi STEP liên tục. GUI nhận kết quả giữa các bước, còn runner thí nghiệm duyệt không có hoạt ảnh/delay. Sau khi terminal được ghi nhận, controller trả lại quyết định đã lưu khi được hỏi lại, không replay SAT hoặc cộng lặp final queries.

Restart gọi Engine trước rồi tạo trace mới sau khi đọc được snapshot hợp lệ. Một iterator cũ không được tiếp tục sang phiên mới. Load puzzle khác cần tạo Engine/controller mới và chỉ thay giao diện sau khi khởi tạo thành công.

Controller dùng khóa không chờ để ngăn thao tác của chính nó chồng nhau. GUI vẫn phải quản lý worker, cập nhật widget ở main thread và tránh thao tác trực tiếp lên Engine trong khi bước tự giải đang chạy.

## Trace và xử lý thất bại

Trace JSON phiên bản 1 lưu puzzle ID, mapping, public state ban đầu, các bước, truy vấn cuối và outcome. Mỗi bước gồm active clue IDs trước reveal, SAT queries, cell/verdict và nội dung clue vừa công khai. Không serialize toàn bộ Puzzle/Engine hoặc đáp án bí mật.

Mỗi truy vấn ghi caller AGENT/ENGINE, assumptions, SAT/UNSAT/TIMEOUT và thống kê của lần gọi đó. Các truy vấn cuối dẫn đến STUCK, INCONSISTENT hoặc timeout được giữ dù không tạo thêm reveal.

| Trạng thái | Ý nghĩa |
| --- | --- |
| UNKNOWN | Một nhân vật chưa bị buộc trạng thái |
| STUCK | Phiên còn ô chưa giải nhưng không có verdict bắt buộc |
| INCONSISTENT | KB UNSAT |
| TIMEOUT | Hết giới hạn tính toán, không biết SAT/UNSAT của truy vấn đang dở |
| ERROR | Lỗi chương trình, dữ liệu hoặc hợp đồng tích hợp |

SolverTimeoutError chứa partial stats của đúng một SAT call bị hết giờ. Agent gắn lịch sử của lượt classify hiện tại, gồm cả query TIMEOUT cuối. Khi Engine verify bị timeout, controller giữ cả queries từ quyết định Agent và ngữ cảnh Engine, không cộng partial stats lần thứ hai.

Ngữ cảnh timeout sai caller, chứa nhiều query TIMEOUT hoặc không khớp partial stats là lỗi hợp đồng. Dữ liệu không đáng tin không được đưa vào trace như một lượt timeout hợp lệ. Với lỗi bất ngờ không có đủ measurements, chỉ giữ phần đã biết và không tạo số 0 giả cho phần chưa đo.

## Ví dụ minh họa

Ở đầu demo_3x3_chain, A1 vô tội và clue_A1 nói đúng một trong A1/B1 là tội phạm. Công thức tương đương:

```text
(-1) AND (1 OR 2) AND (-1 OR -2)
```

KB SAT; thêm -2 làm công thức UNSAT, nên B1 là CRIMINAL. Các ô còn lại chưa bị ràng buộc đủ nên vẫn UNKNOWN. B1 INNOCENT phải bị bác bỏ; C1 CRIMINAL dù trùng đáp án bí mật vẫn chưa được chứng minh ở thời điểm này.

Màn có một thẻ mở ban đầu và tám ô chưa giải nên lượt classify đầu dùng 17 SAT calls theo cách triển khai hiện tại. Các chi phí Engine kiểm tra lại, uniqueness và những lượt sau phải được ghi từ lời gọi thật, không suy ra số liệu thực nghiệm từ ví dụ này.

## Kiểm thử và giới hạn của kết quả hiện có

Tại checkpoint bàn giao Task A, toàn bộ 65 kiểm thử tự động đều đạt; kiểm tra import và cú pháp cũng đạt. Đây là kết quả kiểm thử phần mềm trong phạm vi bên dưới, không phải kết quả giải nhiều puzzle bằng toàn bộ hệ thống hoặc benchmark DPLL. Khi tích hợp thêm module, cần chạy lại và cập nhật kết quả tương ứng.

Các nhóm kiểm thử hiện có gồm:

- Mapping ổn định, song ánh, tọa độ sai và không nhận nhầm auxiliary IDs.
- Biên dữ liệu submit, không kèm clue ở phản hồi từ chối, bảo toàn ngữ cảnh timeout.
- Agent với CNF nhỏ và SAT oracle vét cạn: forced/unknown/inconsistent, auxiliary, thứ tự chọn bước, không mutate và không lẫn queries giữa các lượt.
- Controller với public-only scripted ports: Hint, Step, terminal, lỗi, Restart, xuất trace, pause/resume và iterator cũ sau đổi phiên.
- Một ca nối LogicAgent thật với fixed CNF và test oracle; một ca điều phối đủ tám reveal với clue payload của fixture nhưng quyết định/submit được lập sẵn.

Các kiểm thử trên xác nhận hành vi của phần A trong phạm vi dependency được truyền vào. Chúng chưa chứng minh Encoder, DPLL, Engine hoặc GUI thật hoạt động đúng. SAT oracle và scripted responses không được sử dụng làm số liệu thực nghiệm hoặc thay thuật toán bắt buộc trong bản nộp.

Phần tích hợp còn cần nghiệm thu bằng module thật: khởi tạo KB từ JSON, giải tuần tự, từ chối verdict không đủ căn cứ, kiểm tra duy nhất riêng, chạy nhiều puzzle và đo số liệu thật. Có nghiệm duy nhất với toàn bộ clue cũng chưa bảo đảm giải tuần tự từ các thẻ mở đầu; hai thuộc tính phải được kiểm tra riêng.

## Tệp triển khai và nguồn đối chiếu

- [Mapping dùng chung](../Source/griductive/core/variables.py).
- [PublicState và kiểm tra hình dạng](../Source/griductive/core/models.py).
- [Logic Agent](../Source/griductive/agent/solver.py).
- [Controller](../Source/griductive/application/controller.py).
- [Trace và xuất JSON](../Source/griductive/agent/trace.py).
- [Hợp đồng submit](../Source/griductive/game/models.py).
- [Hướng dẫn kiểm thử](../tests/README.md).

Mô hình KB, điều kiện entailment và yêu cầu no-guess đối chiếu tài liệu Project 2 Griductive Solver do giảng viên cung cấp. Tài liệu thuật toán DPLL/CNF, danh sách tham khảo và phụ lục của toàn nhóm được tổng hợp trong báo cáo chung.
