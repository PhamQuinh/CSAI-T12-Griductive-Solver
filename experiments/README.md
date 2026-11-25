# Thí nghiệm — Task D

Phúc viết runner (`experiments/runner.py`); Quỳnh cung cấp controller/trace, Vinh cung cấp SAT stats, Triệu cung cấp CNF counts. Bộ official-v2 trong experiments/results/ đã được đo trên bộ nộp sáu màn (2×3×3, 2×4×4, 2×5×5) từ `data/puzzles/submission.txt` tại source commit sạch c96422fa14536d9fd28776ea35b91f497d65dcc6, git_dirty=false. Sáu gameplay SOLVED và sáu kiểm định offline UNIQUE; kết quả và bảng báo cáo được đồng bộ từ cùng đợt chạy. Quy ước dưới đây là hợp đồng phiên bản 1.

## Cách đếm DPLL đã chốt

| Chỉ số | Định nghĩa |
| --- | --- |
| decisions | Mỗi lần thử một giá trị cho biến để phân nhánh tăng 1. Thử True rồi False tính 2. |
| propagations | Một biến chưa gán được buộc giá trị bởi unit propagation tăng 1. Gặp lại biến đã gán không tăng. |
| backtracks | Mỗi nhánh đã thử bị kết luận UNSAT và bị bỏ tăng 1; không tăng thêm chỉ vì hàm cha trả UNSAT. |
| runtime_seconds của SolverStats | perf_counter từ lúc vào solve đến lúc trả/timeout; gồm xử lý assumptions và propagation. |
| sat_calls | Mỗi lần thực sự gọi solve tăng 1, kể cả timeout; không ước lượng theo số nhân vật. |

Assumptions được gán trước, không tính decision/propagation. Unit clauses trong CNF gốc, kể cả verdict đã biết, có thể tạo propagation. Điền biến tự do sau khi mọi clause đã thỏa không phải decision. Chọn biến và thứ tự xử lý phải ổn định để so sánh có ý nghĩa.

Ví dụ: thử A=True thất bại, thử A=False thành công → 2 decisions, 1 backtrack. Nếu False cũng thất bại → 2 backtracks. Các propagation/decision ở nhánh con vẫn cộng vào tổng của lời gọi.

## Timeout và phạm vi đo

solve nhận timeout_seconds: None là không giới hạn; nếu có phải dương. Vinh dùng perf_counter và kiểm tra deadline trong vòng propagation và khi phân nhánh. Hết hạn raise SolverTimeoutError mang partial SolverStats; không trả UNSAT/STUCK. Đầu vào solver sai dùng ValueError, không dùng timeout.

Runner đếm mọi truy vấn của AGENT và ENGINE đúng một lần. Nếu Engine kiểm tra lại, đó là call thật và phải tính. Truy vấn kết thúc không tạo reveal vẫn phải tính. Không cộng lại stats từ model/trace hai lần. Không gộp các lần Hint do người dùng bấm vào phép đo Auto Solve chuẩn.

Đo gameplay tách loader/validation và uniqueness offline. Runtime toàn lượt đo từ trước khi xây KB đầu tiên đến terminal/timeout/error, gồm encode, classify, Engine verify và cập nhật state; loại I/O, export, thời gian người dùng và hoạt ảnh GUI. Runtime này không nhất thiết bằng tổng runtime của các SAT calls.

Một deduction step là một accepted reveal, không tính thẻ mở ban đầu. CNF counts không tính unit clauses assumptions tạm thời: initial_clauses là KB trước bước đầu, peak_clauses/peak_auxiliary_variables là số lớn nhất trong các KB thật sự đã xây trong lượt đo. Primary count là N*N.

## CSV phiên bản 1

UTF-8, dấu phẩy, header đúng thứ tự dưới đây, một dòng cho một puzzle/cấu hình/lần chạy. Dùng csv.DictWriter, không nối chuỗi thủ công. Runtime là số giây; outcome thuộc SOLVED, STUCK, INCONSISTENT, TIMEOUT, ERROR.

```text
puzzle_id,size,configuration,outcome,primary_variables,peak_auxiliary_variables,initial_clauses,peak_clauses,sat_calls,decisions,propagations,backtracks,deduction_steps,runtime_seconds
```

Các count là số nguyên không âm. TIMEOUT/ERROR giữ số đo từng phần; ô chưa đo được để trống, không ghi 0 giả. Thông tin lỗi chi tiết ghi ở metadata/trace, không nhét thêm cột tự phát. Không loại failure/timeout khỏi kết quả.

## Metadata phiên bản 1

