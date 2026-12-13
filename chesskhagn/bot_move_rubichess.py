import chess
import subprocess
import glob
import os

class RubiChessAdapter:
    """
    Giao tiếp UCI trực tiếp qua subprocess với RubiChess (tương thích Python 3.15).
    Tự động tìm file .nnue đi kèm và dịch kết quả sang chess.Move.
    """
    def __init__(self, exe_path, elo=1500, threads=2, hash_mb=64):
        self.exe_path = os.path.abspath(exe_path)
        self.exe_dir = os.path.dirname(self.exe_path)
        self.elo = elo
        self.threads = threads
        self.hash_mb = hash_mb
        self.proc = None

        if os.path.exists(self.exe_path):
            self._start_process()

    def _find_nnue_file(self):
        """Tìm file .nnue nằm cùng thư mục với file exe của RubiChess."""
        nnue_files = glob.glob(os.path.join(self.exe_dir, "*.nnue"))
        return os.path.basename(nnue_files[0]) if nnue_files else None

    def _send(self, cmd):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(cmd + "\n")
                self.proc.stdin.flush()
            except Exception as e:
                print(f"[RubiChess Write Error]: {e}")

    def _read_until(self, keyword):
        if not self.proc:
            return []
        lines = []
        while self.proc.poll() is None:
            line = self.proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            lines.append(line)
            if line.startswith(keyword):
                break
        return lines

    def _start_process(self):
        self.quit()
        try:
            startupinfo = None
            if os.name == "nt":
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            # Đặt cwd=self.exe_dir để RubiChess tự tìm thấy file .nnue bên cạnh nó
            self.proc = subprocess.Popen(
                [self.exe_path],
                cwd=self.exe_dir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                startupinfo=startupinfo
            )

            self._send("uci")
            uci_lines = self._read_until("uciok")
            raw_uci = "\n".join(uci_lines)

            nnue_name = self._find_nnue_file()
            if "Use_NNUE" in raw_uci:
                if nnue_name:
                    self._send("setoption name Use_NNUE value true")
                    if "NNUENetpath" in raw_uci:
                        self._send(f"setoption name NNUENetpath value {nnue_name}")
                else:
                    # Tắt NNUE nếu người dùng chỉ chép file .exe mà quên file .nnue
                    self._send("setoption name Use_NNUE value false")

            self._send(f"setoption name Threads value {self.threads}")
            self._send(f"setoption name Hash value {self.hash_mb}")
            self.set_elo(self.elo)

            self._send("isready")
            self._read_until("readyok")
        except Exception as e:
            print(f"[RubiChess Start Error]: {e}")
            self.proc = None

    def set_elo(self, elo_val):
        self.elo = elo_val
        if not self.proc or self.proc.poll() is not None:
            return
        if elo_val >= 3200:
            self._send("setoption name LimitNps value 0")
        else:
            ratio = max(0.0, min(1.0, (elo_val - 1320) / (3200 - 1320)))
            nps = int(150 * (3300 ** ratio))
            self._send(f"setoption name LimitNps value {nps}")

    def get_best_move(self, board, think_time=0.35):
        if board.is_game_over():
            return None

        # Tự khởi động lại nếu tiến trình bị tắt đột ngột
        if not self.proc or self.proc.poll() is not None:
            self._start_process()
            if not self.proc:
                return None

        try:
            fen = board.fen()
            self._send(f"position fen {fen}")
            movetime_ms = max(50, int(think_time * 1000))
            self._send(f"go movetime {movetime_ms}")

            lines = self._read_until("bestmove")
            for line in reversed(lines):
                if line.startswith("bestmove"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1] != "(none)":
                        move = chess.Move.from_uci(parts[1])
                        if move in board.legal_moves:
                            return move
            return None
        except Exception as e:
            print(f"[RubiChess Play Error]: {e}")
            return None

    def quit(self):
        if self.proc:
            try:
                self._send("quit")
                self.proc.terminate()
            except Exception:
                pass
            self.proc = None
