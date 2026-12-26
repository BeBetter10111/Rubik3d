# SPEC: Rubik 3D Desktop (PyOpenGL)

Tài liệu này là nguồn yêu cầu duy nhất cho Claude Code. Làm theo thứ tự milestone ở mục 12. Các mục ghi **[Đã kiểm chứng]** đã được chạy thử bằng prototype; dùng đúng như ghi, không cần thiết kế lại.

## 1. Mục tiêu

Game Rubik 3x3 3D chạy trên desktop, viết bằng Python + PyOpenGL. Người chơi xoay bằng chuột hoặc bàn phím, chơi tính giờ, xin gợi ý, xem máy tự giải. Sản phẩm cuối là app Windows mở bằng double-click, máy người dùng không cần cài Python.

**Trong V1**
- Khối 3x3, xoay lớp có animation, xoay góc nhìn, zoom
- Hai chế độ: Tự do và Tính giờ
- Xáo trộn, undo/redo, gợi ý 1 bước, tự giải
- Lưu tiến trình, cài đặt và thành tích trên máy
- Đóng gói thành thư mục app + file zip

**Ngoài V1** (không làm, không viết sẵn code chờ)
- Khối 2x2, 4x4 trở lên; chơi online; tài khoản; nhận diện khối qua camera; âm thanh; mobile/web; auto-update

**Giả định, sửa ở đây nếu sai**
- Nền tảng chính: Windows 10/11 64-bit. Code không được chặn Linux/macOS, nhưng không cần đóng gói cho chúng.
- Máy không cần GPU rời, chỉ cần OpenGL 3.3.
- Giao diện tiếng Việt.

## 2. Tech stack

| Thành phần | Chọn | Ghi chú |
|---|---|---|
| Python | 3.13, 64-bit | |
| OpenGL binding | `PyOpenGL==4.0.0` | Không dùng `PyOpenGL-accelerate` |
| Cửa sổ, input | `glfw==2.11.1` | |
| UI | Tự viết bằng OpenGL + Pillow (`ui/toolkit.py`) | **Đổi ngày 2026-12-26**: thay `imgui-bundle==1.93.101`, vì Smart App Control của Windows chặn file binary chưa ký số của nó. Các chỗ khác trong tài liệu nhắc tới ImGui được hiểu là bộ UI này |
| Toán | `numpy==2.5.5` | |
| Ảnh (screenshot, icon) | `pillow==13.0.0` | |
| Đóng gói | `pyinstaller==6.22.3` | |
| Test, lint | `pytest`, `ruff` | |

**[Đã kiểm chứng]** Bộ này chạy cùng nhau trong context OpenGL 3.3 core và sau khi freeze bằng PyInstaller (thử trên Linux; bản Windows cần kiểm tra ở M6). Các gói có binary đều có sẵn wheel cho Windows x64.

**Bắt buộc**
- OpenGL 3.3 core profile, forward-compatible, MSAA 4x. Nếu tạo cửa sổ thất bại thì thử lại không MSAA.
- Cấm fixed-function: `glBegin`, `glVertex`, `glRotate`, `glMatrixMode`, `gluPerspective`, GLUT.
- Không dùng engine hay thư viện thay thế (pygame, Panda3D, moderngl, Ursina).
- Không thêm thư viện `kociemba`: không có wheel Windows. Tự viết solver theo mục 7.

## 3. Kiến trúc

```
rubik3d/
  pyproject.toml
  README.md
  rubik3d.spec            # cấu hình PyInstaller
  assets/fonts/           # font có đủ dấu tiếng Việt + file license
  assets/shaders/         # body.vert/.frag, sticker.vert/.frag
  src/rubik3d/
    __main__.py           # entry point, freeze_support, tham số CLI
    app.py                # vòng lặp chính, nối các phần
    core/                 # KHÔNG import glfw, OpenGL, imgui
      cube.py             # trạng thái khối
      moves.py            # parse notation, bảng nước đi, nghịch đảo
      scramble.py
      history.py          # undo/redo
      session.py          # state machine, timer
    solver/               # KHÔNG import glfw, OpenGL, imgui
      cubie.py            # facelet -> cubie, tọa độ
      tables.py           # move table, pruning table, cache
      two_phase.py
      worker.py           # chạy solver ở process riêng
    render/
      gl_utils.py         # shader, buffer, kiểm tra lỗi
      mesh.py             # khối bo góc, sticker
      camera.py
      renderer.py
      animator.py
    input/
      picking.py          # tia chuột -> sticker
      drag.py             # kéo -> nước xoay
      keyboard.py
    ui/
      panels.py
      strings.py          # toàn bộ chuỗi hiển thị
      theme.py
    storage.py
  tests/
```

