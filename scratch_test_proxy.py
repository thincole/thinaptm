import requests
import json

with open("settings.json", "r", encoding="utf-8") as f:
    s = json.load(f)

for p_raw in s.get("proxy_list", [])[:6]:
    parts = p_raw.strip().split(":")
    if len(parts) == 4:
        p_str = f"http://{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
    else:
        p_str = f"http://{parts[0]}:{parts[1]}"
    try:
        r = requests.get("https://api.ipify.org", proxies={"http": p_str, "https": p_str}, timeout=7)
        print(f"OK: {parts[0]}:{parts[1]} -> IP: {r.text}")
    except Exception as e:
        print(f"FAIL: {parts[0]}:{parts[1]} -> {e}")
