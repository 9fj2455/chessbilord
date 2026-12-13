# ♟️ Python Chess Battle & Game Report

Ứng dụng chơi cờ vua và phân tích ván đấu mã nguồn mở viết bằng **Python** (`pygame-ce` & `python-chess`), mang giao diện hiện đại lấy cảm hứng từ Chess.com. Hỗ trợ đấu với AI đa engine (Stockfish, RubiChess...), đấu 2 máy qua mạng ngang hàng (Peer-to-Peer), nhận diện 3.600+ khai cuộc ECO và phân tích ván đấu chuyên sâu (`Game Report`).

---

## ✨ Tính năng nổi bật

- **🤖 Đa chế độ & Đa Engine UCI:**
  - Chơi **Người vs Bot (`PvB`)**, **Bot vs Bot (`BvB`)**, hoặc **2 người chơi trên cùng máy**.
  - **Tự động cài đặt Stockfish:** Chỉ cần chạy `python chess_game.py`, chương trình sẽ tự động kiểm tra, tải và giải nén phiên bản Stockfish mới nhất từ GitHub nếu máy chưa có.
  - **Tự động nhận diện Engine ngoài:** Hỗ trợ tối ưu riêng cho **RubiChess** (NNUE & LimitNps) hoặc bấm **`+Browse .exe`** để nạp bất kỳ engine UCI nào (Komodo, Berserk, Lc0...).
- **🌐 Chơi 2 máy qua Internet (Peer-to-Peer):**
  - Tạo mã phòng 6 ký tự và gửi cho bạn bè nhập mã để kết nối trực tiếp 2 máy tính từ xa mà không cần mở cổng mạng (Port Forwarding).
- **📊 Game Report & Phân tích PGN chuẩn Chess.com:**
  - Chấm điểm trực tiếp từng nước đi và tổng kết cuối trận: tính **Accuracy (%)**, **Game Rating** và thống kê 10 cấp độ nước đi (`Book`, `!! Brilliancy`, `! Great`, `★ Best`, `✓✓ Excellent`, `✓ Good`, `?! Inaccuracy`, `? Mistake`, `✕ Missed`, `?? Blunder`).
  - Hỗ trợ **Dán PGN (`Ctrl + V`)** từ Chess.com / Lichess để chạy Game Report và tua lại từng nước đi (`←` / `→`).
- **📖 Từ điển 3.600+ Khai cuộc ECO (A00–E99):**
  - Tự động tra cứu theo thế cờ FEN, nhận diện chính xác cả khi người chơi đổi thứ tự nước đi (transposition).
- **🎯 Công cụ hỗ trợ chiến thuật & Lưu trữ:**
  - Kéo **chuột phải** để kẻ mũi tên phân tích trên bàn cờ (click **chuột trái** để xóa).
  - Xuất ảnh chụp bàn cờ sắc nét (**`.png`**) và xuất biên bản ván đấu chuẩn (**`.pgn`**).

---

## 🛠️ Yêu cầu thư viện bên ngoài (Dependencies)

Dự án sử dụng **2 thư viện bên ngoài** cần cài đặt qua `pip` (các thư viện còn lại như `tkinter`, `socket`, `threading`, `json`, `urllib` đều đã có sẵn trong Python chuẩn):

1. **`pygame-ce`** *(Pygame Community Edition)*: Vẽ giao diện đồ họa, hoạt ảnh quân cờ, đồng hồ và xử lý sự kiện chuột/bàn phím mượt mà.
2. **`python-chess`**: Xử lý toàn bộ luật cờ vua FIDE, sinh nước đi hợp lệ, đọc/ghi PGN và giao tiếp với các engine UCI.

---

## 🚀 Hướng dẫn cài đặt & Chạy game

### Bước 1: Tải mã nguồn về máy
```bash
git clone https://github.com<ten-tai-khoan-cua-ban>/<ten-repo>.git
cd <ten-repo>
```

### Bước 2: Cài đặt thư viện cần thiết
Chạy lệnh sau trong Terminal / Command Prompt:
```bash
pip install pygame-ce python-chess
```
*(Hoặc cài thông qua file `requirements.txt` có sẵn: `pip install -r requirements.txt`)*

### Bước 3: Khởi chạy trò chơi
```bash
python chess_game.py
```
> **Lưu ý:** Trong lần chạy đầu tiên, nếu thư mục `engines/` chưa có Stockfish, chương trình sẽ tự động tải về và cài đặt hoàn tất trong vài giây trước khi mở bàn cờ.

---

## ⌨️ Phím tắt tiện ích trong game

| Phím / Thao tác | Chức năng |
| :--- | :--- |
| **Chuột trái** | Chọn quân, đi quân, hoặc xóa các mũi tên đã vẽ |
| **Kéo chuột phải** | Kẻ mũi tên màu cam để tính toán nước đi |
| **`H`** | Bật mũi tên gợi ý nước đi tốt nhất từ Stockfish |
| **`Z`** | Đi lại nước trước đó (Undo) |
| **`R`** | Bắt đầu ván mới (Reset) |
| **`P`** | Chụp ảnh bàn cờ hiện tại và lưu thành file `.png` vào thư mục `exports/` |
| **`S`** | Lưu toàn bộ biên bản ván đấu thành file `.pgn` vào thư mục `exports/` |
| **`←` / `→`** | Tua lùi / tiến từng nước đi trong màn hình **Game Report** |
| **`Esc`** | Thoát khỏi màn hình **Game Report** |

---

## 📂 Cấu trúc dự án

```text
├── chess_game.py          # File khởi chạy chính, kết nối toàn bộ các module
├── setup_stockfish.py     # Tự động tải & giải nén Stockfish mới nhất từ GitHub
├── battle.py              # Quản lý chế độ đấu (PvB, BvB), thanh Elo & nạp đa engine
├── bot_move_rubichess.py  # Bộ điều hợp giao tiếp UCI tối ưu riêng cho RubiChess
├── reviewer.py            # Chấm điểm từng nước đi (Brilliancy, Great, Blunder...)
├── game_report.py         # Phân tích tổng kết cả trận (Accuracy, Rating) & tua lại ván
├── pgn_report.py          # Cửa sổ nhập/dán PGN (Ctrl+V) để phân tích nhanh
├── network.py             # Kết nối chơi 2 máy Peer-to-Peer qua mã phòng 6 ký tự
├── openings.py            # Tự động tải & nhận diện 3.600+ khai cuộc chuẩn ECO (FEN)
├── annotations.py         # Xử lý vẽ mũi tên chiến thuật bằng chuột phải
├── material.py            # Tính toán quân bị ăn & điểm chênh lệch chất
├── exporter.py            # Xuất ảnh PNG và biên bản PGN
├── ui_board.py            # Giao diện bàn cờ, đồng hồ và bảng điều khiển
├── requirements.txt       # Danh sách thư viện pip cần cài đặt
└── pieces/                # Thư mục chứa 12 hình ảnh quân cờ (wP.png, bK.png...)
```
