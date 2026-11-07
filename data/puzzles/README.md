# Puzzle data

Chưa có puzzle hoàn chỉnh. Chốt schema JSON và validator trong bước triển khai đầu tiên.

Mỗi puzzle cần có ID, kích thước, nhân vật theo tọa độ, trạng thái bí mật, một manh mối có cấu trúc trên mỗi thẻ và danh sách thẻ mở đầu. Tên hiển thị được bố trí theo thứ tự alphabet của đề. Nhân vật và clue phải có ID duy nhất.

Màn dùng demo phải được kiểm tra: mọi clue đúng dưới đáp án lưu sẵn, tính duy nhất theo quy ước đã ghi rõ, và khả năng giải theo vòng mở thẻ. Không lưu CNF viết tay thay cho manh mối.