Luồng một chiều: input tạo `Move` -> `session` kiểm tra có được phép -> `Cube` đổi trạng thái -> `animator` nội suy hình ảnh -> `renderer` vẽ. Renderer và animator chỉ đọc trạng thái, không bao giờ sửa `Cube`.

## 4. Mô hình khối

### 4.1 Hệ trục và trạng thái **[Đã kiểm chứng]**

Hệ tọa độ tay phải: `+x = R`, `+y = U`, `+z = F`.

26 cubie. Mỗi cubie lưu:
- `home`: vị trí gốc, vector nguyên trong {-1, 0, 1}³
- `pos`: vị trí hiện tại, vector nguyên
- `rot`: hướng hiện tại, ma trận nguyên 3x3

Xoay lớp: với mọi cubie có `pos[axis]` thuộc `layers`, gán `pos = Q @ pos`, `rot = Q @ rot`, trong đó `Q` là ma trận xoay nguyên bội số 90°. Luôn dùng số nguyên cho trạng thái để không tích lũy sai số. Số thực chỉ xuất hiện khi vẽ.

### 4.2 Bảng nước đi **[Đã kiểm chứng]**

`q = +1` là xoay +90° quanh chiều dương của trục (quy tắc bàn tay phải).

| Nước | Trục | Lớp | q |
|---|---|---|---|
| R | x | 1 | -1 |
| L | x | -1 | +1 |
| U | y | 1 | -1 |
| D | y | -1 | +1 |
| F | z | 1 | -1 |
| B | z | -1 | +1 |
| M (theo L) | x | 0 | +1 |
| E (theo D) | y | 0 | +1 |
| S (theo F) | z | 0 | -1 |
| x / y / z | x / y / z | cả 3 | -1 |
| r / l | x | 0,1 / -1,0 | -1 / +1 |
| u / d | y | 0,1 / -1,0 | -1 / +1 |
| f / b | z | 0,1 / -1,0 | -1 / +1 |

Hậu tố: `'` đảo dấu q, `2` nhân đôi. Parser báo lỗi rõ ràng với token không hợp lệ.

### 4.3 Chuỗi facelet

54 ký tự, thứ tự mặt `U R F D L B`, mỗi mặt đọc trái sang phải, trên xuống dưới. Với `i` là hàng, `j` là cột, cùng chạy qua (-1, 0, 1), vị trí của từng ô:

| Mặt | pos | normal |
|---|---|---|
| U | (j, 1, i) | (0, 1, 0) |
| R | (1, -i, -j) | (1, 0, 0) |
| F | (j, -i, 1) | (0, 0, 1) |
| D | (j, -1, -i) | (0, -1, 0) |
| L | (-1, -i, j) | (-1, 0, 0) |
| B | (-j, -i, -1) | (0, 0, -1) |

### 4.4 Đã giải xong

Khối đã giải khi mỗi mặt có 9 ô cùng màu. Không so với trạng thái gốc, vì `x y z` có thể đã đổi hướng cả khối.

## 5. Render

