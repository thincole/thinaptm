import sys
import os
import time
import json
import random

try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

import flow_bridge as FB
import flow_batch as fb
import engine_ext as EXT
import shopeevideo as SV

def main():
    print("=== TEST VỚI TRÌNH DUYỆT SẠCH (KHÔNG STEALTH HOOKS) ===")
    with open("accounts.json", "r", encoding="utf-8") as f:
        accs = json.load(f)
    acc = next((a for a in accs if a.get("email") == "vovantrung22121974@gmail.com"), None)
    email = acc.get("email")
    cookie = acc.get("cookie")
    proxy_str = acc.get("proxy")
    
    print(f"Account: {email}")
    print(f"Proxy: {proxy_str}")
    
    FB.start()
    time.sleep(1)
    
    from DrissionPage import ChromiumOptions, ChromiumPage
    co = ChromiumOptions()
    
    # Dùng Chrome for Testing hoặc Chrome thường
    cft = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome_for_testing", "chrome-win64", "chrome.exe")
    if os.path.isfile(cft):
        co.set_browser_path(cft)
    
    profile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_profiles", str(email).replace("@", "_"))
    co.set_user_data_path(profile_dir)
    co.set_argument("--no-first-run")
    co.set_argument("--no-default-browser-check")
    co.set_argument("--disable-blink-features=AutomationControlled")
    co.set_local_port(random.randint(30000, 49999))
    
    # KHÔNG dùng --start-minimized (để window hiển thị bình thường, visible cho reCAPTCHA)
    
    ext_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extension")
    co.add_extension(ext_dir)
    
    # Proxy setup
    import re
    m = re.match(r"https?://(?:([^:]+):([^@]+)@)?([^:]+):(\d+)", proxy_str)
    proxy_creds = None
    if m:
        u, p, h, pt = m.group(1), m.group(2), m.group(3), m.group(4)
        co.set_argument("--proxy-server", f"http://{h}:{pt}")
        if u: proxy_creds = (u, p or "")
    else:
        parts = proxy_str.split(":")
        if len(parts) == 4:
            h, pt, u, p = parts
            co.set_argument("--proxy-server", f"http://{h}:{pt}")
            proxy_creds = (u, p)
            
    co.set_argument("--proxy-bypass-list", "127.0.0.1;localhost;<local>")
    
    print("Khởi động Chrome...")
    page = ChromiumPage(co)
    
    # Prime proxy auth nếu có
    if proxy_creds:
        import browser_stealth
        browser_stealth.prime_proxy_auth(page, proxy_creds[0], proxy_creds[1])
        print("Đã xác thực proxy auth.")
        
    # KHÔNG gọi apply_stealth! Để nguyên bản Javascript native của Chrome
    
    # Điều hướng tới flow.google.com
    target_url = f"https://flow.google.com/?_tam_email={email}"
    print(f"Điều hướng tới {target_url}...")
    page.get(target_url)
    
    # Chờ extension kết nối bridge
    print("Chờ extension kết nối...")
    connected = False
    for i in range(30):
        if FB.is_account_connected(email):
            connected = True
            print(f"✅ Extension đã kết nối sau {i+1}s!")
            break
        time.sleep(1)
        
    if not connected:
        print("❌ Extension không kết nối được!")
        page.quit()
        FB.stop()
        return
        
    time.sleep(3)
    print("Page Title:", page.title)
    print("Page URL:", page.url)
    
    # 1. Tạo project mới bằng RPC jHPbke
    print("\n--- 1. TẠO PROJECT MỚI ---")
    create_freq = fb.create_project_request("Aptm Clean Test")
    res_proj = FB.call(email, "batch_rpc", {"rpcid": fb.RPC_CREATE_PROJECT, "freq": create_freq}, timeout=30)
    payload = fb.first_payload(res_proj.get("data") or "", fb.RPC_CREATE_PROJECT)
    new_pid, ptitle = fb.read_created_project(payload)
    print(f"✅ Created project: {new_pid} ({ptitle})")
    
    # Điều hướng tab vào đúng project mới này!
    page.get(f"https://flow.google.com/project/{new_pid}?_tam_email={email}")
    time.sleep(4)
    print("Tab hiện tại sau khi vào project:", page.url)
    
    # 2. Upload ảnh vào project
    print("\n--- 2. UPLOAD ẢNH ---")
    demo_dir = r"C:\Users\thinc\OneDrive\Desktop\demo"
    img_path = os.path.join(demo_dir, "75664908.png")
    mid = EXT.upload_image_ext(email, new_pid, img_path, timeout=90)
    print(f"Media ID: {mid}")
    if not mid or mid in ("throttle", "vi phạm cs", "net_fail"):
        print("❌ Upload thất bại!")
        page.quit()
        FB.stop()
        return
        
    # Giãn cách 6s theo Rule 2
    print("Chờ 6s giãn cách...")
    time.sleep(6)
    
    # 3. Thử tạo ảnh bằng ogiZ0b
    print("\n--- 3. GỬI LỆNH TẠO ẢNH BẰNG ogiZ0b ---")
    img_freq = fb.image_request("A cute cat sitting on a table", new_pid)
    res_img = EXT._rpc(email, fb.RPC_GEN_IMAGE, img_freq, captcha_action="IMAGE_GENERATION", timeout=90)
    print("Submit ogiZ0b (Gen Image):", res_img)
    
    # 4. Tạo video Omni 10s với captchaAction = "VIDEO_GENERATION"
    print("\n--- 4. GỬI LỆNH TẠO VIDEO OMNI 10s (CAPTCHA = VIDEO_GENERATION) ---")
    res_v2 = EXT._rpc(email, fb.RPC_GEN_VIDEO, freq, captcha_action="VIDEO_GENERATION", timeout=90)
    print("Submit with VIDEO_GENERATION:", res_v2)
        
    print("\nĐang đóng trình duyệt...")
    try: page.quit()
    except: pass
    FB.stop()
    print("Xong!")

if __name__ == "__main__":
    main()
