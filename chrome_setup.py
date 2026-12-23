"""Tự tải 'Chrome for Testing' về chrome_for_testing/ nếu máy chưa có (thư mục này ~430MB nên
không nằm trong git). Bắt buộc dùng bản này để nạp extension unpacked ở chế độ Extension —
Chrome thường từ v136 chặn việc đó khi bị điều khiển qua CDP.

Chạy tay:  python chrome_setup.py
"""
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

CFT_VERSION = "153.0.8010.52"
CFT_URL = f"https://storage.googleapis.com/chrome-for-testing-public/{CFT_VERSION}/win64/chrome-win64.zip"

HERE = os.path.dirname(os.path.abspath(__file__))
CFT_DIR = os.path.join(HERE, "chrome_for_testing")
CFT_EXE = os.path.join(CFT_DIR, "chrome-win64", "chrome.exe")

_lock = threading.Lock()


def _safe_print(m):
    try:
        print(m, flush=True)
    except UnicodeEncodeError:
        print(str(m).encode("ascii", "replace").decode(), flush=True)


def is_installed():
    return os.path.isfile(CFT_EXE)


def ensure_chrome_for_testing(log=_safe_print):
    """Đảm bảo chrome_for_testing/chrome-win64/chrome.exe tồn tại; chưa có thì tải + giải nén.
    An toàn khi nhiều luồng cùng gọi (luồng sau chờ luồng đầu tải xong). Trả True nếu dùng được."""
    if is_installed():
        return True
    if not sys.platform.startswith("win"):
        log("[Chrome for Testing] Chỉ hỗ trợ tự tải cho Windows.")
        return False
    with _lock:
        if is_installed():
            return True
        tmp_zip = None
        tmp_dir = None
        try:
            log(f"[Chrome for Testing] Chưa có — đang tải bản {CFT_VERSION} (~160MB, chỉ lần đầu)...")
            fd, tmp_zip = tempfile.mkstemp(suffix=".zip", prefix="cft_")
            os.close(fd)
            last = [0.0]

            def _hook(blocks, bsize, total):
                now = time.time()
                if total > 0 and now - last[0] >= 5:
                    last[0] = now
                    log(f"[Chrome for Testing] Đã tải {min(100, blocks * bsize * 100 // total)}%...")

            urllib.request.urlretrieve(CFT_URL, tmp_zip, _hook)
            log("[Chrome for Testing] Tải xong, đang giải nén...")
            tmp_dir = tempfile.mkdtemp(prefix="cft_x_", dir=HERE)
            with zipfile.ZipFile(tmp_zip) as z:
                z.extractall(tmp_dir)
            if not os.path.isfile(os.path.join(tmp_dir, "chrome-win64", "chrome.exe")):
                raise RuntimeError("file zip không có chrome-win64/chrome.exe")
            if os.path.isdir(CFT_DIR):
                shutil.rmtree(CFT_DIR, ignore_errors=True)
            os.replace(tmp_dir, CFT_DIR)
            tmp_dir = None
            log("[Chrome for Testing] Đã cài xong.")
            return is_installed()
        except Exception as e:
            log(f"[Chrome for Testing] Tải/cài thất bại: {e}")
            return False
        finally:
            if tmp_zip and os.path.exists(tmp_zip):
                try:
                    os.remove(tmp_zip)
                except OSError:
                    pass
            if tmp_dir and os.path.isdir(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    ok = ensure_chrome_for_testing()
    sys.exit(0 if ok else 1)