- **Thân cubie**: một mesh khối bo góc (cạnh 0.96, bán kính bo khoảng 0.08), vẽ instanced 26 lần, nhựa đen.
- **Sticker**: một mesh tấm bo góc (cạnh khoảng 0.82, nhô 0.01 khỏi thân), instanced 54 lần, mỗi instance có model matrix và màu.
- **Màu mặc định**: U trắng `#F5F5F5`, D vàng `#FFD500`, F xanh lá `#009B48`, B xanh dương `#0046AD`, R đỏ `#B71234`, L cam `#FF5800`. Có thêm bảng màu cho người mù màu, bật trong Cài đặt.
- **Ánh sáng**: Blinn-Phong, một đèn chính gắn theo camera và ambient. Mặt nào quay về phía người chơi cũng phải đọc rõ màu; đỏ và cam phải phân biệt được.
- **Nền**: gradient tối, không họa tiết.
- **Nhãn mặt** (U R F D L B): bật/tắt trong Cài đặt.
- **Camera**: quỹ đạo quanh tâm, FOV 40°, góc ban đầu thấy U, R, F. Elevation giới hạn ±85°. Zoom có giới hạn, không chui vào khối. Có nút đưa về góc ban đầu.

**Lưu ý kỹ thuật**
- Ma trận numpy là row-major với vector cột. Transpose đúng một lần khi upload; quy ước này nằm ở một chỗ duy nhất trong `gl_utils.py`.
- Instance matrix cần 4 attribute vec4 với `glVertexAttribDivisor(loc, 1)`.
- Viewport dùng framebuffer size, chuột dùng window size. Hai giá trị khác nhau khi Windows scale 125% hoặc 150%.
- Đặt `OpenGL.ERROR_CHECKING = False` trước khi import `OpenGL.GL` ở bản release; để `True` khi chạy với `--debug`.
- Mọi lỗi compile/link shader phải in info log.
- Bật VSync. Khi cửa sổ thu nhỏ thì không vẽ và dùng `glfw.wait_events_timeout`.

### Animation

- Một phần tư vòng: 150 ms mặc định, chỉnh từ 50 đến 400 ms. Nửa vòng: gấp 1.5 lần. Easing ease-out.
- Khi lấy một nước khỏi hàng đợi: cập nhật `Cube` ngay, rồi nội suy hình ảnh từ trạng thái cũ sang mới.
- Tính theo delta time, không theo số frame.
- Người chơi bấm nhanh thì nước đi vào hàng đợi, không được mất nước. Hàng đợi từ 3 nước trở lên thì chạy nhanh gấp đôi.

## 6. Điều khiển

### 6.1 Chuột

| Thao tác | Kết quả |
|---|---|
| Kéo trái bắt đầu trên sticker | Xoay lớp |
| Kéo trái bắt đầu ở nền, hoặc kéo phải ở bất kỳ đâu | Xoay camera |
| Lăn chuột | Zoom |

Khi `imgui.get_io().want_capture_mouse` là True thì khối không nhận chuột.

**Thuật toán kéo xoay lớp**
1. Bắn tia từ chuột, giao với hộp [-1.5, 1.5]³. Lấy điểm chạm, normal `n` và cubie `c`.
2. Chờ chuột đi quá 8 px (nhân theo DPI scale) mới quyết định hướng.
3. Chiếu hai trục tiếp tuyến của mặt (cả hai chiều, tổng 4 hướng) lên màn hình tại điểm chạm. Chọn hướng `d` khớp nhất với hướng kéo.
4. Trục xoay `a = cross(n, d)`, lớp là lớp chứa `c` theo trục đó. Ví dụ kiểm tra: kéo lên ở cột phải mặt F cho `n = +z`, `d = +y`, `a = -x`, tức là nước R.
5. Lớp bám theo chuột theo thời gian thực. Độ dài kéo tương ứng 1.5 đơn vị thế giới bằng 1 radian.
6. Khi thả: làm tròn về bội số 90° gần nhất; nếu vẩy nhanh thì xoay ít nhất 90° theo hướng vẩy. Animation chạy từ góc hiện tại, không nhảy hình.
7. Làm tròn về 0° thì không tính là nước đi. Mỗi lần kéo tạo nhiều nhất một `Move`, kéo lớp giữa tạo M, E hoặc S.

Không bắt đầu kéo khi đang có animation hoặc máy đang tự giải. Mất focus khi đang kéo thì trả lớp về vị trí cũ.

### 6.2 Bàn phím

