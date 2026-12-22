# Stockfish Phone Link

Ứng dụng Windows theo dõi bàn cờ đang hiển thị trong **Microsoft Phone Link** (Phone screen — màn hình điện thoại phản chiếu trên Windows), nhận diện thế cờ và dùng **Stockfish** gợi ý nước đi.

App tự tìm cửa sổ Phone Link, tự quét bàn cờ và quân cờ trong đó. Cửa sổ khác che lên Phone Link vẫn quét được vì app chụp riêng cửa sổ Phone Link; chỉ cần Phone Link không bị đóng hoặc thu nhỏ xuống thanh tác vụ.

## Tính năng

- Tự nhận diện bàn cờ và quân cờ trên Phone screen, kể cả khi cửa sổ Phone Link bị cửa sổ khác che.
- Đồng bộ thế cờ đang chơi dở, không cần bắt đầu từ vị trí xuất phát. Nếu chưa rõ lượt đi, app hỏi **Tới lượt quân nào?** với hai nút **Trắng** / **Đen**.
- Chọn màu quân của bạn: **Trắng**, **Đen** hoặc **Tự động**.
- **Refresh thế cờ** đọc lại thế cờ hiện tại trên Phone Link bất cứ lúc nào.
- Bàn cờ trong app có animation quân di chuyển; vua bị chiếu được đánh dấu, chiếu hết thì app báo bên thắng.
- Cửa sổ gợi ý nhỏ hiện nước đi Stockfish đề xuất khi tới lượt bạn.
- Phân tích FEN thủ công ngay trong app.
- Tự hiệu chỉnh mẫu nhận diện khi gặp bộ quân/theme mới ở thế xuất phát.

## Yêu cầu

- Windows 10/11 64-bit.
- Microsoft Phone Link đã kết nối điện thoại Android và mở được **Phone screen**.
- Bàn cờ hiển thị rõ trong Phone screen; cửa sổ Phone Link không bị thu nhỏ hoặc đóng.

Bản tải về **không cần cài Python** và không cần tải Stockfish riêng — engine đã đóng gói sẵn trong file zip.

## Tải và chạy

