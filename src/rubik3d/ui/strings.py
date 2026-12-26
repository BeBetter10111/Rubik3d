"""All text shown to the player."""

from ..core.moves import Move
from ..core.session import Blocked

APP_NAME = "Rubik 3D"

NO_OPENGL = (
    "Không mở được OpenGL 3.3.\n\nPhiên bản tìm thấy: {found}\n\n"
    "Hãy cập nhật driver card đồ họa từ trang của Intel, AMD hoặc NVIDIA rồi mở lại."
)
CRASHED = "Ứng dụng gặp lỗi và phải đóng.\n\nChi tiết nằm trong file log:\n{path}"
UNKNOWN_VERSION = "không xác định"

MODE_FREE = "Tự do"
MODE_TIMED = "Tính giờ"
SETTINGS = "Cài đặt"
STATS = "Thành tích"
HELP = "Trợ giúp"
SHOW_PANEL = "‹"
HIDE_PANEL = "›"
CLOSE_ICON = "×"

SCRAMBLE = "Xáo trộn"
RESET = "Đặt lại"
UNDO = "Hoàn tác"
REDO = "Làm lại"
HINT = "Gợi ý"
SOLVE = "Tự giải"
NEW_GAME = "Ván mới"
RESET_VIEW = "Góc nhìn ban đầu"
TURN_COUNT = "Số nước: {count}"
SCRAMBLE_TEXT = "Chuỗi xáo trộn"
NO_SCRAMBLE = "Chưa xáo trộn"
COPY = "Chép"
COPIED = "Đã chép chuỗi xáo trộn."
HISTORY = "Lịch sử"
NO_HISTORY = "Chưa có nước nào"
SOLUTION = "Lời giải ({index}/{total})"

SOLVING = "Đang tìm lời giải..."
CANCEL = "Hủy"
AUTO_RUNNING = "Đang tự giải"
AUTO_PAUSED = "Đã tạm dừng"
PAUSE = "Tạm dừng"
RESUME = "Chạy tiếp"
STEP = "Một bước"
STOP = "Dừng hẳn"
STEP_NEEDS_PAUSE = "Tạm dừng trước để đi từng bước."
SOLVER_TIMEOUT = "Không tìm được lời giải trong 30 giây. Hãy thử lại."
SOLVER_ERROR = "Bộ giải gặp lỗi. Hãy thử lại."
CUBE_CHANGED = "Khối đã thay đổi nên lời giải đang tìm bị bỏ."

PRESS_NEW_GAME = "Bấm Ván mới hoặc phím Space để bắt đầu"
INSPECTING = "Quan sát"
INSPECTING_FREE = "Đồng hồ chạy từ nước xoay đầu tiên"

RESULT = "Kết quả"
NEW_RECORD = "Kỷ lục mới!"
TIME = "Thời gian"
TURNS = "Số nước"
TPS = "Nước mỗi giây (TPS)"
CLOSE = "Đóng"

BEST = "Tốt nhất"
AVERAGE_5 = "Trung bình 5 ván"
RECENT = "20 ván gần đây"
NO_GAMES = "Chưa có ván Tính giờ nào hoàn thành."
DATE = "Ngày"
CLEAR_STATS = "Xóa thành tích"
CONFIRM_CLEAR = "Xóa toàn bộ thành tích? Không thể khôi phục lại."
DELETE = "Xóa"
CONFIRM_LEAVE = "Bỏ ván đang chơi? Ván này sẽ không được lưu vào thành tích."
LEAVE = "Bỏ ván"
KEEP_PLAYING = "Chơi tiếp"
CONFIRM = "Xác nhận"

TURN_SPEED = "Thời gian xoay"
MILLISECONDS = "{value} ms"
PALETTE = "Bảng màu"
PALETTE_STANDARD = "Chuẩn"
PALETTE_COLORBLIND = "Mù màu"
FACE_LABELS = "Hiện nhãn mặt U R F D L B"
INSPECTION = "Giới hạn 15 giây quan sát"
FONT_SIZE = "Cỡ chữ"
SENSITIVITY = "Độ nhạy chuột"
MINUS = "−"
PLUS = "+"

HELP_ROWS = [
    ("U D L R F B", "Xoay mặt trên, dưới, trái, phải, trước, sau"),
    ("M E S", "Xoay lớp giữa"),
    ("X Y Z", "Xoay cả khối"),
    ("Shift + phím xoay", "Xoay ngược chiều"),
    ("Ctrl+Z / Ctrl+Y", "Hoàn tác / Làm lại"),
    ("Space", "Xáo trộn, hoặc ván mới khi Tính giờ"),
    ("H", "Gợi ý"),
    ("Home", "Đưa góc nhìn về ban đầu"),
    ("F11", "Toàn màn hình"),
    ("Esc", "Đóng cửa sổ con, hoặc dừng tự giải"),
    ("Kéo trái trên khối", "Xoay lớp"),
    ("Kéo nền, kéo phải", "Xoay góc nhìn"),
    ("Lăn chuột", "Phóng to, thu nhỏ"),
]

BLOCKED = {
    Blocked.AUTO_SOLVING: "Máy đang tự giải. Dừng hẳn để tiếp tục.",
    Blocked.TIMED_MODE: "Không dùng được trong chế độ Tính giờ.",
    Blocked.TIMED_ONLY: "Chỉ dùng trong chế độ Tính giờ.",
    Blocked.NEED_NEW_GAME: "Bấm Ván mới để bắt đầu.",
    Blocked.NOTHING_TO_UNDO: "Chưa có nước nào để hoàn tác.",
    Blocked.NOTHING_TO_REDO: "Không có nước nào để làm lại.",
    Blocked.ALREADY_SOLVED: "Khối đã được giải xong.",
}
BUSY_SOLVING = "Đang tìm lời giải."

FACE_NAMES = {"U": "trên", "D": "dưới", "L": "trái", "R": "phải", "F": "trước", "B": "sau"}
TURN_NAMES = {1: "theo chiều kim đồng hồ", -1: "ngược chiều kim đồng hồ", 2: "nửa vòng"}


def hint_text(move: Move) -> str:
    return f"Xoay mặt {FACE_NAMES[move.base]} {TURN_NAMES[move.turns]}"


def format_time(milliseconds: int | None) -> str:
    if milliseconds is None:
        return "–"
    minutes, rest = divmod(milliseconds // 10, 6000)
    seconds = f"{rest // 100}.{rest % 100:02d}"
    return f"{minutes}:{seconds:0>5}" if minutes else seconds
