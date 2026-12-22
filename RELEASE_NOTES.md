# Stockfish Phone Link — bản Windows

Ứng dụng theo dõi bàn cờ Checkmate! trong Microsoft Phone Link và gợi ý nước đi bằng Stockfish.

## Tải và chạy

1. Tải `StockfishPhoneLink-win64-exe.zip` ở mục Assets bên dưới, kiểm tra SHA-256 với file `.sha256` nếu muốn.
2. Giải nén toàn bộ vào một thư mục riêng (không chạy trực tiếp trong file zip, không chỉ lấy mỗi file `.exe` ra ngoài — app cần thư mục `_internal` đi kèm ngay cạnh file `.exe`).
3. Mở **Phone screen** trong Phone Link, giữ cửa sổ không thu nhỏ, đã kết nối điện thoại.
4. Chạy `StockfishPhoneLink.exe`, bấm **Bắt đầu**.

Không cần cài Python. Nếu Windows SmartScreen cảnh báo vì file chưa ký số: chọn **More info → Run anyway** sau khi đã kiểm tra checksum.

## Yêu cầu

- Windows 10/11 64-bit, Microsoft Phone Link đã kết nối điện thoại.
- Bàn cờ Checkmate! hiển thị rõ trong Phone screen, cửa sổ không thu nhỏ.

## Khi quét không được

- Kiểm tra Phone Link đang mở Phone screen và không bị thu nhỏ/đóng. Cửa sổ khác che lên vẫn quét được.
- Xem log tại `%APPDATA%\StockfishPhoneLink\recognition.log` và gửi kèm khi báo lỗi.
- Đảm bảo thư mục giải nén còn đủ `StockfishPhoneLink.exe`, thư mục `_internal` (chứa engine Stockfish và tài nguyên nhận diện), `README.md`, `Copying.txt` và `AUTHORS`; đừng tách file `.exe` ra khỏi `_internal`.

## Giấy phép

Stockfish đi kèm theo giấy phép GPL, xem `Copying.txt` và `AUTHORS` trong gói tải về. Nguồn Stockfish: https://github.com/official-stockfish/Stockfish

Chỉ dùng engine khi luật chơi cho phép.
