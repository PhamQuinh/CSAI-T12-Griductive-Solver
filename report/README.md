# Báo cáo, biên bản và video

## Tệp hiện có

[Biên bản họp nhóm và lịch 14 ngày](Bien_ban_hop_nhom_Griductive_14_ngay.docx) là tài liệu điều phối, không phải báo cáo nộp. Ngày họp/địa điểm còn để trống; không suy ra từ thời gian tạo file.

[Bản nguồn phần Logic Agent và controller của Quỳnh](task-a.md) có mô hình, giả mã, giải thích trace, kiểm thử và giới hạn. Đây là nội dung để ghép vào báo cáo chung, chưa phải Report.pdf; không có kết quả thí nghiệm hoặc ảnh GUI thật. Đã bổ sung bảng kết quả chức năng terminal thật và cách chạy lại; chưa coi đó là số liệu hiệu năng. [Hướng dẫn bàn giao](../docs/task-a-handoff.md) tách A7 lõi đã đạt, bản ghép GUI PR #9 đang kiểm tra và runner/bài nộp còn chờ. Kết quả tích hợp GUI/CLI mới ở docs/gui-integration-review.md, chưa coi là chương E hoặc nghiệm thu toàn bộ GUI.

## Phân công và mốc

- Quỳnh: kế hoạch, kiến trúc, Agent/reveal loop; tổng hợp và chốt nội dung.
- Vinh: DPLL, uniqueness, stats.
- Triệu: variables, semantics, derivation một binary clue và một counting clue, PARITY.
- Phúc: dữ liệu, vùng, Engine, thí nghiệm, nhận xét/failure/limitations.
- Thái: GUI, hướng dẫn, ảnh, video và hỗ trợ định dạng.

Mỗi người bổ sung tham khảo và phần phụ lục tương ứng. Viết song song với code; nháp ngày 11, PDF ngày 12, video/gói chạy ngày 13; ngày 14 dự phòng. Đánh giá đóng góp theo kết quả thật trong docs/contributions.md.

## Video

5–10 phút, có lời/phụ đề tiếng Việt hoặc Anh. Demo GUI, chơi thủ công và chạy solver; đề xuất thêm NOT_PROVABLE/CONTRADICTED, highlight, Hint, Restart và Auto Solve/trace. Upload Google Drive, kiểm tra quyền bằng cửa sổ riêng tư; URL phải nằm trong Report.pdf. Không dùng YouTube; không commit video lớn vào repo.

## Gói nộp cuối

Tên thư mục/file nén theo MSSV, ví dụ:

```text
24120426_24120492_24120475_24120413_24120441/
  Source/
    main.py
    README.md
    requirements.txt
    griductive/
    data/puzzles/             Dữ liệu thật cần chạy
  Report.pdf                 Có URL video
```

Đây là cấu trúc đóng gói cuối, khác layout repo phát triển. Khi tạo gói phải copy dữ liệu, cập nhật đường dẫn và thử từ môi trường mới. Chưa tạo Report.pdf hay gói nộp giả khi nội dung chưa có.

Nén zip/rar; nếu lớn hơn 20 MB tải Drive và chia sẻ theo đề. Xác nhận hạn chính thức và không sửa bài sau deadline.
