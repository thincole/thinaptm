# TÀI LIỆU TOÀN DIỆN HỆ THỐNG AUTOSEEDVIS (VEO 3.1)
**Hệ thống Tự động hóa Toàn diện Sản xuất Video Shopee Affiliate bằng Trí tuệ Nhân tạo**

---

## 1. TỔNG QUAN KIẾN TRÚC HỆ THỐNG

### 1.1 Mục tiêu & Phạm vi
`AutoSeedvis` là phần mềm chuyên nghiệp chạy trên Windows nhằm tự động hóa quy trình sản xuất video ngắn (TikTok, Reels, Shopee Video) từ hình ảnh sản phẩm thực tế kết hợp cùng mô hình trí tuệ nhân tạo **Google Veo 3.1** (thông qua Seedvis API).

Hệ thống hoạt động theo tôn chỉ:
1. **Thuần Image-to-Video (100% loại bỏ Text-to-Video)**: Chỉ tạo video khi có hình ảnh sản phẩm đầu vào rõ ràng, đảm bảo video sinh ra giữ nguyên vẹn kiểu dáng, mẫu mã, màu sắc sản phẩm thực.
2. **Cơ chế Ghép Nối Dữ liệu Linh Hoạt**: Hỗ trợ nạp link Shopee, import trực tiếp thư mục ảnh và file danh sách tên sản phẩm `.txt`, tự động ghép cặp thông minh.
3. **AI Prompt Engine & TVC Template**: Tích hợp các mẫu kịch bản quảng cáo TVC 8s độc quyền, kịch bản UGC/POV thực tế, khóa giải phẫu bàn tay chống dị tật.
4. **Hậu kỳ Video Tự Động**: Xóa logo watermark và ghép ảnh outro kéo dài 12s bằng FFmpeg chuyên nghiệp (hiệu ứng Zoom In Ken Burns mượt mà).
5. **Vận hành Độc lập & Đóng gói EXE**: Không cần cài đặt môi trường Python phức tạp, chạy trực tiếp file thực thi đơn lẻ `.exe`.

```mermaid
flowchart TD
    subgraph INPUT ["ĐẦU VÀO DỮ LIỆU"]
        A1["Link Shopee (.txt / UI)"]
        A2["Thư mục ảnh sản phẩm"]
        A3["File TXT Tên sản phẩm"]
    end

    subgraph PREP ["XỬ LÝ DỮ LIỆU & GHÉP CẶP"]
        B1["Cào dữ liệu & Tải ảnh gốc (shopee_scraper.py)"]
        B2["Ghép ảnh + tên SP thông minh (_sp_resolve_img)"]
        B3["Kiểm tra bắt buộc: Phải có ảnh hợp lệ"]
    end

    subgraph AI ["AI PROMPT ENGINE & KHÓA GIẢI PHẪU"]
        C1["TVC Template (build_tvc_prompt)"]
        C2["Gemini Vision / Groq Multimodal"]
        C3["Prompt mẫu từ TXT (Round-Robin)"]
        C4["Khóa giải phẫu: Chống 3 tay, tay ma, thừa ngón"]
    end

    subgraph SEEDVIS ["TẠO VIDEO VEO 3.1"]
        D1["Payload: mode = 'image-to-video' + b64_img"]
        D2["Polling tiến trình qua endpoint thời gian thực"]
        D3["Tải video hoàn chỉnh (curl_cffi chống 403)"]
    end

    subgraph POST ["HẬU KỲ & XUẤT BẢN"]
        E1["Khử Watermark Logo (watermark_remover.py)"]
        E2["Ghép Outro Ảnh 12s (FFmpeg Ken Burns Zoom In)"]
        E3["Lưu video theo ItemID / 20 ký tự / Tên SP"]
    end

    A1 --> B1 --> B3
    A2 & A3 --> B2 --> B3
    B3 --> C1 & C2 & C3
    C1 & C2 & C3 --> C4
    C4 --> D1 --> D2 --> D3
    D3 --> E1 --> E2 --> E3
```

---

