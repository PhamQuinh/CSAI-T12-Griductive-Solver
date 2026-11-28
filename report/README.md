# Báo cáo và gói nộp Project 02

Bản cuối là `Report.pdf`, 19 trang, ngày 29/11/2026. Mục 1.1 có video demo của Vinh và Thái. Mục 8.2 ghi khai báo của cả năm thành viên. [Video demo trên Google Drive](https://drive.google.com/file/d/16ur7ZHOF9gwp6ih5GxPiQnAUQ5xWaqvZ/view?usp=sharing) · [Khai báo AI](../docs/ai-usage.md)

Video dài khoảng 9 phút 09 giây. Nhóm đã thử phát đường dẫn trong PDF khi chưa đăng nhập.

## Tài liệu trên GitHub

- [Logic Agent, controller và trace](task-a.md)
- [Ngữ nghĩa, mã hóa CNF và PARITY](task-c.md)
- [Engine, dữ liệu và phân tích thực nghiệm](task-d.md)
- [Kết quả và metadata official-v2](../experiments/results/) · [Cách tái lập kết quả](../experiments/README.md)
- [Biên bản và kế hoạch nhóm](Bien_ban_hop_nhom_Griductive_14_ngay.docx)

Số liệu `official-v2` được đo trên commit sạch `c96422f`. Source dùng để đóng gói và kiểm thử là `8ffdc74`.

## Gói nộp cuối

Tên ZIP là `24120426_24120492_24120475_24120413_24120441.zip`. Cấu trúc sau khi giải nén:

~~~text
24120426_24120492_24120475_24120413_24120441/
  Report.pdf
  Source/
    main.py
    README.md
    requirements.txt
    griductive/
    data/puzzles/   submission.txt và đúng sáu JSON
~~~

Gói khoảng 390 KiB. Nhóm đã giải nén vào thư mục mới, kiểm tra CLI và GUI với cả sáu màn trong [manifest bộ nộp](../data/puzzles/submission.txt). Cả sáu lượt đều trả `SOLVED`. [Hướng dẫn chạy từ ZIP](../Source/README.md)

PDF và ZIP được lưu ngoài Git. Trong workspace làm báo cáo của nhóm, PDF ở `outputs/report/Report.pdf`, ZIP ở `outputs/submission-rehearsal/20261129T002407+0700/`. Nguồn Markdown, renderer và log kiểm thử gói cũng được lưu trong workspace.
