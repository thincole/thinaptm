import sys
import os
import time
import json

try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

import recaptcha_farm as RF
import flow_bridge as FB

def main():
    print("=== TEST TẠO NỘI DUNG TRỰC TIẾP TRÊN GIAO DIỆN UI FLOW ===")
    with open("accounts.json", "r", encoding="utf-8") as f:
        accs = json.load(f)
    acc = next((a for a in accs if a.get("email") == "vovantrung22121974@gmail.com"), None)
    email = acc.get("email")
    cookie = acc.get("cookie")
    proxy_str = acc.get("proxy")
    project_id = acc.get("flow_project_id")
    
    FB.start()
    pool = RF.get_extension_pool()
    pool.set_proxy_resolver(lambda em: proxy_str)
    pool.start_account(email, cookie, project_id)
    page = pool._pages.get(email)
    time.sleep(4)
    
    print("Page URL:", page.url)
    print("Page Title:", page.title)
    
    # Tìm ô nhập prompt trên UI
    print("Đang tìm ô nhập prompt...")
    input_box = page.ele('tag:textarea') or page.ele('tag:input@@placeholder:Bạn muốn tạo những gì?') or page.ele('tag:input')
    if input_box:
        print("Đã tìm thấy ô input! Đang nhập prompt test...")
        input_box.input("A cute golden retriever puppy running on grass")
        time.sleep(2)
        
        # Tìm nút gửi (arrow_forward hoặc button)
        print("Đang tìm nút Gửi (arrow_forward)...")
        send_btn = page.ele('text:arrow_forward') or page.ele('tag:button@@aria-label:Tạo') or page.ele('tag:button@@aria-label:Generate')
        if send_btn:
            print("Đã tìm thấy nút gửi! Bấm nút...")
            send_btn.click()
            print("Đã bấm! Đang theo dõi thông báo và kết quả trong 15s...")
            
            for i in range(15):
                time.sleep(1)
                text = page.run_js("return document.body.innerText;")
                alerts = page.run_js("""
                    let alerts = Array.from(document.querySelectorAll('[role="alert"], [role="status"], .snack-bar, mat-snack-bar-container, toast')).map(e => e.innerText.trim()).filter(Boolean);
                    return alerts;
                """)
                if alerts:
                    print(f"[{i+1}s] Thông báo xuất hiện (Alert):", alerts)
                    
            print("\nNội dung trang sau 15s:")
            for line in page.run_js("return document.body.innerText;").splitlines():
                l = line.strip()
                if any(w in l.lower() for w in ['lỗi', 'error', 'unusual', 'bất thường', 'tín dụng', 'credit', 'đang tạo', 'generating', 'hoàn tất']):
                    print("  ->", l)
        else:
            print("Không tìm thấy nút gửi!")
    else:
        print("Không tìm thấy ô nhập prompt!")
        
    print("\nĐang đóng trình duyệt...")
    pool.stop_all()
    FB.stop()
    print("Xong!")

if __name__ == "__main__":
    main()