### 1.2 Cấu trúc Thư mục Codebase
```
E:\AutoSeedvis\
├── app.py                  # Giao diện chính (CustomTkinter), luồng worker điều phối đa luồng
├── shopee_scraper.py       # Module cào dữ liệu Shopee, bypass DataDome WAF qua curl_cffi
├── shopee_ai.py            # AI Prompt Engine (Gemini Vision / Groq) + Khóa giải phẫu bàn tay
├── shopeevideo.py          # Thư viện TVC Template, Video Prompts, ffmpeg helpers
├── watermark_remover.py    # Xử lý khử logo/watermark video Veo 3.1
├── engine.py               # Định nghĩa thông số kỹ thuật model và tỉ lệ video
├── prompt_templates.py     # Template prompt mở rộng cho đa dạng ngành hàng
├── config.json             # Cấu hình hiệu ứng ghép ảnh outro 12s (zoom, thời lượng, preset)
├── settings.json           # Cấu hình lưu trữ phiên làm việc (API keys, tùy chọn UI)
├── autoseedvis.spec        # File chỉ thị đóng gói PyInstaller tạo file .exe
├── logo.ico / logo.png     # Biểu tượng phần mềm
├── ffmpeg.exe / ffprobe.exe# Bộ công cụ xử lý âm thanh/hình ảnh nhị phân
├── temp_render/            # Thư mục đệm ảnh, video tạm (tự dọn dẹp khi đóng app)
└── log.txt                 # Nhật ký phiên làm việc (tự động xóa trắng khi khởi động)
```

---

## 2. CHẾ ĐỘ THUẦN IMAGE-TO-VIDEO (BỎ 100% TEXT-TO-VIDEO)

### 2.1 Lý do Loại bỏ Text-to-Video
- Khi chạy Text-to-Video, AI Veo 3.1 tự tưởng tượng ra sản phẩm dựa theo tên gọi. Điều này dẫn đến tình trạng video quảng cáo một chiếc điện thoại, áo quần hay mỹ phẩm có kiểu dáng, logo và chất liệu **hoàn toàn khác** với sản phẩm thực tế đang bán trên Shopee.
- Người dùng không thể sử dụng video "tưởng tượng" này để làm tiếp thị liên kết (Affiliate) vì vi phạm chính sách hiển thị sai sản phẩm.
- Do đó, hệ thống đã loại bỏ hoàn toàn mã nguồn gửi payload `text-to-video`.

### 2.2 Quy trình Kiểm tra Ảnh Chặt chẽ
1. **Kiểm tra trước khi bắt đầu (`_shopee_start`)**:
   - Hệ thống quét toàn bộ danh sách sản phẩm.
   - Nếu có sản phẩm nào chưa có ảnh hoặc file ảnh không tồn tại trên ổ đĩa, hệ thống sẽ tự động hiển thị hộp thoại chọn thư mục ảnh để người dùng chỉ định.
   - Nếu sau khi chọn vẫn còn sản phẩm thiếu ảnh, hệ thống hiển thị cảnh báo rõ ràng và **dừng ngay lập tức**, không gửi yêu cầu API.
2. **Kiểm tra trong luồng xử lý (`_seed_worker_loop`)**:
   - Trước khi gọi Gemini hay tạo prompt, worker kiểm tra `final_img`:
     ```python
     final_img = prod.get("img", img)
     has_img = bool(final_img and os.path.isfile(final_img))
     if not has_img:
         self._sp_log_msg(f"❌ Không tìm thấy ảnh cho SP '{name}'. Bỏ qua vì phần mềm chỉ chạy Image-to-Video!")
         self._update_line_status(line_idx, False, "Thiếu ảnh SP")
         return False
     ```
3. **Payload Gửi Sang Seedvis**:
   - Luôn luôn gửi với `mode: "image-to-video"` và kèm dữ liệu ảnh mã hóa Base64:
     ```python
     with open(final_img, "rb") as f:
         b64_img = base64.b64encode(f.read()).decode("utf-8")
     img_fname = os.path.basename(final_img) or "image.jpg"
     payload = {
         "model": "Veo-3.1",
         "prompt": ai_prompt,
         "mode": "image-to-video",
         "image": {"data": b64_img, "file_name": img_fname},
         "aspect_ratio": seed_aspect,
         "duration": dur_str,
         "count": 1,
         "upscale_video": "none"
     }
     ```

