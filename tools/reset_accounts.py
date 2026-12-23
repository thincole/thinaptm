"""Đặt lại trạng thái tài khoản để bắt đầu lượt thử mới sạch. CHỈ chạy khi ThinAPTM đã TẮT.
    python tools/reset_accounts.py          # chỉ xem sẽ đổi gì
    python tools/reset_accounts.py --apply  # ghi thật (có sao lưu accounts.json trước)
Đặt lại: rate_gov (tốc độ về mặc định, xoá trần học được, số cờ = 0), status 'dead' -> 'ok' (cookie còn thì app tự
xác minh lại lúc khởi động). KHÔNG đụng: proxy, cookie, enabled, use_aimd, upload_threads, rate_fixed."""
import json, os, shutil, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ACC = os.path.join(HERE, "accounts.json")
RATE_START = 10
apply_ = "--apply" in sys.argv

PS = r"Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match 'thin_aptm\.py' } | ForEach-Object { $_.ProcessId }"
out = subprocess.run(["powershell", "-NoProfile", "-Command", PS], capture_output=True, text=True).stdout.split()
if out:
    print("ThinAPTM ĐANG CHẠY (PID %s) — tắt hẳn app rồi chạy lại, nếu không app sẽ ghi đè kết quả." % ", ".join(out))
    sys.exit(2)

accs = json.load(open(ACC, encoding="utf-8"))
for a in accs:
    em = a.get("email", "?")
    old_g, old_s = a.get("rate_gov"), a.get("status")
    new_g = {"limit": RATE_START, "ceiling": None, "last_unusual": 0.0, "unusual_count": 0} if old_g is not None else None
    new_s = "ok" if old_s == "dead" and a.get("cookie") else old_s
    print(f"{em[:26]:26} rate_gov {old_g} -> {new_g}\n{'':26} status {old_s} -> {new_s}")
    if apply_:
        if new_g is not None:
            a["rate_gov"] = new_g
        a["status"] = new_s
if apply_:
    shutil.copy2(ACC, os.path.join(HERE, "accounts.backup_%s.json" % time.strftime("%Y%m%d_%H%M%S")))
    json.dump(accs, open(ACC, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nĐÃ GHI (có sao lưu accounts.backup_*.json).")
else:
    print("\n(Chỉ xem — thêm --apply để ghi thật.)")
