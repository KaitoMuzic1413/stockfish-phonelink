# Stockfish + Phone Link

Ứng dụng Windows dùng Stockfish để theo dõi và gợi ý nước đi cho bàn cờ đang hiển thị trong **Phone Link** (Phone screen / màn hình điện thoại phản chiếu trên Windows).

Ứng dụng có 2 phần:
- **Cửa sổ chính**: `Stockfish • Phone Link` để chọn màu quân, bắt đầu/dừng theo dõi, refresh/reset, xem bàn cờ và phân tích FEN.
- **Cửa sổ gợi ý nhỏ**: hiện nước đi Stockfish gợi ý khi đang theo dõi.

## Điều kiện cần

- **Windows 11** (khuyến nghị) có cài **Phone Link**.
- Điện thoại Android đã liên kết với Phone Link và bật được tính năng **Phone screen** (phản chiếu màn hình điện thoại lên Windows).
- Mở bàn cờ Checkmate!/bàn cờ trong Phone Link, cửa sổ Phone Link **không bị thu nhỏ** và bàn cờ phải nhìn rõ trên màn hình.
- **Python 3.11+** (khuyến nghị Python 3.13) đã cài trên Windows và có lệnh `python` trong PATH.
- Kết nối Internet cho lần chạy `Setup.cmd` đầu tiên (để cài thư viện Python và tải Stockfish).

## Tải về

### Cách 1: Tải từ GitHub Release (dành cho người dùng)

1. Vào trang **Releases** của repo GitHub.
2. Tải file `StockfishPhoneLink-win64-exe.zip` ở phần **Assets**.
3. Giải nén toàn bộ vào một thư mục, ví dụ `C:\Stockfish-PhoneLink`.
4. Mở `StockfishPhoneLink.exe` trong thư mục đã giải nén. Bản này đã kèm Stockfish và tài nguyên, **không cần cài Python** hoặc chạy `Setup.cmd`.
5. Nếu app không mở được, xem `startup-error.log` trong `%APPDATA%\StockfishPhoneLink`.

### Cách 2: Tải mã nguồn

```powershell
git clone https://github.com/KaitoMuzic1413/stockfish-phonelink.git
cd <repo>
```

Hoặc bấm **Code > Download ZIP** trên GitHub rồi giải nén.

## Cài đặt và chạy trên Windows 11

1. Cài Python từ https://www.python.org/downloads/windows/  
   Khi cài, tick **Add python.exe to PATH**.
2. Mở thư mục dự án/giải nén.
3. **Cách nhanh (1 file):** double-click `StockfishPhoneLink.cmd`  
   - Lần đầu sẽ tự chạy cài đặt (tạo `.venv`, cài thư viện, tải Stockfish nếu cần) rồi mở app.
   - Các lần sau mở thẳng app.
4. **Cách tách riêng (nếu muốn):** chạy `Setup.cmd` 1 lần, sau đó chạy `Start.cmd`.

> `StockfishPhoneLink.cmd` / `Start.cmd` là launcher mã nguồn. Bản phát hành EXE có thể chạy trực tiếp, không cần Python.
## Cách dùng

1. Mở **Phone Link** trên Windows 11 và mở **Phone screen**.
2. Mở bàn cờ trên điện thoại sao cho bàn cờ hiển thị rõ trong cửa sổ Phone Link.
3. Mở ứng dụng `Stockfish • Phone Link`.
4. Chọn **Trắng**, **Đen** hoặc **Tự động** cho màu quân của bạn.
5. Nếu dùng theme/bộ quân mới, bấm **Thêm ảnh mẫu bàn cờ** và chọn ảnh capture rõ nét ở thế xuất phát, đủ 32 quân. App tự tìm khung bàn trong ảnh; ảnh mẫu mới sẽ thay ảnh mẫu đang lưu.
6. Bấm **Bắt đầu**.
   - Lúc mới mở: nút **Bắt đầu** bấm được, nút **Dừng** bị mờ.
   - Sau khi bấm **Bắt đầu**: nút **Bắt đầu** bị mờ, nút **Dừng** sáng để bấm.
7. Cửa sổ gợi ý nhỏ sẽ hiện nước đi Stockfish đề xuất. Dùng **Dừng** để dừng theo dõi, **Refresh thế cờ** để đọc lại thế cờ hiện tại trên Phone Link, **Reset bàn cờ** để đặt lại bàn trong ứng dụng. Khi bấm **Bắt đầu**, app tự tìm cửa sổ Phone screen; nếu cửa sổ đang thu nhỏ, app sẽ khôi phục rồi quét bàn cờ. App chụp riêng cửa sổ nên cửa sổ khác che lên không ảnh hưởng. Nếu thế cờ khác vị trí ban đầu, app hỏi **Tới lượt quân nào?**; sau đó đồng bộ và phân tích bằng Stockfish khi đến lượt bên bạn. Khi có nước đi mới, quân tương ứng di chuyển mượt trên bàn cờ trong app. Vua bị chiếu sẽ nhấp viền đỏ; khi chiếu hết, app báo bên thắng và ngừng đề xuất nước đi. Lỗi khi quét, đồng bộ hoặc phân tích sẽ hiện thông báo và được ghi vào `recognition.log` trong `%APPDATA%\StockfishPhoneLink`.