---

## 3. CƠ CHẾ IMPORT THƯ MỤC ẢNH & IMPORT TÊN SP (TXT)

Hệ thống cung cấp giải pháp xử lý hàng loạt cực kỳ mạnh mẽ, tối ưu cho danh sách từ vài sản phẩm đến 20.000+ sản phẩm.

### 3.1 Định Dạng Dữ Liệu Trong Hàng Đợi
Mỗi dòng trong ô nhập liệu sản phẩm tuân theo format:
```
ten_anh.jpg | Tên Sản Phẩm Cần Tạo Video
```
Ví dụ:
```
sp1.jpg | Bàn phím cơ không dây AKKO 3068B Multi-modes
sp2.png | Chuột gaming không dây Logitech G304 Lightspeed
C:\Images\sp3.jpg | Tai nghe chống ồn Sony WH-1000XM5
```
*(Hệ thống cũng tự động nhận diện nếu người dùng đảo vị trí: `Tên Sản Phẩm | ten_anh.jpg`)*.

### 3.2 Quy Trình Import Linh Hoạt 2 Chiều
Người dùng có thể thực hiện theo 1 trong 2 cách:

#### Cách 1: Nạp Thư Mục Ảnh trước → Nạp File TXT Tên SP sau
1. Bấm **`📂 Import thư mục ảnh`**: Chọn thư mục chứa toàn bộ ảnh sản phẩm (`.jpg`, `.jpeg`, `.png`, `.webp`). Hệ thống nạp danh sách file ảnh vào ô Textbox (tên tạm là tên file ảnh).
2. Bấm **`📄 Import tên SP (TXT)`**: Chọn file `.txt` chứa danh sách tên sản phẩm (mỗi dòng 1 tên). Hệ thống tự động ghép từng dòng tên sản phẩm với từng file ảnh tương ứng theo thứ tự.

#### Cách 2: Nạp File TXT Tên SP trước → Nạp Thư Mục Ảnh sau
1. Bấm **`📄 Import tên SP (TXT)`**: Nếu ô nhập liệu chưa có ảnh, phần mềm sẽ lập tức mở hộp thoại: *"Chọn thư mục ảnh sản phẩm để ghép với danh sách tên"*. Sau khi chọn, hệ thống tự động ghép file ảnh với từng dòng tên SP.
2. Hoặc nếu người dùng bấm Cancel, danh sách tên SP vẫn được nạp. Sau đó người dùng bấm **`📂 Import thư mục ảnh`**, hệ thống sẽ tự động ghép các file ảnh mới chọn vào danh sách tên SP đang có sẵn trên màn hình mà không làm mất tên sản phẩm.

### 3.3 Thuật Toán Tìm Ảnh Thông Minh (`_sp_resolve_img`)
Hàm phân giải đường dẫn ảnh hoạt động qua nhiều lớp kiểm tra liên tục:
1. **Kiểm tra URL**: Nếu là link web/Shopee (`http://`, `https://`), giữ nguyên để tải khi tới lượt.
2. **Kiểm tra Đường dẫn Tuyệt đối**: Nếu đường dẫn đầy đủ và file có trên ổ cứng (`os.path.isabs` & `os.path.isfile`), trả về ngay.
3. **Kiểm tra Tên file Tương đối trong Thư mục Ảnh đã lưu (`shopee_img_folder`)**:
   - Thử nối trực tiếp: `os.path.join(img_folder, img_path)`.
   - Tìm kiếm không phân biệt hoa thường: `sp1.jpg` khớp với `SP1.JPG`.
   - Tìm kiếm theo tên gốc không đuôi mở rộng (Stem Match): Nếu người dùng gõ `sp1`, hệ thống tự khớp với `sp1.jpg` hoặc `sp1.png` có trong thư mục.
