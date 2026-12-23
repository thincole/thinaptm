"""
Script test tạo 1 video Omni 10s bằng Extension mode với tài khoản hiện có trong ThinAPTM.
"""
import sys
import os
import time
import json
import random
import traceback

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
    log("🚀 Bắt đầu quá trình test tạo 1 video Omni 10s...")
    
    # 1. Đọc tài khoản
    accs_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "accounts.json")
    if not os.path.exists(accs_file):
        log(f"❌ Không tìm thấy file {accs_file}")
        return False
        
    with open(accs_file, "r", encoding="utf-8") as f:
        accs = json.load(f)
        
    # Chọn tài khoản vovantrung22121974@gmail.com (hoặc tài khoản enabled bất kỳ)
    acc = next((a for a in accs if a.get("email") == "vovantrung22121974@gmail.com" and a.get("enabled")), None)
    if not acc:
        acc = next((a for a in accs if a.get("enabled") and a.get("cookie")), None)
        
    if not acc:
        log("❌ Không tìm thấy tài khoản nào đang bật (enabled=True) trong accounts.json")
        return False
        
    email = acc.get("email")
    cookie = acc.get("cookie")
    project_id = acc.get("flow_project_id")
    proxy_str = acc.get("proxy")
    
    log(f"👤 Tài khoản test: {email}")
    log(f"📁 Flow Project ID: {project_id}")
    log(f"🌐 Proxy: {proxy_str}")
    
    # 2. Khởi động bridge WebSocket
    import flow_bridge as FB
    import recaptcha_farm as RF
    import engine_ext as EXT
    import engine as E
    import shopeevideo as SV
    
    log("[Bước 1/6] Khởi động Flow Bridge WebSocket server...")
    FB.start()
    time.sleep(1)
    
    pool = None
    try:
        log("[Bước 2/6] Mở trình duyệt Chrome cho tài khoản và nạp Extension...")
        pool = RF.get_extension_pool(log_func=lambda m: log(f"[BrowserPool] {m}"))
        pool.set_proxy_resolver(lambda em: proxy_str)
        
        ok = pool.start_account(email, cookie, flow_project_id=project_id)
        if not ok:
            log("❌ Không khởi động được trình duyệt cho tài khoản!")
            return False
            
        log("⏳ Đang chờ Extension kết nối tới WebSocket bridge (tối đa 40s)...")
        connected = False
        for i in range(40):
            if FB.is_account_connected(email):
                connected = True
                log(f"✅ Extension đã kết nối thành công sau {i+1} giây!")
                break
            time.sleep(1)
            
        if not connected:
            log("❌ Extension không kết nối được tới bridge trong thời gian chờ!")
            return False
            
        active_project = FB.get_project(email) or project_id
        log(f"📌 Project hoạt động: {active_project}")
        
        # 3. Chuẩn bị ảnh sản phẩm
        demo_dir = r"C:\Users\thinc\OneDrive\Desktop\demo"
        img_path = os.path.join(demo_dir, "75664908.png")
        if not os.path.exists(img_path):
            files = [os.path.join(demo_dir, f) for f in os.listdir(demo_dir) if f.lower().endswith(('.png', '.jpg', '.webp'))]
            if files:
                img_path = files[0]
            else:
                log("❌ Không tìm thấy ảnh sản phẩm demo nào để test!")
                return False
                
        log(f"[Bước 3/6] Upload ảnh sản phẩm: {img_path}...")
        mid = EXT.upload_image_ext(email, active_project, img_path, timeout=90)
        log(f"📦 Media ID trả về: {mid}")
        
        if not mid or mid in ("vi phạm cs", "throttle", "forbidden", "net_fail"):
            log(f"❌ Upload ảnh thất bại: {mid}")
            return False
            
        # 4. Sinh prompt TVC 10s
        product_name = "Áo thun nam polo cao cấp vải cá sấu"
        tvc_prompt, tvc_label = SV.build_tvc_prompt(product_name, lang="vi", review_style="Review tự nhiên")
        log(f"[Bước 4/6] Prompt TVC 10s ({tvc_label}):\n    {tvc_prompt[:140]}...")
        
        # 5. Xác định model wire key
        model_name = "Omni 1.1 Flash (Credit, 10s)"
        model_key = E.get_model_key(model_name)
        log(f"🤖 Model lựa chọn: '{model_name}' ➔ Wire key: '{model_key}'")
        
        # 6. Submit video
        seed = random.randint(100000, 999999)
        aspect = "VIDEO_ASPECT_RATIO_PORTRAIT"
        log(f"[Bước 5/6] Gửi lệnh tạo video qua Extension (seed={seed}, aspect={aspect})...")
        v_status, ops = EXT.submit_video_ext(email, active_project, tvc_prompt, seed, aspect, model_key, ref_media_id=mid, timeout=90)
        log(f"📤 Kết quả submit: v_status={v_status}, ops={ops}")
        
        if v_status != "ok" or not ops:
            log(f"❌ Submit video thất bại: {v_status}")
            return False
            
        op_id = ops[0]
        log(f"[Bước 6/6] Đang poll tiến trình video (operation_id={op_id})...")
        poll_status, poll_result, credits = EXT.poll_video_ext(email, active_project, ops, max_attempts=60, interval=8.0)
        log(f"📊 Kết quả poll: status={poll_status}, media_id={poll_result}")
        
        if poll_status == "done" and poll_result:
            temp_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_render")
            os.makedirs(temp_dir, exist_ok=True)
            out_path = os.path.join(temp_dir, "test_omni_10s_result.mp4")
            
            log(f"📥 Đang tải video hoàn thiện về {out_path}...")
            sz = EXT.download_video_ext(poll_result, email, out_path, timeout=180)
            log(f"💾 Dung lượng video tải về: {sz} bytes ({sz // 1024} KB)")
            
            if sz > 10000 and os.path.exists(out_path):
                log("=" * 60)
                log(f"🎉 THÀNH CÔNG RỰC RỠ! Video Omni 10s đã tạo xong!")
                log(f"🎬 Đường dẫn file: {out_path}")
                log("=" * 60)
                return True
            else:
                log(f"⚠️ Video tải về không thành công hoặc dung lượng quá nhỏ ({sz} bytes).")
                return False
        else:
            log(f"❌ Quá trình tạo video thất bại: {poll_result}")
            return False
            
    except Exception as e:
        log(f"❌ Lỗi ngoại lệ trong quá trình test: {e}")
        traceback.print_exc()
        return False
    finally:
        log("🧹 Đang dọn dẹp và đóng tài nguyên...")
        try:
            if pool:
                pool.stop_all()
        except Exception:
            pass
        try:
            FB.stop()
        except Exception:
            pass
        log("✅ Hoàn tất dọn dẹp.")

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