| Phím | Kết quả |
|---|---|
| U D L R F B, M E S, X Y Z | Nước tương ứng |
| Shift + phím trên | Nước đảo (`'`) |
| Ctrl+Z / Ctrl+Y | Undo / Redo |
| Space | Xáo trộn (Tự do); chuẩn bị ván mới (Tính giờ) |
| H | Gợi ý |
| Home | Đưa camera về ban đầu |
| F11 | Toàn màn hình |
| Esc | Dừng tự giải, hoặc đóng popup đang mở |

- Dùng **key callback** của GLFW, không dùng char callback, để Unikey hoặc bộ gõ tiếng Việt không ảnh hưởng.
- Bỏ qua sự kiện REPEAT với phím xoay.
- Nước đi luôn theo hệ trục cố định ở 4.1, không đổi theo góc camera.

## 7. Solver

Viết thuật toán two-phase (Kociemba) bằng Python + numpy, theo thiết kế sau.

**[Đã kiểm chứng]** Prototype thuần Python: tạo bảng mất khoảng 2 giây; hơn 300 khối xáo 40 nước đều giải được trong giới hạn 24 nước, khối bình thường ra 18-22 nước, lời giải đầu tiên có sau trung vị 0.2 giây, chậm nhất 2 giây. Trường hợp khó như superflip mất khoảng 10 giây. Số đo trên máy Linux, máy thật có thể khác.

### 7.1 Chuẩn hóa

Nước M/E/S và x/y/z làm tâm mặt đổi chỗ. Trước khi giải: với mỗi mặt, đổi ký tự màu của ô tâm hiện tại thành tên mặt đó, áp dụng cho cả 54 ký tự. Lời giải nhận được dùng ngay trên khối hiện tại.

### 7.2 Bảng facelet -> cubie

```python
# URF UFL ULB UBR DFR DLF DBL DRB
CORNERS = [(8,9,20),(6,18,38),(0,36,47),(2,45,11),(29,26,15),(27,44,24),(33,53,42),(35,17,51)]
# UR UF UL UB DR DF DL DB FR FL BL BR
EDGES = [(5,10),(7,19),(3,37),(1,46),(32,16),(28,25),(30,43),(34,52),(23,12),(21,41),(50,39),(48,14)]
```

Sinh 18 nước cơ bản bằng cách chạy từng nước trên `Cube` rồi chuyển sang cubie, không chép tay bảng hoán vị.

### 7.3 Hai pha

| | Pha 1 | Pha 2 |
|---|---|---|
| Nước dùng | 18 nước U R F D L B | U, U2, U', D, D2, D', R2, F2, L2, B2 |
| Tọa độ | twist 2187, flip 2048, slice 495 (chỉ tập vị trí) | corner perm 40320, UD-edge perm 40320, slice perm 24 |
| Pruning table | twist x slice, flip x slice | corner x slice perm, UD-edge x slice perm |

- Tìm kiếm IDA*, heuristic là max của hai pruning table. Pruning table sinh bằng BFS vector hóa numpy.
- Khi tìm kiếm, đổi move table sang list và pruning table sang `bytes`; truy cập phần tử numpy trong vòng lặp Python rất chậm.
- Bỏ nước cùng mặt liên tiếp, và chỉ giữ một thứ tự cho hai mặt đối nhau.
- Độ dài tối đa 24, pha 2 tối đa 10 nước. Không cần chứng minh lời giải là ngắn nhất.
- **Không dừng ở lời giải đầu tiên**: tìm tiếp lời giải ngắn hơn (giới hạn mới = độ dài tốt nhất - 1) đến khi tổng thời gian đạt 0.5 giây hoặc hết khả năng. Thiếu bước này, khối chỉ lệch một nước `R` lại nhận lời giải 8 nước, khiến Gợi ý trông sai. **[Đã kiểm chứng]** Có bước này, khối lệch 1, 2, 3, 4 và 6 nước đều ra lời giải đúng bằng từng ấy nước.
- Timeout 30 giây, báo cho người chơi nếu quá.

### 7.4 Chạy nền