4. **Bảo vệ File Ảnh Gốc**: Khi kích hoạt tùy chọn `🗑 Xóa ảnh khi tạo xong`, hệ thống **chỉ xóa** ảnh tạm cào từ Shopee hoặc ảnh qua bộ lọc rửa ảnh `clean_` trong thư mục `temp_render`. **Tuyệt đối không xóa** ảnh gốc nằm trong thư mục cá nhân của người dùng.

---

## 4. AI PROMPT ENGINE & TVC TEMPLATE

### 4.1 "📺 TVC Template" (Kịch Bản Quảng Cáo Đỉnh Cao)
Kế thừa từ hệ thống `ThinAptm`, hàm `SV.build_tvc_prompt` tạo ra prompt 8s cô đọng, dứt khoát, mang đậm chất thương mại điện tử chuyên nghiệp:
- **Cấu trúc Prompt TVC**:
  - `Action & Movement`: Trình diễn các góc cạnh của sản phẩm, tương tác thực tế (cầm nắm, kiểm tra chi tiết, mở hộp, test công năng).
  - `Lighting & Setting`: Ánh sáng studio cao cấp, phông nền sạch sẽ làm nổi bật vẻ đẹp sản phẩm.
  - `Anatomy Directives`: Hướng dẫn chi tiết vị trí cánh tay, bàn tay người mẫu hoặc góc nhìn POV.

### 4.2 Quy Tắc Khóa Tự Động: Độ Dài 8s + Ghép Ảnh 12s
- Khi người dùng cấu hình: **Độ dài = 8s** đồng thời tích chọn **🎞 Ghép ảnh (12s)**:
  - Menu `AI Prompt` trên giao diện sẽ tự động chuyển và khóa cố định về duy nhất lựa chọn **`"📺 TVC Template"`**.
  - Đảm bảo video thành phẩm đạt chuẩn kịch bản TVC 8s rồi nối tiếp outro 3.5s thành video 12s hoàn chỉnh.
- Khi người dùng đổi sang độ dài khác (16s, 24s) hoặc bỏ chọn `Ghép ảnh (12s)`, menu `AI Prompt` tự động mở khóa trở lại danh sách đầy đủ: `Gemini`, `Groq`, `Prompt A + B`, `Prompt mẫu từ txt`, `📺 TVC Template`.

### 4.3 Khóa Giải Phẫu Bàn Tay Chống Dị Tật (Anatomy Lock)
Veo 3.1 thường gặp lỗi sinh ra 3 tay hoặc tay ma lơ lửng nếu ảnh gốc đã có sẵn tay cầm sản phẩm. Hệ thống áp dụng bộ quy tắc nghiêm ngặt:
1. **Chế độ POV (Góc nhìn thứ nhất)**: Tiếp tục góc quay nhìn từ trên xuống mặt bàn, loại bỏ hoàn toàn đầu và thân người dẫn phía sau.
2. **Chế độ Không Mẫu (`no_model=True`)**: Tự động chuyển sang góc quay Showcase thương mại 360 độ hoặc POV bàn tay kiểm tra công năng.
3. **Negative Prompt Chuyên Sâu**:
   ```
   NEGATIVE DIRECTIVES: extra limbs, extra hands, extra arms, third arm, disembodied hand,
   floating limbs, phantom hands, reaching hands from off-screen, six fingers, four fingers,
   mutated fingers, fused digits, deformed hands, broken wrists, detached limbs, unnatural joints.
   ```

---

## 5. HẬU KỲ GHÉP ẢNH OUTRO 12S BẰNG FFMPEG

### 5.1 Nguyên Nhân Gây Lỗi 0 KB Trước Đây
Trước đây, lệnh ghép nối FFmpeg ép cứng ảnh outro về độ phân giải `1080x1920`. Trong khi đó, video tải về từ Veo 3.1 có độ phân giải thực tế là `720x1280` (tỉ lệ 9:16). Bộ lọc `concat` của FFmpeg bắt buộc tất cả các đoạn video thành phần phải có cùng chiều rộng, chiều cao, SAR và FPS. Do lệch tham số, FFmpeg báo lỗi `Input link in0:v0 parameters do not match output link` và thoát ngay lập tức, để lại file đầu ra rỗng 0 bytes.

