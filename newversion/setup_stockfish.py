import urllib.request
import zipfile
import tarfile
import platform
import shutil
import json
import os

_API_HOST = "https://api" + ".github.com"
_API_PATH = "/repos/official-stockfish/Stockfish/releases/latest"
GITHUB_API_URL = _API_HOST + _API_PATH

def ensure_stockfish_installed(base_dir):
    """Kiểm tra nếu chưa có Stockfish thì tự động tải bản mới nhất từ GitHub."""
    engines_dir = os.path.join(base_dir, "engines")
    os.makedirs(engines_dir, exist_ok=True)

    system = platform.system().lower()
    ext = ".exe" if system == "windows" else ""
    dest_exe = os.path.join(engines_dir, f"stockfish{ext}")

    # Kiểm tra xem đã có sẵn file stockfish ở thư mục gốc hoặc engines/ chưa
    if os.path.exists(dest_exe) or os.path.exists(os.path.join(base_dir, f"stockfish{ext}")):
        return dest_exe

    print(f"[Auto-Setup] Chưa tìm thấy Stockfish. Đang tự động tải bản mới nhất cho {platform.system()}...")

    try:
        req = urllib.request.Request(GITHUB_API_URL, headers={"User-Agent": "Python-Chess-App"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            release_data = json.loads(resp.read().decode("utf-8"))

        assets = release_data.get("assets", [])
        target_asset = None

        keywords = ["windows", "avx2"] if system == "windows" else (
                   ["macos", "apple-silicon"] if system == "darwin" else ["ubuntu", "avx2"])

        for asset in assets:
            name = asset["name"].lower()
            if all(k in name for k in keywords) and (name.endswith(".zip") or name.endswith(".tar")):
                target_asset = asset
                break

        if not target_asset:
            print("[Cảnh báo] Không tìm thấy gói tự động phù hợp.")
            return None

        dl_url = target_asset["browser_download_url"]
        archive_path = os.path.join(engines_dir, target_asset["name"])
        print(f"[Auto-Setup] Đang tải: {target_asset['name']} (vui lòng chờ vài giây)...")

        urllib.request.urlretrieve(dl_url, archive_path)
        extract_tmp = os.path.join(engines_dir, "_tmp_sf")
        os.makedirs(extract_tmp, exist_ok=True)

        if archive_path.endswith(".zip"):
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(extract_tmp)
        elif archive_path.endswith(".tar"):
            with tarfile.open(archive_path, "r") as tf:
                tf.extractall(extract_tmp)

        for root, _, files in os.walk(extract_tmp):
            for f in files:
                if "stockfish" in f.lower() and (f.endswith(".exe") if system == "windows" else "." not in f):
                    shutil.copy2(os.path.join(root, f), dest_exe)
                    if system != "windows":
                        os.chmod(dest_exe, 0o755)
                    print(f"[Auto-Setup] Cài đặt Stockfish thành công tại: {dest_exe}")
                    break

        os.remove(archive_path)
        shutil.rmtree(extract_tmp, ignore_errors=True)
        return dest_exe
    except Exception as e:
        print(f"[Auto-Setup] Không thể tải tự động (chạy chế độ 2 người): {e}")
        return None
