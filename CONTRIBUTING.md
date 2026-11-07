# Làm việc trong nhóm

1. Kéo thay đổi mới nhất từ `main` trước khi tạo nhánh.
2. Tạo nhánh theo phần việc, ví dụ `feature/cnf-encoder`, `feature/dpll`, `feature/gui`.
3. Thống nhất kiểu dữ liệu và giao diện hàm trước khi thay đổi phần dùng chung.
4. Commit theo một thay đổi rõ ràng, tạo pull request để các thành viên đọc và trao đổi.
5. Chạy `python Source/main.py --check` và các kiểm thử phù hợp trước khi gửi PR.
6. Cập nhật tiến độ, đóng góp và cách dùng AI trong `docs/`.

Không commit môi trường ảo, mật khẩu, token hoặc kết quả thử nghiệm tạm. Không thay `NotImplementedError` bằng giá trị giả chỉ để chương trình chạy qua.

Mã Python dùng tên tiếng Anh và type hints; tài liệu giải thích có thể dùng tiếng Việt. Trước khi thêm thư viện, kiểm tra nó không thay thế các thuật toán chính phải tự viết.