Mỗi đợt chạy có run_metadata.json và results.csv cùng thư mục. Metadata có schema_version=1, run_id, created_at (ISO 8601 có múi giờ), git_commit, python_version, platform, configuration, puzzle_ids, sat_timeout_seconds, run_timeout_seconds và errors; bổ sung git_dirty (true/false, hoặc null khi không xác định được Git). Giới hạn không áp dụng ghi null; errors ghi puzzle/configuration/message khi có. created_at lấy lúc chạy thật; không điền số liệu giả trong repo.

Nếu có giới hạn toàn lượt, runner phải dùng thời gian còn lại để giới hạn từng SAT call và dừng với TIMEOUT; không chỉ kiểm tra sau khi solve đã treo quá hạn. Dùng cùng dataset, môi trường, quy tắc đếm và giới hạn cho mọi so sánh. Heuristic nâng cao chỉ làm sau khi core hoàn thành.

## Lưu kết quả và cách chạy lại

results/ dành cho CSV/JSON đã kiểm tra và dùng báo cáo (`results.csv`, `run_metadata.json`, và `uniqueness.csv` cho kiểm định offline riêng). Chạy tạm vào outputs/ ở gốc repo (đã ignore). Kèm puzzle IDs/cấu hình/cách chạy lại. GUI và runner dùng chung controller, không cài bộ giải riêng cho thí nghiệm. Mốc: dataset ngày 9, số liệu ngày 10–11.

Chạy tạm vào `outputs/experiments` (mặc định):

```powershell
$env:PYTHONPATH = "Source"
python experiments/runner.py --sat-timeout 5
```

Sau khi commit phần code và test, chạy từ working tree sạch chứa runner và `data/puzzles/submission.txt` để tái tạo bộ chính thức `official-v2`, rồi chép vào `experiments/results/` và commit các artifacts trong commit riêng:

```powershell
$env:PYTHONPATH = "Source"
$puzzles = @(Get-Content -LiteralPath "data/puzzles/submission.txt" | ForEach-Object {
    $name = $_.Trim()
    if ($name -and -not $name.StartsWith("#")) { "data/puzzles/$name" }
})
$outDir = "outputs/official-v2"
python experiments/runner.py --puzzles $puzzles --out-dir $outDir --configuration default --run-id official-v2 --sat-timeout 5 --require-clean-source --uniqueness-out "$outDir/uniqueness.csv"
if ($LASTEXITCODE -ne 0) { throw "Runner thất bại. Dừng cập nhật kết quả." }
Copy-Item "$outDir/results.csv", "$outDir/uniqueness.csv", "$outDir/run_metadata.json" -Destination "experiments/results/" -Force
```

Chạy kiểm thử tự động cho runner:

```powershell
$env:PYTHONPATH = "Source"
python -m unittest discover -s tests -p "test_experiments.py" -v
```


## Quy ước khi hết budget trước SAT và lỗi uniqueness

Nếu budget toàn lượt hết sau encode nhưng trước khi gọi DPLL, phiên kết thúc TIMEOUT ở cấp run. Không ghi thêm SAT call, query TIMEOUT hoặc stats thay thế cho lời gọi chưa chạy; final_queries chỉ giữ các query thực sự đã chạy. Timeout bên trong DPLL vẫn có một query TIMEOUT với partial stats của call đó. Trường sat_calls luôn khớp số solve thật.

Khi yêu cầu --uniqueness-out, CSV offline luôn được ghi lại cho lần chạy mới, có một dòng cho mỗi input. Lỗi load hoặc lỗi kiểm định ghi status ERROR và để trống các phép đo chưa biết; lỗi/timeout được ghi vào metadata.errors với message chỉ rõ offline uniqueness. Gameplay vẫn có kết quả riêng. CLI trả 1 và báo stderr nếu pha offline yêu cầu bị ERROR/TIMEOUT; không giữ file cũ hoặc bỏ qua puzzle lỗi. MULTIPLE/NO_SOLUTION là kết quả logic được đo, không phải lỗi vận hành.

--require-clean-source từ chối đo trước khi tạo output nếu không có Git commit hoặc working tree chưa sạch. Mặc định runner vẫn cho chạy thử trong working tree bẩn nhưng metadata.git_dirty ghi rõ trạng thái; không coi git_commit là toàn bộ phiên bản source khi git_dirty=true. Source revision được chụp trước khi ghi output của đợt chạy. Các thông tin provenance bổ sung này không đổi header results.csv hoặc schema_version=1.

Bộ official-v2 đã cập nhật kết quả chính thức cho bộ nộp sáu màn theo `data/puzzles/submission.txt`: commit code sạch c96422f (c96422fa14536d9fd28776ea35b91f497d65dcc6), thời điểm đo 2026-11-25T18:42:38+07:00. CSV/metadata và bảng report/task-d.md được đồng bộ từ cùng đợt chạy và lưu trong commit kết quả riêng sau commit code. Không gán các số liệu này cho SHA d9d602d hay 35682b6 cũ.
