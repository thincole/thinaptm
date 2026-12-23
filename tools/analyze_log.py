"""Đo hiệu quả theo từng tài khoản + từng khung giờ từ log.txt — dùng cho các lượt thử nghiệm
(IP, số luồng upload, tốc độ...). Chạy:
    python tools/analyze_log.py [phút mỗi khung, mặc định 30] [--from HH:MM] [--to HH:MM]
Ví dụ so sánh 1 lượt thử từ 10:00 đến 12:00:  python tools/analyze_log.py 30 --from 10:00 --to 12:00

Chỉ tính từ dòng log của phiên hiện tại (log.txt bị xoá trắng mỗi lần mở app)."""
import re, sys, os, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
args = sys.argv[1:]
def _opt(name):
    if name in args:
        i = args.index(name); v = args[i + 1]; del args[i:i + 2]; return v
    return None
T_FROM, T_TO = _opt("--from"), _opt("--to")
BUCKET = int(args[0]) if args else 30
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "log.txt")
TAGS = {"thuydung08081996": "thuydung", "thuydung0808": "thuydung",
        "vovantrung221219": "vovantrung", "vovantrung22": "vovantrung",
        "jesusitamicelizw": "jesusita", "jesusitamice": "jesusita"}
T = re.compile(r"^\[(\d\d):(\d\d):\d\d\]")
rows = collections.defaultdict(lambda: collections.Counter())
cur = None
first = None
for line in open(LOG, encoding="utf-8", errors="replace"):
    m = T.match(line)
    if not m:
        continue
    hh, mm = int(m.group(1)), int(m.group(2))
    slot = f"{hh:02d}:{(mm // BUCKET) * BUCKET:02d}"
    hm = f"{hh:02d}:{mm:02d}"
    if (T_FROM and hm < T_FROM) or (T_TO and hm >= T_TO):
        continue
    first = first or slot
    for k, v in TAGS.items():
        if f"[{k}]" in line:
            cur = v
    if "✅ Video:" in line and cur:
        rows[(slot, cur)]["video"] += 1
    mflag = re.search(r"(thuydung08081996|vovantrung221219|jesusitamicelizw\w*): Google gắn cờ", line)
    if mflag:
        rows[(slot, TAGS.get(mflag.group(1), mflag.group(1)))]["co"] += 1
    mup = re.search(r"\[(thuydung0808|vovantrung22|jesusitamice)\] Upload ảnh SP", line)
    if mup:
        rows[(slot, TAGS[mup.group(1)])]["upload"] += 1
    mth = re.search(r"\[(thuydung0808|vovantrung22|jesusitamice)\] Upload bị throttle", line)
    if mth:
        rows[(slot, TAGS[mth.group(1)])]["throttle"] += 1
    if "☕" in line:
        mb = re.search(r"☕ (thuydung08081996|vovantrung221219): .*nghỉ ngắn (\d+)p", line)
        if mb:
            rows[(slot, TAGS[mb.group(1)])]["nghi_ngan_phut"] += int(mb.group(2))
slots = sorted({s for s, _ in rows})
accs = sorted({a for _, a in rows})
print(f"Khung {BUCKET} phút | video / cờ / upload-lần / throttle / nghỉ-ngắn(phút)")
print("khung".ljust(7) + "".join(a.ljust(30) for a in accs))
tot = collections.defaultdict(collections.Counter)
for s in slots:
    cells = []
    for a in accs:
        c = rows[(s, a)]
        for k, v in c.items():
            tot[a][k] += v
        cells.append(f"{c['video']:>3} / {c['co']} / {c['upload']:>3} / {c['throttle']} / {c['nghi_ngan_phut']:>2}".ljust(30))
    print(s.ljust(7) + "".join(cells))
print("TỔNG".ljust(7) + "".join(
    f"{tot[a]['video']:>3} / {tot[a]['co']} / {tot[a]['upload']:>3} / {tot[a]['throttle']} / {tot[a]['nghi_ngan_phut']:>2}".ljust(30) for a in accs))
print("\nChỉ số so sánh giữa các lượt thử:")
for a in accs:
    t = tot[a]
    up = max(t["upload"], 1)
    print(f"  {a}: {t['video']} video | {t['co']} cờ | {t['co']*100/up:.1f} cờ/100 lần upload | {t['video']/max(t['co'],1):.0f} video/cờ")