### 5.2 Thuật Toán Ghép Nối Outro 12s Chuẩn Xác Hiện Tại
Module `_run_ghep_anh_12s` trong [`app.py`](file:///e:/AutoSeedvis/app.py) đã được nâng cấp hoàn chỉnh:
1. **Trích xuất thông số video gốc bằng `ffprobe`**:
   - Lấy chính xác `width`, `height` và `duration` của clip Veo 3.1 (thường là 720x1280, 8.0s).
2. **Khớp nối tham số video đồng nhất**:
   - Đoạn video gốc: Chuẩn hóa `scale=W:H`, `setsar=1`, `fps=30`, `pix_fmt yuv420p`.
   - Đoạn outro ảnh (3.5s - 4.0s): Scale và Crop khớp chính xác `W:H`, `setsar=1`, `fps=30`, `pix_fmt yuv420p`.
3. **Hiệu Ứng Ken Burns Zoom In Mượt Mà**:
   - Sử dụng filter `zoompan`:
     ```
     zoompan=z='min(zoom+0.0015,1.2)':d=105:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=WxH:fps=30
     ```
4. **Xử Lý Âm Thanh An Toàn**:
   - Nếu video gốc có tiếng: Giữ nguyên âm thanh đoạn đầu, đoạn outro ghép nguồn âm thanh tĩnh (`anullsrc=channel_layout=stereo:sample_rate=44100`).
   - Nếu video gốc không có tiếng: Tự động ghép luồng hình ảnh trơn tru không gây lỗi stream.
5. **Kiểm Tra An Toàn & Dọn Dẹp File Rác**:
   - File kết quả tạm được ghi vào `temp_render/`. Chỉ khi file tồn tại và dung lượng `> 1000 bytes` mới thay thế video gốc.
   - Tự động xóa sạch các file rỗng `merged12s_*.mp4` 0 KB cũ nếu còn sót lại.

---

## 6. HÀNH VI ĐÓNG ỨNG DỤNG [X] MỚI

Theo yêu cầu người dùng, tính năng thu nhỏ xuống khay hệ thống (System Tray / Taskbar) đã được **loại bỏ hoàn toàn**:
- Gỡ bỏ thư viện `pystray`.
- Khi người dùng bấm nút **Close [X]** ở góc cửa sổ:
  1. Đặt cờ dừng toàn bộ các luồng worker đang chạy (`self._shopee_stop_flag = True`).
  2. Tự động lưu lại toàn bộ cấu hình cài đặt và danh sách sản phẩm vào [`settings.json`](file:///e:/AutoSeedvis/settings.json).
  3. Dọn dẹp sạch sẽ các file tạm trong thư mục `temp_render/`.
  4. Hủy giao diện (`self.destroy()`) và thoát hoàn toàn tiến trình (`sys.exit(0)`).

---

## 7. CẤU HÌNH HỆ THỐNG & FILE SETTINGS

### 7.1 Bảng Tham Số Cấu Hình `settings.json`

| Khóa Cấu Hình | Kiểu Dữ Liệu | Mặc Định | Mô Tả Chức Năng |
| :--- | :--- | :--- | :--- |
| `seedvis_api_key` | string | `""` | Khóa API Seedvis cá nhân |
| `seedvis_threads` | int | `3` | Số luồng tạo video đồng thời (mặc định 3 luồng) |
| `gemini_keys` | list[str] | `[]` | Danh sách API key Google Gemini để sinh prompt |
| `groq_keys` | list[str] | `[]` | Danh sách API key Groq Llama 3 |
| `shopee_aspect` | string | `"Dọc 9:16 (TikTok)"` | Tỉ lệ khung hình video xuất ra |
| `shopee_duration` | string | `"8s"` | Độ dài clip sinh từ Veo 3.1 (`8s`, `16s`, `24s`) |
| `shopee_lang` | string | `"Tiếng Việt"` | Ngôn ngữ đọc thoại và kịch bản video |
| `shopee_scene` | string | `"🎲 Random"` | Bối cảnh quay (kho hàng, siêu thị, studio, phòng khách...) |
| `shopee_review_style`| string | `"🎲 Random"` | Kiểu review (POV, UGC, Unboxing, Ngồi review...) |
| `shopee_ai_prompt` | string | `"📺 TVC Template"` | Công cụ tạo prompt AI |
| `shopee_no_model` | bool | `true` | Bật chế độ không dùng người mẫu ảo |
| `shopee_remove_wm` | bool | `true` | Tự động xóa logo Seedvis ở video thành phẩm |
| `shopee_ghep_anh` | bool | `true` | Tự động ghép outro ảnh thành video 12s |
| `shopee_use_laundering`| bool | `false` | Rửa ảnh (re-encode) để vượt lỗi rate-limit |
| `shopee_del_img` | bool | `true` | Xóa ảnh tạm sau khi tạo xong video |
| `shopee_naming` | string | `"ItemID (mặc định)"`| Quy tắc đặt tên file (`ItemID`, `20 ký tự`, `Tên đầy đủ`) |
| `shopee_img_folder` | string | `""` | Đường dẫn thư mục ảnh sản phẩm lưu lần gần nhất |
| `shopee_out_dir` | string | `""` | Thư mục lưu trữ video thành phẩm |
| `shopee_products` | string | `""` | Danh sách sản phẩm được lưu lại khi tắt app |
| `custom_prompts` | list[str] | `[]` | Danh sách prompt mẫu nạp từ file TXT |

### 7.2 Cấu Hình Ghép Ảnh Outro `config.json`
File [`config.json`](file:///e:/AutoSeedvis/config.json) cho phép tùy biến thông số FFmpeg:
```json
{
    "slow_factor": 1.05,
    "image_dur": 3.5,
    "total_dur": 12.0,
    "motion_effect": "Zoom In (Thu phóng vào)",
    "image_position": "Outro (Cuối video)",
    "image_text": "",
    "text_effect": "Random (Ngẫu nhiên)",
    "text_position": "Dưới cùng (Bottom)",
    "text_size": "60",
    "text_color": "Trắng (White)",
    "encoder": "CPU (libx264)",
    "cpu_preset": "superfast"
}
```

---

## 8. HƯỚNG DẪN ĐÓNG GÓI & CHẠY FILE THỰC THI (.EXE)

### 8.1 File Cấu Hình Đóng Gói `autoseedvis.spec`
Ứng dụng được đóng gói thành một file thực thi duy nhất (`onefile`) thông qua PyInstaller.

Nội dung file [`autoseedvis.spec`](file:///e:/AutoSeedvis/autoseedvis.spec):
```python
# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('logo.ico', '.'), ('logo.png', '.'), ('config.json', '.')]
binaries = []
hiddenimports = []
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('curl_cffi')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('PIL')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'torchvision', 'scipy', 'pandas', 'matplotlib', 'PyQt5', 'PyQt6', 'PySide6', 'ultralytics', 'playwright', 'selenium', 'mitmproxy'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='autoseedvis',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['logo.ico'],
)
```

### 8.2 Lệnh Đóng Gói
Chạy lệnh PowerShell tại thư mục dự án:
```powershell
python -m PyInstaller autoseedvis.spec --noconfirm --clean
```

### 8.3 File Thành Phẩm
- **Vị trí**: `dist\autoseedvis.exe` (được copy ra thư mục gốc `autoseedvis.exe`).
- **Dung lượng**: ~95 - 99 MB.
- **Đặc điểm**:
  - Không hiện cửa sổ console đen (`console=False`).
  - Tự động nhận diện thư mục thực thi để đọc/ghi `settings.json`, `config.json`, `ffmpeg.exe` cùng cấp.
  - Khởi động nhanh, giao diện CustomTkinter mượt mà, đầy đủ icon.

---
*Tài liệu được cập nhật tự động và đồng bộ trực tiếp với phiên bản mã nguồn mới nhất của AutoSeedvis.*
