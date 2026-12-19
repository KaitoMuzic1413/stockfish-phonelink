# Stockfish + Phone Link

Ứng dụng Windows theo dõi bàn cờ Checkmate! trong Phone Link và mở một bảng gợi ý Stockfish nhỏ khi bắt đầu.

## Chạy trong VS Code

1. Mở thư mục dự án trong VS Code.
2. Cài Python 3.13 trên Windows nếu chưa có. Chạy `Setup.cmd` một lần để tạo môi trường Python và tải Stockfish từ bản phát hành chính thức nếu chưa có.
3. Mở **terminal mới** trong VS Code và nhập `stockfish`. Thiết lập trong `.vscode/settings.json` thêm thư mục `bin` vào PATH của terminal dự án.
4. Mở Phone screen trong Phone Link, giữ cửa sổ không thu nhỏ rồi bấm **Bắt đầu**. Khi đang theo dõi, nút **Dừng** được bật và nút **Bắt đầu** bị khóa.

Cũng có thể mở `Start.cmd` trực tiếp sau khi chạy Setup.

## Sử dụng

Ứng dụng mặc định coi quân ở dưới là quân của bạn. Có thể chọn màu bằng tay. Viền vàng đánh dấu ô đích và viền xanh đánh dấu ô xuất phát của nước gợi ý. Nút Refresh đọc lại thế cờ. Khi bàn bị che, ứng dụng giữ thế cờ cuối và chờ bàn xuất hiện.

Nhận diện hình ảnh có thể sai khi bàn bị che hoặc bộ quân thay đổi. Quyền nhập thành và bắt tốt qua đường có thể chưa xác định được khi đồng bộ giữa ván. Kiểm tra thế cờ trước khi sử dụng. Chỉ dùng engine khi luật chơi cho phép.

### Giải Puzzle

1. Bật **Chế độ Puzzle** và chọn màu quân ở dưới bàn Phone Link.
2. Mở bài tập trên Phone Link rồi bấm **Bắt đầu**. Ứng dụng coi bên dưới là bên đi trước khi mở bài mới.
3. Stockfish hiển thị nước gợi ý và một vài nước tiếp diễn. Khi bạn đi hoặc bài chuyển sang thế mới, ứng dụng tiếp tục quét và phân tích.

Chế độ Puzzle hiện hỗ trợ bàn xanh của Checkmate! với bộ quân mẫu đi kèm. Quyền nhập thành và bắt tốt qua đường của thế đầu bài chưa được suy ra từ ảnh.

## Thành phần

Môi trường Python và Stockfish được cài cục bộ, không lưu trong Git. `bootstrap.py` tải bản Windows universal từ kho chính thức [Stockfish](https://github.com/official-stockfish/Stockfish) khi cần. Giấy phép của binary nằm trong `engine/stockfish/Copying.txt`.

Nhật ký và trạng thái ván được lưu cục bộ và được Git bỏ qua.
