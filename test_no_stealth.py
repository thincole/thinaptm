import sys
import os
import time
import json
import random
import traceback
from DrissionPage import ChromiumOptions, ChromiumPage

try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

def log(msg):
    try:
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)
    except Exception:
        print(f"[{time.strftime('%H:%M:%S')}] {msg.encode('ascii', 'replace').decode()}", flush=True)

def main():
    log("🚀 TEST HOÀN TOÀN KHÔNG DÙNG STEALTH SCRIPT (CHROME NGUYÊN BẢN)...")
    
    with open("accounts.json", "r", encoding="utf-8") as f:
        accs = json.load(f)
    acc = next((a for a in accs if a.get("email") == "jesusitamicelizws33@gmail.com"), None)
    
    email = acc.get("email")
    cookie = acc.get("cookie")
    project_id = acc.get("flow_project_id")
    # Dùng proxy sạch
    proxy_str = "proxy10079.bproxy.id.vn:18270:emma720:mdq3mdu2ntm4"
    
    log(f"👤 Tài khoản: {email}")
    log(f"📁 Project ID: {project_id}")
    log(f"🌐 Proxy: {proxy_str}")
    
    import flow_batch as fb
    import flow_bridge as FB
    import engine_ext as EXT
    import shopeevideo as SV
    
    log("[1/5] Khởi động Flow Bridge WebSocket...")
    FB.start()
    time.sleep(1)
    
    # Cấu hình Chrome nguyên bản
    co = ChromiumOptions()
    cft = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome_for_testing", "chrome-win64", "chrome.exe")
    if os.path.isfile(cft):
        co.set_browser_path(cft)
        
    profile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_profiles", str(email).replace("@", "_"))
    co.set_user_data_path(profile_dir)
    co.set_argument("--no-first-run")
    co.set_argument("--no-default-browser-check")
    co.set_argument("--disable-blink-features=AutomationControlled")
    co.set_local_port(random.randint(30000, 49999))
    
    ext_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extension")
    co.add_extension(ext_dir)
    
    # Proxy
    parts = proxy_str.split(":")
    h, pt, u, p = parts
    co.set_argument("--proxy-server", f"http://{h}:{pt}")
    co.set_argument("--proxy-bypass-list", "127.0.0.1;localhost;<local>")
    
    log("[2/5] Mở trình duyệt Chrome nguyên bản (KHÔNG hook WebGL/Plugins)...")
    page = ChromiumPage(co)
    
    # Authenticate proxy
    import browser_stealth
    browser_stealth.prime_proxy_auth(page, u, p)
    
    # ĐIỀU HƯỚNG THẲNG VÀO PROJECT
    target_url = f"https://flow.google.com/project/{project_id}?_tam_email={email}"
    log(f"Điều hướng tới: {target_url}...")
    page.get(target_url)
    
    log("⏳ Chờ extension kết nối bridge...")
    connected = False
    for i in range(35):
        if FB.is_account_connected(email):
            connected = True
            log(f"✅ Extension đã kết nối sau {i+1}s!")
            break
        time.sleep(1)
        
    if not connected:
        log("❌ Extension không kết nối được!")
        page.quit()
        FB.stop()
        return False
        
    active_project = FB.get_project(email) or project_id
    
    # Kiểm tra fingerprint thực tế
    fp = page.run_js('''
        return {
            webdriver: navigator.webdriver,
            plugins: navigator.plugins.length,
            renderer: (() => {
                let c = document.createElement("canvas");
                let gl = c.getContext("webgl");
                let dbg = gl.getExtension("WEBGL_debug_renderer_info");
                return dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : "none";
            })()
        };
    ''')
    log(f"Fingerprint thực tế: {fp}")
    
    # Upload ảnh
    demo_dir = r"C:\Users\thinc\OneDrive\Desktop\demo"
    img_path = os.path.join(demo_dir, "75664908.png")
    log(f"[3/5] Upload ảnh: {img_path}...")
    mid = EXT.upload_image_ext(email, active_project, img_path, timeout=90)
    log(f"📦 Media ID: {mid}")
    if not mid or mid in ("vi phạm cs", "throttle", "forbidden", "net_fail"):
        log(f"❌ Upload thất bại: {mid}")
        page.quit()
        FB.stop()
        return False
        
    # Prompt & Submit
    product_name = "Áo thun nam polo cao cấp vải cá sấu"
    tvc_prompt, tvc_label = SV.build_tvc_prompt(product_name, lang="vi", review_style="Review tự nhiên")
    aspect = "VIDEO_ASPECT_RATIO_PORTRAIT"
    
    log("[4/5] Gửi lệnh tạo video Omni 10s (abra_i2v_10s)...")
    v_status, ops = EXT.submit_video_ext(email, active_project, tvc_prompt, 777888, aspect, "Omni 1.1 Flash (Credit, 10s)", ref_media_id=mid, timeout=90)
    log(f"📤 Kết quả submit eb1hJf: v_status={v_status}, ops={ops}")
    
    if v_status != "ok":
        log(f"⚠️ Thử tiếp MZZa6b (Ref)...")
        freq = fb.omni_reference_video_request(tvc_prompt, active_project, [mid], duration_s=10, resolution="720p", aspect=aspect)
        res = EXT._rpc(email, fb.RPC_GEN_VIDEO_REFERENCES, freq, captcha_action=fb.CAPTCHA_VIDEO, timeout=90)
        payload, err = EXT._payload_or_none(res, fb.RPC_GEN_VIDEO_REFERENCES)
        if not err and payload:
            op = fb.read_operation(payload)
            ops = [op.operation_id]
            v_status = "ok"
            log(f"🎉 MZZa6b thành công! Ops: {ops}")
        else:
            log(f"❌ MZZa6b lỗi: {err}")
            
    if v_status == "ok" and ops:
        op_id = ops[0]
        log(f"[5/5] Poll tiến trình video (op_id={op_id})...")
        poll_status, poll_result, credits = EXT.poll_video_ext(email, active_project, ops, max_attempts=60, interval=8.0)
        log(f"📊 Kết quả poll: status={poll_status}, media_id={poll_result}")
        if poll_status == "done" and poll_result:
            temp_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_render")
            os.makedirs(temp_dir, exist_ok=True)
            out_path = os.path.join(temp_dir, "test_omni_success.mp4")
            log(f"📥 Đang tải video về {out_path}...")
            sz = EXT.download_video_ext(poll_result, email, out_path, timeout=180)
            log(f"💾 Dung lượng: {sz} bytes ({sz // 1024} KB)")
            if sz > 10000 and os.path.exists(out_path):
                log("=" * 60)
                log(f"🎉 THÀNH CÔNG RỰC RỠ! ĐÃ TẠO VÀ TẢI ĐƯỢC 1 VIDEO VỀ MÁY!")
                log(f"🎬 Đường dẫn: {out_path}")
                log("=" * 60)
                page.quit()
                FB.stop()
                return True
                
    page.quit()
    FB.stop()
    return False

if __name__ == "__main__":
    main()