- Solver thuần Python giữ GIL, nên phải chạy ở **process riêng** (`multiprocessing`, start method `spawn`), không dùng thread.
- `multiprocessing.freeze_support()` là lệnh đầu tiên trong `if __name__ == "__main__"`. Thiếu dòng này thì bản `.exe` sẽ mở cửa sổ liên tục.
- Process con không được import `glfw`, `OpenGL` hay `imgui`.
- Bảng được cache thành `.npz` trong thư mục dữ liệu người dùng, có số version. Cache hỏng hoặc sai version thì tạo lại.
- Kết quả gắn với chuỗi facelet lúc gửi. Nếu khối đã thay đổi thì bỏ kết quả đó.
- Đóng app thì process con phải tắt theo.

### 7.5 Kiểm tra kết quả

Luôn áp lời giải lên bản sao của `Cube` và xác nhận đã giải trước khi trả về UI.

## 8. Luật chơi

### 8.1 Trạng thái

`FREE`, `INSPECTION`, `SOLVING`, `SOLVED`, `AUTO_SOLVING`

### 8.2 Tự do

- Xoay, xáo trộn, đặt lại, undo/redo, gợi ý, tự giải lúc nào cũng dùng được.
- **Gợi ý**: hiện nước tiếp theo và tô sáng lớp cần xoay. Người chơi tự xoay. Nếu đi đúng gợi ý, dùng tiếp lời giải cũ; nếu đi khác, giải lại ở lần bấm sau.
- **Tự giải**: hiện danh sách nước đi, có tạm dừng, chạy tiếp, đi từng bước và dừng hẳn. Trong lúc chạy, khóa nước xoay của người chơi, vẫn cho xoay camera.

### 8.3 Tính giờ

1. Bấm "Ván mới": khối về trạng thái giải xong rồi xáo trộn.
2. Quan sát 15 giây (tắt được trong Cài đặt). Chỉ được xoay camera và xoay cả khối X/Y/Z.
3. Đồng hồ chạy từ nước xoay lớp đầu tiên, hoặc khi hết giờ quan sát.
4. Đồng hồ dừng đúng lúc `Cube` đạt trạng thái giải xong, không chờ animation.
5. Hiện kết quả: thời gian, số nước, TPS, có phải kỷ lục mới không.

- Undo, gợi ý và tự giải bị khóa.
- Rời ván giữa chừng thì hỏi xác nhận, và ván không được lưu vào thành tích.
- Dùng `time.perf_counter()`. Thu nhỏ cửa sổ không dừng đồng hồ.
- X/Y/Z không tính là nước. Mỗi nước lớp khác tính 1, kể cả nửa vòng và M/E/S.

### 8.4 Xáo trộn

25 nước ngẫu nhiên từ U R F D L B với hậu tố rỗng, `'`, `2`. Không lặp mặt liền trước, không có dạng A-B-A với A và B đối nhau. Kết quả không được là khối đã giải. Hỗ trợ seed để test. Hiện chuỗi xáo trộn và cho copy.

### 8.5 Undo/redo

Không giới hạn số bước. Có nước mới sau undo thì xóa nhánh redo. Xáo trộn và đặt lại xóa toàn bộ lịch sử.

## 9. Giao diện

- **Thanh trên**: chọn chế độ, Cài đặt, Trợ giúp.
- **Panel phải** (thu gọn được): nút theo chế độ, số nước, lịch sử nước đi, chuỗi xáo trộn.
- **Đồng hồ**: chữ lớn ở giữa phía trên, chỉ có trong Tính giờ.
- **Popup**: Kết quả, Cài đặt, Thành tích, Trợ giúp phím tắt.
- **Cài đặt**: tốc độ animation, bảng màu, nhãn mặt, bật/tắt quan sát, cỡ chữ UI, độ nhạy chuột.
- **Thành tích**: tốt nhất, trung bình 5 ván (bỏ tốt nhất và tệ nhất), 20 ván gần đây, xóa thành tích có xác nhận.
- Nút không dùng được thì disable và có tooltip nói lý do.
- Khi solver chạy: hiện "Đang tìm lời giải..." kèm nút Hủy. UI không được đứng hình.
- Font: Be Vietnam Pro hoặc Noto Sans, kèm file license OFL. Font mặc định của ImGui không đủ dấu tiếng Việt.
- Cửa sổ mặc định 1280x800, nhỏ nhất 900x600. Panel không che khối: tâm khối nằm giữa vùng còn trống.