1. Vào trang [Releases](https://github.com/KaitoMuzic1413/stockfish-phonelink/releases), tải file `StockfishPhoneLink-win64-exe.zip` ở mục **Assets** của bản mới nhất.
2. Giải nén **toàn bộ** file zip vào một thư mục riêng, ví dụ `C:\Stockfish-PhoneLink`. Đừng chạy trực tiếp trong file zip.
3. Trong thư mục đã giải nén phải có đủ:
   - `StockfishPhoneLink.exe`
   - thư mục `_internal` (chứa Stockfish engine và tài nguyên nhận diện)
   - `README.md`, `Copying.txt`, `AUTHORS`
4. **Không tách `StockfishPhoneLink.exe` ra khỏi thư mục `_internal`** — thiếu `_internal` app sẽ không chạy được. Muốn tạo lối tắt thì tạo shortcut trỏ tới file exe, đừng copy mỗi file exe đi nơi khác.
5. Mở Phone Link, vào **Phone screen**, mở bàn cờ trên điện thoại.
6. Chạy `StockfishPhoneLink.exe`, chọn màu quân rồi bấm **Bắt đầu**.

> Nếu Windows SmartScreen hiện cảnh báo “Windows protected your PC” vì file exe chưa ký số, bấm **More info → Run anyway** để chạy. Đây là cảnh báo thường gặp với ứng dụng cá nhân chưa mua chứng chỉ ký số. Chỉ chạy file tải từ trang Releases của repo này.

### Kiểm tra checksum (không bắt buộc)

Mỗi bản release kèm file `StockfishPhoneLink-win64-exe.zip.sha256`. Muốn kiểm tra file zip tải về nguyên vẹn, mở PowerShell trong thư mục chứa file zip và chạy:

```powershell
Get-FileHash .\StockfishPhoneLink-win64-exe.zip -Algorithm SHA256
```

So sánh chuỗi hash hiện ra với nội dung file `.sha256` tải kèm; trùng nhau là file nguyên vẹn.

## Cách dùng

1. Mở **Phone Link** trên Windows, mở **Phone screen** và đưa bàn cờ lên màn hình điện thoại.
2. Mở `StockfishPhoneLink.exe`.
3. Chọn **Trắng**, **Đen** hoặc **Tự động** cho màu quân của bạn.
4. Bấm **Bắt đầu**. App tự tìm cửa sổ Phone Link, quét bàn cờ và đồng bộ thế cờ hiện tại. Nếu thế cờ đang chơi dở và chưa rõ lượt, app hỏi **Tới lượt quân nào?** — chọn **Trắng** hoặc **Đen**.
5. Cửa sổ gợi ý nhỏ hiện nước đi Stockfish đề xuất khi tới lượt bạn.
6. Các nút khác:
   - **Refresh thế cờ**: đọc lại thế cờ hiện tại trên Phone Link (dùng khi app lệch thế hoặc vừa đi nước mới mà chưa cập nhật).
   - **Reset bàn cờ**: đặt lại bàn trong app về vị trí xuất phát.
   - **Dừng**: ngừng theo dõi.
   - **Phân tích FEN**: dán FEN để Stockfish phân tích thủ công.

## Khi quét không được

- Kiểm tra Phone Link đang mở **Phone screen**, điện thoại đã mở khóa, bàn cờ hiển thị rõ và cửa sổ Phone Link không bị thu nhỏ/đóng. Cửa sổ khác che lên thì không sao.
- Bấm **Refresh thế cờ** để app đọc lại từ đầu.
- Nếu app báo chưa có mẫu nhận diện phù hợp (bộ quân/theme lạ), đưa bàn cờ về thế xuất phát đủ 32 quân rồi bấm **Bắt đầu** để app hiệu chỉnh mẫu.
- Kiểm tra thư mục giải nén còn đủ `StockfishPhoneLink.exe` và `_internal`; nếu đã lỡ tách exe ra, giải nén lại file zip từ đầu.
- Log nằm ở `%APPDATA%\StockfishPhoneLink`:
  - `recognition.log` — nhật ký nhận diện/đồng bộ, gửi kèm khi báo lỗi quét.
  - `startup-error.log` — lỗi khi app không mở được.
  - `debug-board-crop.png` — ảnh vùng bàn cờ app chụp được khi quét thất bại (nếu có), gửi kèm giúp chẩn đoán nhanh hơn.

## Lưu ý

- Nhận diện bằng hình ảnh có thể sai khi bàn cờ mờ, quá nhỏ, đổi bộ quân/theme lạ hoặc Phone screen bị gián đoạn. Hãy kiểm tra lại thế cờ trong app trước khi dùng gợi ý.
- Quyền nhập thành và bắt tốt qua đường có thể chưa xác định chính xác khi đồng bộ giữa ván.
- Chỉ dùng engine khi luật chơi/giải đấu cho phép.

## Dành cho người phát triển

Phần này chỉ dành cho ai muốn chạy từ mã nguồn hoặc tự đóng gói; người dùng tải bản release không cần làm theo.

### Chạy từ mã nguồn

Cần Python 3.11+ (khuyến nghị 3.13) trên Windows, tick **Add python.exe to PATH** khi cài.

```powershell
git clone https://github.com/KaitoMuzic1413/stockfish-phonelink.git
cd stockfish-phonelink
```

Double-click `StockfishPhoneLink.cmd`: lần đầu tự tạo `.venv`, cài thư viện và tải Stockfish engine, các lần sau mở thẳng app. Hoặc chạy `Setup.cmd` một lần rồi `Start.cmd`.

### Tự đóng gói bản exe

Sau khi đã cài môi trường và có engine trong `engine\stockfish`, chạy:

```powershell
.\Build-Exe.ps1
```

Script tạo thư mục `PhoneLink-App\` (gồm `StockfishPhoneLink.exe`, `_internal`, README và thông báo giấy phép Stockfish) cùng file `PhoneLink-App-win64.zip`. Đóng bản exe đang chạy trước khi build lại.

Bản phát hành chính thức được GitHub Actions tự build khi đẩy tag dạng `v*`: workflow `build-windows-exe` đóng gói `StockfishPhoneLink-win64-exe.zip` kèm file `.sha256` và đăng lên trang Releases.

## Giấy phép

- Stockfish đi kèm trong gói tải về theo giấy phép GPL; xem `Copying.txt` và `AUTHORS` trong thư mục giải nén.
- Nguồn Stockfish: https://github.com/official-stockfish/Stockfish
