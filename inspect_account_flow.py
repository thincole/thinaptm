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
    print("=== KIỂM TRA TRẠNG THÁI FLOW TRONG TRÌNH DUYỆT ===")
    with open("accounts.json", "r", encoding="utf-8") as f:
        accs = json.load(f)
        
    acc = next((a for a in accs if a.get("email") == "vovantrung22121974@gmail.com"), None)
    if not acc:
        print("Không tìm thấy account!")
        return
        
    email = acc.get("email")
    cookie = acc.get("cookie")
    project_id = acc.get("flow_project_id")
    proxy_str = acc.get("proxy")
    
    print(f"Account: {email}")
    print(f"Project ID in accounts.json: {project_id}")
    print(f"Proxy: {proxy_str}")
    
    FB.start()
    pool = RF.get_extension_pool(log_func=lambda m: print(f"[BrowserPool] {m}"))
    pool.set_proxy_resolver(lambda em: proxy_str)
    
    ok = pool.start_account(email, cookie, flow_project_id=project_id)
    print("start_account returned:", ok)
    
    page = pool._pages.get(email)
    if not page:
        print("Không lấy được page object!")
        return
        
    time.sleep(3)
    print("\n--- THÔNG TIN TRANG WEB HIỆN TẠI ---")
    current_url = page.url
    print("Current URL:", current_url)
    print("Page Title:", page.title)
    
    # Kiểm tra WIZ_global_data
    wiz_check = page.run_js("""
        const wiz = globalThis.WIZ_global_data || {};
        return {
            has_at: !!wiz.SNlM0e,
            at_sample: wiz.SNlM0e ? wiz.SNlM0e.substring(0, 10) + '...' : null,
            has_sid: !!wiz.FdrFJe,
            has_bl: !!wiz.cfb2h
        };
    """)
    print("WIZ data:", wiz_check)
    
    # Kiểm tra hijack bypass
    hijack_check = page.run_js("""
        const h = window.__fk_hijack;
        return {
            has_fk_hijack: !!h,
            has_pristine: typeof h?.pristine === 'function',
            trapped: h?.trapped,
            source: h?.source
        };
    """)
    print("Hijack bypass state:", hijack_check)
    
    # Kiểm tra grecaptcha.enterprise
    recaptcha_check = page.run_js("""
        const gc = window.grecaptcha;
        return {
            has_grecaptcha: !!gc,
            has_enterprise: !!gc?.enterprise,
            has_execute: typeof gc?.enterprise?.execute === 'function',
            execute_code: gc?.enterprise?.execute ? gc.enterprise.execute.toString().substring(0, 100) : null
        };
    """)
    print("reCAPTCHA state:", recaptcha_check)
    
    # Thử mint 1 token CAPTCHA qua solve_captcha của flow_bridge
    print("\n--- TEST MINT CAPTCHA QUA BRIDGE ---")
    res_cap = FB.call(email, "solve_captcha", {"captchaAction": "VIDEO_GENERATION"}, timeout=30)
    print("solve_captcha VIDEO_GENERATION result:", {
        "status": res_cap.get("status"),
        "has_token": bool(res_cap.get("result", {}).get("token")),
        "token_len": len(res_cap.get("result", {}).get("token", "")),
        "error": res_cap.get("result", {}).get("error"),
        "bypassPath": res_cap.get("result", {}).get("bypassPath")
    })
    
    # Thử gọi RPC tạo project mới hoặc kiểm tra project
    print("\n--- TEST RPC CREATE PROJECT (jHPbke) ---")
    import flow_batch as fb
    create_freq = fb.create_project_request("Test Project Aptm")
    res_proj = FB.call(email, "batch_rpc", {"rpcid": fb.RPC_CREATE_PROJECT, "freq": create_freq}, timeout=30)
    print("RPC Create Project response status:", res_proj.get("status"))
    print("RPC Create Project data preview:", str(res_proj.get("data"))[:300])
    
    payload = fb.first_payload(res_proj.get("data") or "", fb.RPC_CREATE_PROJECT)
    new_pid, ptitle = fb.read_created_project(payload)
    print(f"✅ Created project: {new_pid} ({ptitle})")
    
    # Upload ảnh vào new_pid
    print("\n--- TEST UPLOAD IMAGE VÀO NEW PROJECT ---")
    import engine_ext as EXT
    demo_dir = r"C:\Users\thinc\OneDrive\Desktop\demo"
    img_path = os.path.join(demo_dir, "75664908.png")
    mid = EXT.upload_image_ext(email, new_pid, img_path, timeout=90)
    print(f"Media ID: {mid}")
    
    # Chờ 5s theo rate limit
    print("Chờ 5s...")
    time.sleep(5)
    
    # Submit video Veo 3.1 Miễn phí vào new_pid
    print("\n--- TEST SUBMIT VIDEO VEO 3.1 MIỄN PHÍ VÀO NEW PROJECT ---")
    import random
    import shopeevideo as SV
    tvc_prompt, _ = SV.build_tvc_prompt("Áo thun nam polo", lang="vi", review_style="Review tự nhiên")
    seed = random.randint(100000, 999999)
    v_status, ops = EXT.submit_video_ext(email, new_pid, tvc_prompt, seed, "VIDEO_ASPECT_RATIO_PORTRAIT", "veo_3_1_i2v_lite_low_priority", ref_media_id=mid, timeout=90)
    print(f"Submit result: v_status={v_status}, ops={ops}")
    
    # Dọn dẹp
    print("\nĐang đóng trình duyệt...")
    pool.stop_all()
    FB.stop()
    print("Hoàn tất!")

if __name__ == "__main__":
    main()