## 10. Lưu trữ

Thư mục: `%LOCALAPPDATA%\Rubik3D` trên Windows; `~/.local/share/rubik3d` trên Linux; `~/Library/Application Support/Rubik3D` trên macOS.

| File | Nội dung |
|---|---|
| `settings.json` | Cài đặt, kích thước cửa sổ |
| `session.json` | Trạng thái khối và lịch sử của chế độ Tự do |
| `stats.json` | Các ván Tính giờ: ngày UTC, thời gian ms, số nước, chuỗi xáo trộn |
| `solver_tables.npz` | Cache của solver |
| `rubik3d.log` | Log, xoay vòng 1 MB x 3 file |

- Mỗi JSON có `schema_version`. Ghi ra file tạm rồi `os.replace`.
- File hỏng: đổi tên thành `*.corrupt`, dùng giá trị mặc định, app vẫn mở.
- Không ghi gì vào thư mục cài đặt app.
- Đóng app giữa ván Tính giờ thì ván đó bị bỏ.

## 11. Yêu cầu chất lượng

**Hiệu năng** (máy chỉ có GPU tích hợp, 1280x800)
- Giữ 60 FPS khi xoay, kể cả khi solver đang chạy.
- Từ lúc bấm phím đến khi lớp bắt đầu quay: trong vòng 2 frame.
- Mở app đến khi thấy khối: dưới 3 giây, không tính lần đầu tạo bảng. Tạo bảng chạy nền, không chặn chơi.

**Lỗi**
- Không có OpenGL 3.3: hiện hộp thoại nêu phiên bản tìm thấy và gợi ý cập nhật driver, không thoát im lặng. Trên Windows dùng `ctypes.windll.user32.MessageBoxW`, vì bản đóng gói không có console.
- Exception chưa bắt: ghi log, hiện hộp thoại có đường dẫn file log.

**CLI**
- `--debug`: bật kiểm tra lỗi GL, hiện FPS.
- `--smoke-test PATH.png`: mở app, áp chuỗi `R U R' U'`, vẽ 30 frame, giải bằng solver process, lưu screenshot, thoát mã 0. Có lỗi thì thoát mã khác 0. Không đọc hay ghi dữ liệu người dùng thật.

### Test tự động

`core` và `solver` chạy được trên máy không có màn hình. Tối thiểu gồm:

1. Mỗi nước lặp 4 lần về trạng thái đầu; nước rồi nước đảo về trạng thái đầu.
2. Bậc của chuỗi: `R U` = 105, `R U R' U'` = 6, `R U'` = 63.
3. Các cặp cho cùng facelet: `M` và `L' R x'`; `E` và `U D' y'`; `S` và `F' B z`; `r` và `L x`; `u` và `D y`; `f` và `B z`.
4. Facelet sau chuỗi, tính từ khối đã giải:

```
R
UUFUUFUUFRRRRRRRRRFFDFFDFFDDDBDDBDDBLLLLLLLLLUBBUBBUBB
U
UUUUUUUUUBBBRRRRRRRRRFFFFFFDDDDDDDDDFFFLLLLLLLLLBBBBBB
F
UUUUUULLLURRURRURRFFFFFFFFFRRRDDDDDDLLDLLDLLDBBBBBBBBB
R U R' U'
UULUUFUUFRRUBRRURRFFDFFUFFFDDRDDDDDDBLLLLLLLLBRRBBBBBB
```

5. Sau `x y`: `is_solved` là True, dù facelet khác trạng thái gốc.
6. Solver: 100 khối xáo ngẫu nhiên có seed, dùng cả M/E/S, nước đôi lớp và x/y/z; lời giải áp vào phải ra khối đã giải, dài không quá 24.
7. Solver với khối đã giải trả về danh sách rỗng; với khối sau `R` trả về đúng một nước `R'`.
8. Kéo chuột: đủ 6 mặt x 4 hướng, so với bảng nước mong đợi, trong đó có ví dụ ở 6.1.
9. State machine: mọi chuyển trạng thái và mọi hành động bị khóa ở mục 8.
10. Storage: file thiếu, file hỏng, sai version.

