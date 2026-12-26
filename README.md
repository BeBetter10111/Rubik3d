# Rubik 3D

Game Rubik 3x3 3D cho Windows, viết bằng Python và PyOpenGL. Có chế độ Tự do, chế độ Tính giờ, gợi ý từng nước và tự giải.

Cần Windows 10/11 64-bit và card đồ họa hỗ trợ OpenGL 3.3.

## Cài và mở

1. Giải nén `Rubik3D-<phiên bản>-win64.zip` vào một thư mục bất kỳ.
2. Mở `Rubik3D.exe`. Không cần cài Python.

App chưa được ký số nên Windows SmartScreen có thể hiện cảnh báo "Windows protected your PC". Nếu bạn tải file từ nguồn mình tin tưởng, bấm **More info** rồi **Run anyway**. Smart App Control của Windows 11 cũng có thể chặn app chưa ký, và không có nút bỏ qua.

## Cách chơi

**Tự do**: xoay thoải mái, xáo trộn, hoàn tác, xin gợi ý hoặc để máy tự giải. Gợi ý tô sáng lớp cần xoay, bạn tự xoay lớp đó.

**Tính giờ**: bấm **Ván mới**, quan sát tối đa 15 giây, rồi giải. Trong lúc quan sát bạn có thể xoay góc nhìn và xoay cả khối (X/Y/Z). Đồng hồ chạy từ nước xoay lớp đầu tiên hoặc khi hết giờ quan sát, và dừng khi khối được giải xong. Hoàn tác, gợi ý và tự giải bị khóa.

### Chuột

| Thao tác | Kết quả |
|---|---|
| Kéo trái trên khối | Xoay lớp |
| Kéo trái ở nền, hoặc kéo phải | Xoay góc nhìn |
| Lăn chuột | Phóng to, thu nhỏ |

### Phím tắt

| Phím | Kết quả |
|---|---|
| U D L R F B | Xoay mặt trên, dưới, trái, phải, trước, sau |
| M E S | Xoay lớp giữa |
| X Y Z | Xoay cả khối |
| Shift + phím xoay | Xoay ngược chiều |
| Ctrl+Z / Ctrl+Y | Hoàn tác / Làm lại |
| Space | Xáo trộn (Tự do), ván mới (Tính giờ) |
| H | Gợi ý |
| Home | Đưa góc nhìn về ban đầu |
| F11 | Toàn màn hình |
| Esc | Đóng cửa sổ con, hoặc dừng tự giải |

## Dữ liệu

Cài đặt, khối đang chơi, thành tích và file log nằm trong `%LOCALAPPDATA%\Rubik3D`. Xóa thư mục này để đưa app về ban đầu.

## Chạy từ source

Cần Python 3.13 64-bit.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m rubik3d
```

| Tham số | Tác dụng |
|---|---|
| `--debug` | Kiểm tra lỗi OpenGL, hiện FPS |
| `--smoke-test anh.png` | Tự kiểm tra, lưu ảnh chụp rồi thoát; mã 0 là đạt |

Kiểm tra code:

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\ruff check
```

## Build bản Windows

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

Script tạo môi trường sạch `.venv-build`, chạy test, build, chạy thử file `.exe` rồi tạo `dist\Rubik3D-<phiên bản>-win64.zip`. Nếu Smart App Control trên máy build chặn file `.exe`, thêm `-SkipSmokeTest` để vẫn tạo zip, rồi chạy thử `Rubik3D.exe --smoke-test anh.png` trên máy khác trước khi chia sẻ.

Phải build trên Windows vì PyInstaller không build chéo hệ điều hành.

## Giấy phép

Mã nguồn theo [LICENSE](LICENSE). Font Be Vietnam Pro theo SIL Open Font License, xem `assets/fonts/OFL.txt`.
