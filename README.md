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
4. Mở `StockfishPhoneLink.exe` trong thư mục đã giải nén. Bản này đã kèm Stockfish và tài nguyên, **không cần cài Python**, không cần chạy `Setup.cmd`. Không đổi tên/xóa thư mục `stockfish` đi kèm.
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

> `StockfishPhoneLink.cmd` / `Start.cmd` là file chạy (launcher), không phải file `.exe`. Muốn có file `.exe` đơn, xem mục "Đóng gói file .exe".
## Cách dùng

1. Mở **Phone Link** trên Windows 11 và mở **Phone screen**.
2. Mở bàn cờ trên điện thoại sao cho bàn cờ hiển thị rõ trong cửa sổ Phone Link.
3. Mở ứng dụng `Stockfish • Phone Link`.
4. Chọn quân của bạn:
   - **Trắng / Đen**: chọn thủ công.
   - **Auto**: tự nhận màu quân ở dưới.
5. Bấm **Bắt đầu**.
   - Lúc mới mở: nút **Bắt đầu** bấm được, nút **Dừng** bị mờ.
   - Sau khi bấm **Bắt đầu**: nút **Bắt đầu** bị mờ, nút **Dừng** sáng để bấm.
6. Cửa sổ gợi ý nhỏ sẽ hiện nước đi Stockfish đề xuất.
7. Dùng **Dừng** để dừng theo dõi, **Refresh thế cờ** để đọc lại thế cờ hiện tại trên Phone Link, **Reset bàn cờ** để đặt lại bàn trong ứng dụng. App chụp riêng cửa sổ Phone Link nên cửa sổ khác che lên vẫn nhận diện được (chỉ cần không thu nhỏ/đóng Phone Link); đổi kích thước cửa sổ app tự kết nối lại. Nếu ván đã đi vài nước mà chưa rõ lượt đi, app hỏi **Tới lượt quân nào?** với hai nút **Trắng**/**Đen**.

### Giải Puzzle

1. Bật **Chế độ Puzzle**.
2. Chọn màu quân ở dưới bàn Phone Link (bên đó được coi là bên đi trước khi mở bài mới).
3. Mở bài tập trong Phone Link rồi bấm **Bắt đầu**.
4. Stockfish sẽ hiển thị nước gợi ý và một vài nước tiếp diễn.

## Lưu ý

- Nhận diện hình ảnh có thể sai khi bàn bị mờ, đổi bộ quân hoặc cửa sổ Phone Link bị thu nhỏ/đóng. Cửa sổ khác che lên Phone Link không ảnh hưởng vì app chụp riêng cửa sổ Phone Link.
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

### (Tuỳ chọn) Đóng gói thành file `.exe` để người dùng mở trực tiếp

Nếu muốn người dùng “mở file application để chạy” đúng kiểu ứng dụng `.exe`, có thể đóng gói bằng PyInstaller trên Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconsole --onefile --name StockfishPhoneLink app.py
```

Sau khi build, file sẽ nằm ở `dist\StockfishPhoneLink.exe`.

Khi phát hành bản `.exe`, nên đóng gói kèm:
- `StockfishPhoneLink.exe`
- thư mục `engine\stockfish\` (hoặc hướng dẫn chạy Setup để tải Stockfish)
- các file cần thiết khác nếu app phụ thuộc đường dẫn local

Kiểm tra chạy file `.exe` trên máy Windows 11 sạch (không có môi trường dev) trước khi upload lên GitHub Release.

## Giấy phép / thành phần bên thứ ba

- Stockfish được tải từ bản phát hành chính thức: https://github.com/official-stockfish/Stockfish
- Giấy phép Stockfish đi kèm trong `engine/stockfish/Copying.txt` sau khi chạy Setup.