## 12. Milestone

Xong mỗi milestone: chạy `pytest` và `ruff check`, commit, báo ngắn kết quả rồi mới sang bước tiếp. Từ M2 trở đi, chụp screenshot và **mở ảnh ra xem** trước khi báo xong.

| | Nội dung | Điều kiện hoàn thành |
|---|---|---|
| M1 | `core`: khối, nước đi, xáo trộn, undo | Test 1-5 đạt |
| M2 | Cửa sổ, shader, khối 3D, camera | Screenshot khối đã giải và sau `R U R' U'` khớp facelet ở mục 11 |
| M3 | Animation, bàn phím, kéo chuột | Test 8 đạt; bấm nhanh 20 phím không mất nước nào |
| M4 | Solver, process nền, gợi ý, tự giải | Test 6-7 đạt; không tụt khung hình khi đang giải |
| M5 | UI, Tính giờ, lưu trữ, cài đặt | Test 9-10 đạt; tiếng Việt hiển thị đủ dấu trong screenshot |
| M6 | Đóng gói Windows, README | Đạt checklist mục 13 |

## 13. Đóng gói desktop

- PyInstaller **onedir**, windowed, có icon tự vẽ và thông tin version. Không dùng onefile: mở chậm hơn và dễ bị antivirus báo nhầm.
- Build trong **venv sạch** chỉ có dependency của dự án. **[Đã kiểm chứng]** Trên Linux, build từ môi trường có sẵn nhiều thư viện ra 690 MB, từ venv sạch ra 138 MB.
- **Phải gom binary của glfw**. **[Đã kiểm chứng]** Trên Linux, thiếu bước này thì bản đóng gói lỗi `Failed to load GLFW3 shared library`. Trong file `.spec`:

```python
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs
binaries = collect_dynamic_libs("glfw")
datas = collect_data_files("glfw") + [("assets", "assets")]
```

- Đọc asset qua một hàm `resource_path()` duy nhất, chạy đúng cả khi dev lẫn khi đã freeze (`sys._MEIPASS`).
- Script `build.ps1`: tạo venv, cài dependency, chạy test, build, chạy smoke test trên `.exe`, nén thành `Rubik3D-<version>-win64.zip`.
- PyInstaller không cross-compile: bản Windows phải build trên Windows.

**Checklist nghiệm thu**
- [ ] `Rubik3D.exe --smoke-test out.png` thoát mã 0, ảnh đúng
- [ ] Mở `.exe` chỉ hiện một cửa sổ, không có console
- [ ] Gợi ý và Tự giải chạy trong bản `.exe`
- [ ] Chạy được từ đường dẫn có dấu cách và dấu tiếng Việt
- [ ] Đóng app không còn process nào sót lại
- [ ] Giải nén và chạy được trên máy không cài Python
- [ ] Hiển thị và click đúng ở Windows scale 100% và 150%

README cần có: cách chơi, phím tắt, chạy từ source, cách build, và ghi chú rằng app chưa ký số nên Windows SmartScreen có thể cảnh báo.

## 14. Quy tắc cho Claude Code

- Code đơn giản, có type hint. Không thêm lớp trừu tượng cho tính năng ngoài V1. Comment chỉ để giải thích lý do.
- Tên biến, hàm và comment bằng tiếng Anh. Chuỗi hiển thị bằng tiếng Việt, đặt trong `ui/strings.py`.
- Không sửa giá trị mong đợi trong test để cho qua. Nếu thấy spec sai, dừng lại và nêu rõ chỗ sai.
- Không thêm dependency ngoài mục 2 khi chưa hỏi.
- Không chép code từ các solver GPL (`kociemba`, `RubikTwoPhase`).
- Việc nào không tự kiểm tra được (máy khác, DPI, cảm giác kéo chuột) thì liệt kê để người dùng thử, không ghi là đã đạt.