## Lưu ý

- Nhận diện hình ảnh có thể sai khi bàn bị mờ, đổi bộ quân hoặc cửa sổ Phone Link bị thu nhỏ/đóng. Theme đổi màu ô có thể được học khi bàn ở thế xuất phát; bộ quân/kiểu đồ họa khác cũng cần học từ thế xuất phát hoặc ảnh mẫu. Không thể cam kết nhận diện mọi kiểu quân nếu chưa có dữ liệu kiểm thử. Cửa sổ khác che lên Phone Link không ảnh hưởng vì app chụp riêng cửa sổ Phone Link.
- Quyền nhập thành và bắt tốt qua đường có thể chưa xác định được khi đồng bộ giữa ván.
- Hãy kiểm tra lại thế cờ trước khi dùng gợi ý. Chỉ dùng engine khi luật chơi/giải đấu cho phép.
- Nhật ký và trạng thái cục bộ (`recognition.log`, `board_profile.*`, `move_session.json`, `.venv/`, `engine/`) được bỏ qua khỏi Git.

## Đưa ứng dụng lên GitHub Release (để người dùng tải về và chạy)

### Chuẩn bị bản phát hành dạng `.zip` (đơn giản)

1. Đảm bảo code chạy ổn trên Windows 11.
2. Tạo file nén chứa các file cần thiết (không kèm `.venv/`, `__pycache__/`, log, file trạng thái cá nhân):
   - `app.py`, `board_locator.py`, `bootstrap.py`, `move_reader.py`, `phone_capture.py`, `piece_recognizer.py`
   - `requirements.txt`, `README.md`
   - `Setup.cmd`, `Start.cmd`, `bin/`, `.vscode/` (nếu muốn giữ lệnh `stockfish` trong VS Code)
3. Đặt tên ví dụ: `Stockfish-PhoneLink-win64.zip`.

Tạo zip bằng PowerShell (chạy trong thư mục dự án):

```powershell
$items = @(
  'app.py','board_locator.py','bootstrap.py','move_reader.py','phone_capture.py','piece_recognizer.py',
  'requirements.txt','README.md','Setup.cmd','Start.cmd','bin','.vscode'
)
Compress-Archive -Path $items -DestinationPath .\Stockfish-PhoneLink-win64.zip -Force
```

4. Đẩy code lên GitHub:

```powershell
git add .
git commit -m "Prepare release"
git push origin main
```

5. Tạo Release trên GitHub:
   - Vào repo > **Releases** > **Draft a new release**.
   - Chọn/tao tag, ví dụ `v1.0.0`.
   - Title: `Stockfish PhoneLink v1.0.0`.
   - Mô tả ngắn cách chạy (`Setup.cmd` rồi `Start.cmd`, cần Windows 11 + Phone Link).
   - Kéo thả file `Stockfish-PhoneLink-win64.zip` vào phần **Assets**.
   - Bấm **Publish release**.

Người dùng sẽ tải `.zip` từ Release, giải nén, chạy `Setup.cmd` một lần rồi mở `Start.cmd`.

### Đóng gói thư mục `.exe` hoàn chỉnh

Trên Windows, sau khi môi trường đã được cài đặt và có Stockfish trong `engine\stockfish`, chạy:

```powershell
.\Build-Exe.ps1
```

Build tạo `PhoneLink-App\` ngay tại root, gồm `StockfishPhoneLink.exe`, thư mục `_internal` chứa thư viện/engine/tài nguyên, hướng dẫn và thông báo giấy phép Stockfish; đồng thời tạo `PhoneLink-App-win64.zip` để tải lên Release. Người dùng giải nén toàn bộ ZIP rồi mở `PhoneLink-App\StockfishPhoneLink.exe`; giữ nguyên `_internal` cạnh EXE. Không cần cài Python hoặc tải Stockfish riêng. Script cũng cập nhật `dist\StockfishPhoneLink.exe` cũ sang cùng bản mới; hãy đóng bản `dist` đang chạy trước khi build lại.

## Giấy phép / thành phần bên thứ ba

- Stockfish được tải từ bản phát hành chính thức: https://github.com/official-stockfish/Stockfish
- Giấy phép Stockfish đi kèm trong `engine/stockfish/Copying.txt` sau khi chạy Setup.
