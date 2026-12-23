"""
engine_google_api.py — Official Google Vertex AI & Gemini API Video Generation Engine
Hỗ trợ tạo video chính thức qua Google GenAI SDK (`google-genai`):
  1. Google Cloud Vertex AI (Veo 3.1 GA / Veo 3.0 / Veo 2.0):
     - veo-3.1-lite-generate-001 (Nhanh, tối ưu chi phí chạy hàng loạt)
     - veo-3.1-fast-generate-001 (Tốc độ cao)
     - veo-3.1-generate-001      (Chất lượng cao nhất)
     - veo-3.0-fast-generate-001, veo-3.0-generate-001, veo-2.0-generate-001
     Xác thực: Service Account JSON / Vertex Express API Key / Application Default Credentials (ADC).
  2. Google Gemini API (AI Studio API Keys):
     - gemini-omni-1.2-flash     (Interactions API: 3s-15s, native audio, Text/Image-to-Video)
     - Các model Veo khả dụng trên API key (veo-3.1-generate-001, veo-3.0-generate-001, veo-2.0-generate-001, ...)
     Hỗ trợ xoay vòng nhiều API Key + cooldown tự động khi gặp 429.

Không sử dụng cookie, proxy, trình duyệt hay reCAPTCHA.
"""

import base64
import io
import os
import re
import tempfile
import threading
import time
import urllib.parse
from typing import Callable, Optional, Tuple

import requests

# ── Cấu hình mặc định ────────────────────────────────────────────────────────

VERTEX_MODELS = [
    "veo-3.1-lite-generate-001",
    "veo-3.1-fast-generate-001",
    "veo-3.1-generate-001",
    "veo-3.0-fast-generate-001",
    "veo-3.0-generate-001",
    "veo-2.0-generate-001",
]

GEMINI_VIDEO_MODELS = [
    "gemini-omni-1.2-flash",
    "veo-3.1-lite-generate-001",
    "veo-3.1-fast-generate-001",
    "veo-3.1-generate-001",
    "veo-3.0-fast-generate-001",
    "veo-3.0-generate-001",
    "veo-2.0-generate-001",
]

VERTEX_LOCATIONS = [
    "us-central1",
    "global",
    "us-east1",
    "us-west1",
    "europe-west4",
    "asia-southeast1",
    "asia-northeast1",
]

DEFAULT_CONFIG = {
    "provider": "vertex",                    # "vertex" | "gemini"
    "vertex_project_id": "",                 # GCP Project ID (vd: my-gcp-project)
    "vertex_location": "us-central1",        # GCP Region (vd: us-central1, global)
    "vertex_sa_json": "",                    # Đường dẫn file Service Account JSON (bỏ trống nếu dùng ADC / Express Key)
    "vertex_api_key": "",                    # Tùy chọn: Vertex AI Express API Key
    "vertex_gcs_uri": "",                    # Tùy chọn: gs://bucket/prefix/ (bỏ trống sẽ trả video inline)
    "vertex_model": "veo-3.1-lite-generate-001",
    "gemini_api_keys": [],                   # Danh sách Gemini API Key riêng (trống -> tự lấy từ gemini_keys chung)
    "gemini_model": "gemini-omni-1.2-flash",
    "resolution": "720p",                    # "720p" | "1080p"
    "duration_seconds": 8,                   # 4, 6, 8 (Veo) hoặc 3..15 (Gemini Omni 1.2 Flash)
    "generate_audio": True,                  # Tạo âm thanh gốc (Veo 3.x / Omni)
    "person_generation": "allow_adult",      # "allow_adult" | "dont_allow"
    "workers": 4,                            # Số luồng chạy song song (tôn trọng cấu hình người dùng)
    "submit_spacing": 1.5,                   # Giãn cách tối thiểu (giây) giữa các lần gọi submit
}


def normalize_config(raw: Optional[dict], fallback_gemini_keys: Optional[list] = None) -> dict:
    """Chuẩn hóa dict cấu hình Google API, điền đầy đủ giá trị mặc định."""
    cfg = dict(DEFAULT_CONFIG)
    if isinstance(raw, dict):
        for k, v in raw.items():
            if v is not None:
                cfg[k] = v

    cfg["provider"] = "gemini" if str(cfg.get("provider", "vertex")).strip().lower() == "gemini" else "vertex"
    cfg["vertex_project_id"] = str(cfg.get("vertex_project_id", "") or "").strip()
    cfg["vertex_location"] = str(cfg.get("vertex_location", "us-central1") or "us-central1").strip()
    cfg["vertex_sa_json"] = str(cfg.get("vertex_sa_json", "") or "").strip()
    cfg["vertex_api_key"] = str(cfg.get("vertex_api_key", "") or "").strip()
    cfg["vertex_gcs_uri"] = str(cfg.get("vertex_gcs_uri", "") or "").strip()
    cfg["vertex_model"] = str(cfg.get("vertex_model", VERTEX_MODELS[0]) or VERTEX_MODELS[0]).strip()
    cfg["gemini_model"] = str(cfg.get("gemini_model", GEMINI_VIDEO_MODELS[0]) or GEMINI_VIDEO_MODELS[0]).strip()

    raw_keys = cfg.get("gemini_api_keys", [])
    if isinstance(raw_keys, str):
        keys = [k.strip() for k in raw_keys.splitlines() if k.strip()]
    elif isinstance(raw_keys, (list, tuple)):
        keys = [str(k).strip() for k in raw_keys if str(k).strip()]
    else:
        keys = []
    if not keys and fallback_gemini_keys:
        keys = [str(k).strip() for k in fallback_gemini_keys if str(k).strip()]
    cfg["gemini_api_keys"] = keys

    res = str(cfg.get("resolution", "720p") or "720p").strip().lower()
    cfg["resolution"] = res if res in ("360p", "720p", "1080p", "4k") else "720p"

    try:
        dur = int(cfg.get("duration_seconds", 8) or 8)
    except Exception:
        dur = 8
    cfg["duration_seconds"] = max(3, min(15, dur))
    cfg["generate_audio"] = bool(cfg.get("generate_audio", True))

    pg = str(cfg.get("person_generation", "allow_adult") or "allow_adult").strip()
    cfg["person_generation"] = pg if pg in ("allow_adult", "dont_allow", "allow_all") else "allow_adult"

    try:
        workers = int(cfg.get("workers", 4) or 4)
    except Exception:
        workers = 4
    cfg["workers"] = max(1, min(32, workers))

    try:
        spacing = float(cfg.get("submit_spacing", 1.5))
    except Exception:
        spacing = 1.5
    cfg["submit_spacing"] = max(0.0, min(60.0, spacing))
    return cfg


def active_model(cfg: dict) -> str:
    """Trả về model đang kích hoạt theo provider."""
    return cfg["gemini_model"] if cfg.get("provider") == "gemini" else cfg["vertex_model"]


def config_summary(raw: Optional[dict], fallback_gemini_keys: Optional[list] = None) -> str:
    """Chuỗi tóm tắt ngắn hiển thị trên thanh trạng thái của các tab."""
    cfg = normalize_config(raw, fallback_gemini_keys)
    model = active_model(cfg)
    workers = cfg["workers"]
    dur = clamp_duration_for_model(cfg["duration_seconds"], model)
    if cfg["provider"] == "vertex":
        proj = cfg["vertex_project_id"]
        if proj:
            return f"☁️ Vertex AI ({model} · {dur}s · {cfg['resolution']} · {workers} luồng · {proj})"
        if cfg["vertex_api_key"]:
            return f"☁️ Vertex AI Express ({model} · {dur}s · {cfg['resolution']} · {workers} luồng)"
        return "⚠️ Vertex AI chưa cài Project ID / Service Account — bấm '⚙ Cài đặt Google API'"
    else:
        n_keys = len(cfg["gemini_api_keys"])
        if n_keys > 0:
            return f"✨ Gemini API ({model} · {dur}s · {workers} luồng · {n_keys} key)"
        return "⚠️ Gemini API chưa có API Key — bấm '⚙ Cài đặt Google API'"


def validate_config(raw: Optional[dict], fallback_gemini_keys: Optional[list] = None) -> Tuple[bool, str]:
    """Kiểm tra nhanh cấu hình Google API trước khi bấm Bắt đầu."""
    cfg = normalize_config(raw, fallback_gemini_keys)
    if cfg["provider"] == "vertex":
        if not cfg["vertex_model"]:
            return False, "Chưa chọn Model Vertex AI (vd: veo-3.1-lite-generate-001)."
        if cfg["vertex_api_key"]:
            return True, ""
        if not cfg["vertex_project_id"]:
            return False, "Chưa nhập GCP Project ID cho Vertex AI (hoặc Vertex Express API Key).\nHãy bấm '⚙ Cài đặt Google API' để cấu hình."
        sa_path = cfg["vertex_sa_json"]
        if sa_path and not os.path.isfile(sa_path):
            return False, f"Không tìm thấy file Service Account JSON:\n{sa_path}"
        return True, ""
    else:
        if not cfg["gemini_model"]:
            return False, "Chưa chọn Model Gemini API (vd: gemini-omni-1.2-flash)."
        if not cfg["gemini_api_keys"]:
            return False, "Chưa có Gemini API Key.\nHãy bấm '⚙ Cài đặt Google API' để nhập key (hoặc thêm Gemini Keys chung)."
        return True, ""


# ── Tiện ích ánh xạ tham số & tiền xử lý ảnh ────────────────────────────────

def resolve_aspect_ratio(aspect: Optional[str]) -> str:
    """Chuyển đổi tỷ lệ khung hình ThinAptm -> chuẩn Google API ('9:16' hoặc '16:9')."""
    s = str(aspect or "").strip().lower()
    if any(k in s for k in ("portrait", "9:16", "dọc", "doc", "tiktok")):
        return "9:16"
    if any(k in s for k in ("landscape", "16:9", "ngang", "youtube")):
        return "16:9"
    return "9:16"


def clamp_duration_for_model(duration_s: int, model: str) -> int:
    """Kẹp thời lượng clip về đúng miền hợp lệ của từng dòng model Google."""
    m = str(model or "").lower()
    try:
        d = int(duration_s)
    except Exception:
        d = 8
    if "omni" in m:
        return max(3, min(15, d))
    if "veo-2" in m:
        valid = (5, 6, 8)
    else:
        # Veo 3.0 / Veo 3.1 chấp nhận 4, 6, 8 giây
        valid = (4, 6, 8)
    return min(valid, key=lambda v: abs(v - d))


def prepare_image_bytes(image_path: str, max_dim: int = 2048) -> Tuple[bytes, str]:
    """Đọc & chuẩn hóa ảnh đầu vào (RGB JPEG, tối đa 2048px) để gửi lên Veo / Omni."""
    from PIL import Image

    with open(image_path, "rb") as f:
        raw = f.read()

    try:
        img = Image.open(io.BytesIO(raw))
        if img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode == "P":
                img = img.convert("RGBA")
            mask = img.split()[3] if len(img.split()) > 3 else None
            bg.paste(img, mask=mask)
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")

        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=95, optimize=True)
        return buf.getvalue(), "image/jpeg"
    except Exception:
        ext = os.path.splitext(image_path)[1].lower()
        mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
        return raw, mime


# ── Bộ điều phối giãn cách submit & xoay vòng Gemini API Keys ───────────────

class _SubmitSpacer:
    """Giãn nhịp gọi submit tối thiểu `spacing` giây giữa các luồng (giảm 429 burst)."""
    def __init__(self):
        self._lock = threading.Lock()
        self._last_ts = 0.0

    def wait(self, spacing: float, stop_check: Optional[Callable[[], bool]] = None) -> bool:
        if spacing <= 0:
            return True
        while True:
            if stop_check and stop_check():
                return False
            with self._lock:
                now = time.monotonic()
                rem = (self._last_ts + spacing) - now
                if rem <= 0:
                    self._last_ts = now
                    return True
            time.sleep(min(rem, 0.5))


class _GeminiKeyPool:
    """Quản lý xoay vòng Gemini API Keys + cooldown riêng từng key khi dính 429."""
    def __init__(self):
        self._lock = threading.Lock()
        self._rr = 0
        self._cooldown: dict = {}     # key -> monotonic timestamp
        self._dead: set = set()       # key bị 401/invalid

    def reset(self):
        with self._lock:
            self._cooldown.clear()
            self._dead.clear()
            self._rr = 0

    def pick(self, keys: list) -> Tuple[Optional[str], float]:
        """Trả (api_key, wait_seconds). Nếu mọi key đang cooldown trả (None, min_wait)."""
        if not keys:
            return None, 0.0
        with self._lock:
            now = time.monotonic()
            alive = [k for k in keys if k not in self._dead]
            if not alive:
                return None, -1.0  # Tất cả key đều hỏng
            n = len(alive)
            best_wait = None
            for offset in range(n):
                idx = (self._rr + offset) % n
                k = alive[idx]
                until = self._cooldown.get(k, 0.0)
                if now >= until:
                    self._rr = (idx + 1) % n
                    return k, 0.0
                rem = until - now
                if best_wait is None or rem < best_wait:
                    best_wait = rem
            return None, max(1.0, best_wait or 5.0)

    def mark_throttled(self, key: str, cooldown_s: float = 60.0):
        with self._lock:
            self._cooldown[key] = max(self._cooldown.get(key, 0.0), time.monotonic() + cooldown_s)

    def mark_dead(self, key: str):
        with self._lock:
            self._dead.add(key)


_SPACER = _SubmitSpacer()
_KEY_POOL = _GeminiKeyPool()


def reset_runtime_state():
    """Reset trạng thái cooldown/dead key khi bắt đầu phiên chạy mới."""
    _KEY_POOL.reset()


# ── Phân loại lỗi chuẩn ThinAptm ────────────────────────────────────────────

def sanitize_error_text(err) -> str:
    """Ẩn API key / OAuth token trong chuỗi lỗi trước khi ghi log."""
    s = str(err or "").strip()
    s = re.sub(r"AIza[0-9A-Za-z_\-]{25,}", "[REDACTED_KEY]", s)
    s = re.sub(r"AQ\.[0-9A-Za-z_\-]{20,}", "[REDACTED_KEY]", s)
    s = re.sub(r"ya29\.[0-9A-Za-z_\-]+", "[REDACTED_TOKEN]", s)
    s = re.sub(r"Bearer\s+[A-Za-z0-9_\-\.]+", "Bearer [REDACTED_TOKEN]", s, flags=re.IGNORECASE)
    s = re.sub(r"([?&](?:key|api_key|apiKey|access_token)=)[^&\s\"'<>]+", r"\1[REDACTED]", s)
    return s


def classify_error(err) -> Tuple[str, str]:
    """Phân loại exception/error message thành mã trạng thái chuẩn cho ThinAptm:
      - 'vi phạm cs'  : Lọc an toàn / chính sách / RAI / Prominent People / Audio filtered
      - 'throttle'    : HTTP 429 / RESOURCE_EXHAUSTED / quota / rate limit
      - 'auth'        : HTTP 401/403 / API key lỗi / Billing chưa bật / thiếu quyền IAM
      - 'model_error' : HTTP 404 / Model không tồn tại hoặc đã bị ngưng (deprecated/shutdown)
      - 'retry_soft'  : Lỗi mạng / 5xx / timeout tạm thời
    """
    msg = sanitize_error_text(err)
    up = msg.upper()

    policy_markers = (
        "SAFETY", "RAI", "POLICY", "CONTENT_FILTER", "PROHIBITED_CONTENT",
        "PROMINENT_PEOPLE", "AUDIO_FILTERED", "HARM_CATEGORY", "BLOCKED",
        "VIOLATES", "USAGE GUIDELINES", "RESPONSIBLE AI", "FILTERED OUT",
        "CELEBRITY", "CHILD", "SEXUALLY_EXPLICIT", "HATE_SPEECH",
    )
    if any(k in up for k in policy_markers):
        return "vi phạm cs", msg

    if any(k in up for k in ("429", "RESOURCE_EXHAUSTED", "RATE_LIMIT", "RATE LIMIT", "TOO MANY REQUESTS", "QUOTA")):
        return "throttle", msg

    if any(k in up for k in (
        "401", "UNAUTHENTICATED", "API_KEY_INVALID", "API KEY NOT VALID",
        "INVALID_API_KEY", "PERMISSION_DENIED", "403", "BILLING",
        "DEFAULTCREDENTIALSER", "CREDENTIALS", "SERVICE ACCOUNT",
    )):
        return "auth", msg

    if any(k in up for k in ("404", "NOT_FOUND", "NOT FOUND", "DEPRECATED", "SHUT DOWN", "SHUTDOWN", "NO LONGER AVAILABLE", "MODEL_NOT_FOUND")):
        return "model_error", msg

    return "retry_soft", msg


# ── Khởi tạo Google GenAI Client & Credentials ──────────────────────────────

def _load_vertex_credentials(sa_json_path: str):
    """Tải OAuth2 credentials cho Vertex AI (Service Account JSON hoặc ADC)."""
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    if sa_json_path:
        from google.oauth2 import service_account
        return service_account.Credentials.from_service_account_file(sa_json_path, scopes=scopes)
    import google.auth
    creds, _ = google.auth.default(scopes=scopes)
    return creds


def _make_vertex_client(cfg: dict):
    """Tạo `google.genai.Client` cho Vertex AI. Trả về (client, creds_or_none)."""
    from google import genai
    if cfg.get("vertex_api_key") and not cfg.get("vertex_project_id"):
        return genai.Client(vertexai=True, api_key=cfg["vertex_api_key"]), None
    if cfg.get("vertex_api_key") and not cfg.get("vertex_sa_json"):
        # Vertex AI Express Mode dùng api_key (không truyền kèm project/location)
        return genai.Client(vertexai=True, api_key=cfg["vertex_api_key"]), None

    creds = _load_vertex_credentials(cfg.get("vertex_sa_json", ""))
    client = genai.Client(
        vertexai=True,
        project=cfg["vertex_project_id"],
        location=cfg["vertex_location"] or "us-central1",
        credentials=creds,
    )
    return client, creds


def _make_gemini_client(api_key: str, timeout_s: Optional[int] = None):
    """Tạo `google.genai.Client` cho Gemini Developer API (AI Studio)."""
    from google import genai
    from google.genai import types
    if timeout_s and timeout_s > 0:
        return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_s) * 1000))
    return genai.Client(api_key=api_key)


# ── Tải file video đầu ra (inline bytes / GCS URI / HTTP URI) ───────────────

def _download_gcs_uri(gcs_uri: str, creds, out_path: str, timeout: int = 180) -> int:
    """Tải file từ gs://bucket/object về đĩa qua GCS JSON API dùng OAuth2 token."""
    from google.auth.transport.requests import Request as AuthRequest

    if not gcs_uri.startswith("gs://"):
        raise ValueError(f"Invalid GCS URI: {gcs_uri}")
    rest = gcs_uri[5:]
    bucket, _, obj = rest.partition("/")
    if not bucket or not obj:
        raise ValueError(f"Malformed GCS URI: {gcs_uri}")

    if creds is None:
        creds = _load_vertex_credentials("")
    if not creds.valid or not getattr(creds, "token", None):
        creds.refresh(AuthRequest())

    encoded_obj = urllib.parse.quote(obj, safe="")
    url = f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/{encoded_obj}?alt=media"
    headers = {"Authorization": f"Bearer {creds.token}"}
    return _stream_download(url, headers, out_path, timeout=timeout)


def _stream_download(url: str, headers: dict, out_path: str, timeout: int = 180) -> int:
    """Tải stream HTTP(S) ghi an toàn qua file .tmp rồi rename."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp = out_path + ".part"
    with requests.get(url, headers=headers, stream=True, timeout=timeout, allow_redirects=True) as r:
        r.raise_for_status()
        total = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=131072):
                if chunk:
                    f.write(chunk)
                    total += len(chunk)
    if total <= 0:
        try:
            os.remove(tmp)
        except Exception:
            pass
        return 0
    os.replace(tmp, out_path)
    return total


def _write_bytes_atomic(data: bytes, out_path: str) -> int:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp = out_path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, out_path)
    return len(data)


def _sleep_interruptible(seconds: float, stop_check: Optional[Callable[[], bool]]) -> bool:
    """Ngủ có thể ngắt mỗi 0.5s. Trả False nếu bị yêu cầu dừng."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if stop_check and stop_check():
            return False
        time.sleep(min(0.5, max(0.05, end - time.monotonic())))
    return True


# ── Sinh video qua Veo (`client.models.generate_videos`) ────────────────────

def _generate_via_veo(
    client,
    creds,
    api_key: Optional[str],
    model: str,
    prompt: str,
    out_path: str,
    *,
    image_path: Optional[str] = None,
    aspect: str = "9:16",
    duration_seconds: int = 8,
    resolution: str = "720p",
    generate_audio: bool = True,
    person_generation: str = "allow_adult",
    output_gcs_uri: str = "",
    seed: Optional[int] = None,
    is_vertex: bool = True,
    poll_interval: float = 8.0,
    max_wait_s: float = 480.0,
    stop_check: Optional[Callable[[], bool]] = None,
    log_fn: Optional[Callable[[str], None]] = None,
) -> Tuple[str, str]:
    """Chạy trọn vòng Veo: submit -> poll operation -> lưu file MP4.
    Trả về (status, detail_or_path): status ∈ {'ok','vi phạm cs','throttle','auth','model_error','retry_soft','stopped'}.
    """
    from google.genai import types

    def _log(m: str):
        if log_fn:
            try:
                log_fn(m)
            except Exception:
                pass

    dur = clamp_duration_for_model(duration_seconds, model)
    ratio = resolve_aspect_ratio(aspect)
    is_veo2 = "veo-2" in model.lower()

    img_obj = None
    if image_path and os.path.isfile(image_path):
        img_bytes, img_mime = prepare_image_bytes(image_path)
        img_obj = types.Image(image_bytes=img_bytes, mime_type=img_mime)

    cfg_kwargs = {
        "aspect_ratio": ratio,
        "duration_seconds": dur,
        "number_of_videos": 1,
    }
    if not is_veo2:
        # Veo 3.x hỗ trợ 720p / 1080p / 4k (nếu user chọn 360p của Omni thì tự nâng lên 720p cho Veo)
        veo_res = "720p" if resolution == "360p" else resolution
        cfg_kwargs["resolution"] = veo_res
        if is_vertex:
            cfg_kwargs["generate_audio"] = bool(generate_audio)
    if person_generation:
        cfg_kwargs["person_generation"] = person_generation
    if is_vertex and output_gcs_uri:
        cfg_kwargs["output_gcs_uri"] = output_gcs_uri
    if is_vertex and seed is not None:
        try:
            cfg_kwargs["seed"] = int(seed)
        except Exception:
            pass

    def _submit(kwargs_dict):
        gen_cfg = types.GenerateVideosConfig(**kwargs_dict)
        if img_obj is not None:
            return client.models.generate_videos(
                model=model,
                prompt=prompt,
                image=img_obj,
                config=gen_cfg,
            )
        return client.models.generate_videos(
            model=model,
            prompt=prompt,
            config=gen_cfg,
        )

    try:
        operation = _submit(cfg_kwargs)
    except Exception as ex:
        # Nếu API từ chối 1 trường tùy chọn (vd generate_audio / seed / resolution trên phiên bản model cụ thể),
        # tự gỡ trường gây lỗi và gửi lại 1 lần để tăng độ tương thích.
        err_low = str(ex).lower()
        retry_kwargs = dict(cfg_kwargs)
        stripped = False
        for opt_key in ("generate_audio", "seed", "resolution", "person_generation"):
            if opt_key in retry_kwargs and (opt_key in err_low or opt_key.replace("_", "") in err_low):
                retry_kwargs.pop(opt_key, None)
                stripped = True
        if stripped:
            _log(f"  ℹ️ Tự điều chỉnh tham số cho {model} và gửi lại...")
            try:
                operation = _submit(retry_kwargs)
            except Exception as ex2:
                return classify_error(ex2)
        else:
            return classify_error(ex)

    op_name = getattr(operation, "name", "") or "op"
    _log(f"  ⏳ [{model}] Đã gửi tác vụ ({op_name[-24:]}) — đang chờ Google render...")

    t0 = time.monotonic()
    while not getattr(operation, "done", False):
        if stop_check and stop_check():
            return "stopped", "Đã dừng theo yêu cầu"
        if time.monotonic() - t0 > max_wait_s:
            return "retry_soft", f"Quá thời gian chờ render ({int(max_wait_s)}s)"
        if not _sleep_interruptible(poll_interval, stop_check):
            return "stopped", "Đã dừng theo yêu cầu"
        try:
            operation = client.operations.get(operation)
        except Exception as ex:
            kind, msg = classify_error(ex)
            if kind in ("auth", "model_error", "vi phạm cs"):
                return kind, msg
            _log(f"  ⚠️ Lỗi tạm khi poll Veo ({msg[:80]}), thử lại...")

    # Kiểm tra lỗi trả về trong operation
    op_err = getattr(operation, "error", None)
    if op_err:
        return classify_error(op_err)

    resp = getattr(operation, "response", None) or getattr(operation, "result", None)
    if resp is None:
        return "retry_soft", "Operation hoàn tất nhưng không có response"

    # Kiểm tra RAI / safety filtering
    filtered_cnt = getattr(resp, "rai_media_filtered_count", None) or 0
    filtered_reasons = getattr(resp, "rai_media_filtered_reasons", None) or []
    gen_videos = getattr(resp, "generated_videos", None) or []
    if not gen_videos:
        if filtered_cnt > 0 or filtered_reasons:
            return "vi phạm cs", f"Bị lọc an toàn Google RAI: {filtered_reasons or filtered_cnt}"
        return "retry_soft", "API không trả về video nào"

    vid_obj = getattr(gen_videos[0], "video", None)
    if vid_obj is None:
        return "retry_soft", "Không tìm thấy đối tượng video trong kết quả"

    # 1) Inline bytes (Vertex AI mặc định khi không đặt storageUri)
    v_bytes = getattr(vid_obj, "video_bytes", None)
    if v_bytes:
        if isinstance(v_bytes, str):
            v_bytes = base64.b64decode(v_bytes)
        sz = _write_bytes_atomic(v_bytes, out_path)
        if sz > 1000:
            return "ok", out_path
        return "retry_soft", f"Video inline rỗng ({sz} bytes)"

    # 2) URI (GCS gs:// hoặc Gemini Files API HTTPS)
    v_uri = getattr(vid_obj, "uri", None) or ""
    if v_uri.startswith("gs://"):
        try:
            sz = _download_gcs_uri(v_uri, creds, out_path, timeout=180)
            return ("ok", out_path) if sz > 1000 else ("retry_soft", f"Tải GCS rỗng ({sz} bytes)")
        except Exception as ex:
            return classify_error(ex)

    # 3) Gemini API file download via SDK hoặc HTTP với x-goog-api-key
    if not is_vertex:
        try:
            raw_dl = client.files.download(file=vid_obj)
            if isinstance(raw_dl, (bytes, bytearray)) and len(raw_dl) > 1000:
                _write_bytes_atomic(bytes(raw_dl), out_path)
                return "ok", out_path
        except Exception:
            pass
    if v_uri.startswith("http"):
        headers = {}
        if api_key:
            headers["x-goog-api-key"] = api_key
        elif creds is not None:
            from google.auth.transport.requests import Request as AuthRequest
            if not creds.valid or not getattr(creds, "token", None):
                creds.refresh(AuthRequest())
            headers["Authorization"] = f"Bearer {creds.token}"
        try:
            sz = _stream_download(v_uri, headers, out_path, timeout=180)
            return ("ok", out_path) if sz > 1000 else ("retry_soft", f"Tải video rỗng ({sz} bytes)")
        except Exception as ex:
            return classify_error(ex)

    return "retry_soft", "Không tìm thấy dữ liệu bytes hoặc URI tải video"


# ── Sinh video qua Gemini Omni 1.2 Flash (Interactions API chính thức) ──────

def _normalize_gemini_file_uri(uri: str) -> str:
    if not uri:
        return ""
    m = re.search(r"files/([a-zA-Z0-9_-]+)", uri)
    if m:
        return f"https://generativelanguage.googleapis.com/files/{m.group(1)}"
    parsed = urllib.parse.urlparse(uri)
    return urllib.parse.urlunparse(parsed._replace(query=""))


def _upload_image_for_omni(client, image_path: str, stop_check: Optional[Callable[[], bool]] = None) -> Tuple[str, str, Optional[str]]:
    """Chuẩn hóa & tải ảnh lên Gemini Files API, chờ trạng thái ACTIVE.
    Trả về (normalized_uri, mime_type, remote_file_name).
    """
    from google.genai import types

    img_bytes, img_mime = prepare_image_bytes(image_path)
    ext = ".jpg" if img_mime == "image/jpeg" else ".png"
    fd, tmp_path = tempfile.mkstemp(prefix="thinaptm_omni_", suffix=ext)
    try:
        with os.fdopen(fd, "wb") as tf:
            tf.write(img_bytes)
        file_obj = client.files.upload(
            file=tmp_path,
            config=types.UploadFileConfig(
                display_name=os.path.basename(image_path)[:64],
                mime_type=img_mime,
            ),
        )
    finally:
        try:
            os.remove(tmp_path)
        except Exception:
            pass

    file_name = getattr(file_obj, "name", None)
    file_uri = _normalize_gemini_file_uri(getattr(file_obj, "uri", "") or "")
    returned_mime = getattr(file_obj, "mime_type", None) or img_mime

    # Chờ file ACTIVE (ảnh thường ACTIVE ngay lập tức)
    t0 = time.monotonic()
    while file_name and (time.monotonic() - t0 < 120):
        state = getattr(file_obj, "state", None)
        state_str = state.name if hasattr(state, "name") else str(state or "").upper()
        if state_str in ("", "ACTIVE", "FILESTATE.ACTIVE"):
            file_uri = _normalize_gemini_file_uri(getattr(file_obj, "uri", "") or file_uri)
            return file_uri, returned_mime, file_name
        if "FAILED" in state_str:
            raise RuntimeError(f"Gemini Files API processing FAILED for {file_name}")
        if not _sleep_interruptible(2.0, stop_check):
            raise InterruptedError("stopped")
        file_obj = client.files.get(name=file_name)

    return file_uri, returned_mime, file_name


def _generate_via_omni_interactions(
    client,
    api_key: str,
    model: str,
    prompt: str,
    out_path: str,
    *,
    image_path: Optional[str] = None,
    aspect: str = "9:16",
    duration_seconds: int = 10,
    resolution: str = "720p",
    generate_audio: bool = True,
    poll_interval: float = 6.0,
    max_wait_s: float = 600.0,
    stop_check: Optional[Callable[[], bool]] = None,
    log_fn: Optional[Callable[[str], None]] = None,
) -> Tuple[str, str]:
    """Chạy Gemini Omni 1.2 Flash chuẩn theo official Interactions API & Files API:
    - Tải ảnh qua Gemini Files API (ảnh đặt trước, text prompt đặt sau + role hint tự nhiên).
    - Dùng `response_format={"type": "video", "delivery": "uri", "aspect_ratio": ..., "duration": "...s", "resolution": ...}`.
    - Dùng `background=False, store=False, stream=False` theo best practice tốc độ cao (nhưng vẫn tự poll nếu backend trả về `in_progress`).
    - Tải MP4 bằng `client.files.download(file=output_video.uri)`.
    """
    def _log(m: str):
        if log_fn:
            try:
                log_fn(m)
            except Exception:
                pass

    dur = clamp_duration_for_model(duration_seconds, model)
    ratio = resolve_aspect_ratio(aspect)
    res = resolution if resolution in ("360p", "720p", "1080p", "4k") else "720p"

    input_parts = []
    uploaded_file_name = None
    prompt_text = (prompt or "").strip()

    try:
        if image_path and os.path.isfile(image_path):
            _log(f"  📤 [{model}] Tải ảnh tham chiếu lên Gemini Files API...")
            f_uri, f_mime, uploaded_file_name = _upload_image_for_omni(client, image_path, stop_check=stop_check)
            if not f_uri:
                return "retry_soft", "Không lấy được URI ảnh từ Gemini Files API"
            input_parts.append({
                "type": "image",
                "uri": f_uri,
                "mime_type": f_mime,
            })
            # Gắn role hint bằng ngôn ngữ tự nhiên theo chuẩn Omni 1.2 Flash
            if "starting frame" not in prompt_text.lower() and "first frame" not in prompt_text.lower():
                sep = "" if (not prompt_text or prompt_text[-1] in ".!?") else "."
                prompt_text = f"{prompt_text}{sep} Use this image as the starting frame.".strip()

        if not generate_audio and "no audio" not in prompt_text.lower() and "silent" not in prompt_text.lower():
            sep = "" if (not prompt_text or prompt_text[-1] in ".!?") else "."
            prompt_text = f"{prompt_text}{sep} Silent video, no audio.".strip()

        input_parts.append({
            "type": "text",
            "text": prompt_text,
        })

        video_format = {
            "type": "video",
            "delivery": "uri",
            "aspect_ratio": ratio,
            "duration": f"{dur}s",
            "resolution": res,
        }

        _log(f"  ⏳ [{model}] Đang tạo video ({dur}s · {res} · {ratio}) qua Interactions API...")
        try:
            interaction = client.interactions.create(
                model=model,
                input=input_parts,
                response_format=video_format,
                background=False,
                store=False,
                stream=False,
            )
        except Exception as ex:
            # Nếu SDK phiên bản cũ không chấp nhận `resolution` trong VideoResponseFormat, thử gỡ `resolution` 1 lần
            if "resolution" in str(ex).lower() and "resolution" in video_format:
                video_format.pop("resolution", None)
                try:
                    interaction = client.interactions.create(
                        model=model,
                        input=input_parts,
                        response_format=video_format,
                        background=False,
                        store=False,
                        stream=False,
                    )
                except Exception as ex2:
                    return classify_error(ex2)
            else:
                return classify_error(ex)

        inter_id = getattr(interaction, "id", "") or ""
        status = str(getattr(interaction, "status", "") or "").lower()

        # Nếu backend trả về trạng thái chạy nền, tiếp tục poll cho tới khi hoàn tất
        t0 = time.monotonic()
        while status in ("in_progress", "requires_action") and inter_id:
            if stop_check and stop_check():
                return "stopped", "Đã dừng theo yêu cầu"
            if time.monotonic() - t0 > max_wait_s:
                return "retry_soft", f"Quá thời gian chờ render Omni ({int(max_wait_s)}s)"
            if not _sleep_interruptible(poll_interval, stop_check):
                return "stopped", "Đã dừng theo yêu cầu"
            try:
                interaction = client.interactions.get(inter_id)
                status = str(getattr(interaction, "status", "") or "").lower()
            except Exception as ex:
                kind, msg = classify_error(ex)
                if kind in ("auth", "model_error", "vi phạm cs"):
                    return kind, msg
                _log(f"  ⚠️ Lỗi tạm khi poll Omni ({msg[:80]}), thử lại...")

        if status and status != "completed":
            err_detail = f"Interaction status={status}"
            out_txt = getattr(interaction, "output_text", None)
            if out_txt:
                err_detail += f": {str(out_txt)[:200]}"
            if status == "budget_exceeded":
                return "throttle", err_detail
            kind, msg = classify_error(err_detail)
            return kind, msg

        out_vid = getattr(interaction, "output_video", None)
        if out_vid is None:
            steps = getattr(interaction, "steps", None) or []
            for stp in reversed(steps):
                cand = getattr(stp, "output_video", None)
                if cand is not None:
                    out_vid = cand
                    break
        if out_vid is None:
            out_txt = str(getattr(interaction, "output_text", "") or "")
            if out_txt:
                kind, msg = classify_error(out_txt)
                if kind == "vi phạm cs":
                    return "vi phạm cs", msg
            return "retry_soft", "Omni hoàn tất nhưng không có output_video (có thể bị lọc an toàn hoặc giới hạn vùng)"

        # Ưu tiên tải qua URI chính thức bằng SDK client.files.download()
        v_uri = getattr(out_vid, "uri", None) or ""
        if v_uri:
            try:
                raw_dl = client.files.download(file=v_uri)
                if isinstance(raw_dl, (bytes, bytearray)) and len(raw_dl) > 1000:
                    _write_bytes_atomic(bytes(raw_dl), out_path)
                    return "ok", out_path
            except Exception:
                pass
            if v_uri.startswith("http"):
                try:
                    sz = _stream_download(v_uri, {"x-goog-api-key": api_key}, out_path, timeout=180)
                    if sz > 1000:
                        return "ok", out_path
                except Exception as ex:
                    return classify_error(ex)

        # Fallback: inline base64 bytes
        v_data = getattr(out_vid, "data", None)
        if v_data:
            raw_bytes = base64.b64decode(v_data) if isinstance(v_data, str) else bytes(v_data)
            sz = _write_bytes_atomic(raw_bytes, out_path)
            if sz > 1000:
                return "ok", out_path
            return "retry_soft", f"Video Omni rỗng ({sz} bytes)"

        return "retry_soft", "Không tìm thấy URI hoặc dữ liệu video từ Omni Interactions API"
    except InterruptedError:
        return "stopped", "Đã dừng theo yêu cầu"
    except Exception as ex:
        return classify_error(ex)
    finally:
        # Dọn file ảnh tạm đã upload lên Gemini Files API để tránh đầy dung lượng lưu trữ
        if uploaded_file_name:
            try:
                client.files.delete(name=uploaded_file_name)
            except Exception:
                pass


# ── Hàm Public chính cho cả 3 Tab ThinAptm ──────────────────────────────────

def generate_video_file(
    config: dict,
    prompt: str,
    out_path: str,
    *,
    image_path: Optional[str] = None,
    aspect: str = "9:16",
    duration_override: Optional[int] = None,
    seed: Optional[int] = None,
    fallback_gemini_keys: Optional[list] = None,
    stop_check: Optional[Callable[[], bool]] = None,
    log_fn: Optional[Callable[[str], None]] = None,
) -> Tuple[str, str]:
    """Tạo 1 clip video hoàn chỉnh và lưu trực tiếp ra `out_path`.

    Trả về `(status, detail)`:
      - `("ok", out_path)`        : thành công, file MP4 đã nằm sẵn tại `out_path`
      - `("vi phạm cs", reason)`  : bị lọc nội dung / chính sách an toàn
      - `("throttle", reason)`    : dính 429 / hết quota tạm thời
      - `("auth", reason)`        : lỗi xác thực / API key / billing / thiếu quyền GCP
      - `("model_error", reason)` : model không tồn tại hoặc đã bị ngưng
      - `("stopped", reason)`     : người dùng bấm Dừng
      - `("retry_soft", reason)`  : lỗi tạm thời, nên thử lại
    """
    cfg = normalize_config(config, fallback_gemini_keys)
    ok_cfg, err_cfg = validate_config(cfg, fallback_gemini_keys)
    if not ok_cfg:
        return "auth", err_cfg

    if not _SPACER.wait(cfg["submit_spacing"], stop_check=stop_check):
        return "stopped", "Đã dừng theo yêu cầu"

    dur = duration_override if duration_override is not None else cfg["duration_seconds"]
    provider = cfg["provider"]

    if provider == "vertex":
        model = cfg["vertex_model"]
        try:
            client, creds = _make_vertex_client(cfg)
        except Exception as ex:
            return classify_error(ex)
        return _generate_via_veo(
            client,
            creds,
            cfg["vertex_api_key"] or None,
            model,
            prompt,
            out_path,
            image_path=image_path,
            aspect=aspect,
            duration_seconds=dur,
            resolution=cfg["resolution"],
            generate_audio=cfg["generate_audio"],
            person_generation=cfg["person_generation"],
            output_gcs_uri=cfg["vertex_gcs_uri"],
            seed=seed,
            is_vertex=True,
            stop_check=stop_check,
            log_fn=log_fn,
        )

    # Provider == "gemini": xoay vòng các Gemini API Keys khả dụng
    keys = cfg["gemini_api_keys"]
    model = cfg["gemini_model"]
    max_key_tries = max(1, min(len(keys), 5))
    last_status, last_msg = "retry_soft", "Không thể gọi Gemini API"

    for _ in range(max_key_tries):
        if stop_check and stop_check():
            return "stopped", "Đã dừng theo yêu cầu"
        api_key, wait_s = _KEY_POOL.pick(keys)
        if api_key is None:
            if wait_s < 0:
                return "auth", "Tất cả Gemini API Key đều không hợp lệ (401/403)."
            return "throttle", f"Tất cả Gemini API Key đang nghỉ 429 (còn ~{int(wait_s)}s)."

        try:
            _timeout_s = 900 if (cfg["resolution"] == "4k" and "omni" in model.lower()) else 600
            client = _make_gemini_client(api_key, timeout_s=_timeout_s)
        except Exception as ex:
            return classify_error(ex)

        if "omni" in model.lower():
            status, detail = _generate_via_omni_interactions(
                client,
                api_key,
                model,
                prompt,
                out_path,
                image_path=image_path,
                aspect=aspect,
                duration_seconds=dur,
                resolution=cfg["resolution"],
                generate_audio=cfg["generate_audio"],
                stop_check=stop_check,
                log_fn=log_fn,
            )
        else:
            status, detail = _generate_via_veo(
                client,
                None,
                api_key,
                model,
                prompt,
                out_path,
                image_path=image_path,
                aspect=aspect,
                duration_seconds=dur,
                resolution=cfg["resolution"],
                generate_audio=cfg["generate_audio"],
                person_generation=cfg["person_generation"],
                output_gcs_uri="",
                seed=None,
                is_vertex=False,
                stop_check=stop_check,
                log_fn=log_fn,
            )

        if status == "ok":
            return "ok", detail
        if status == "throttle":
            _KEY_POOL.mark_throttled(api_key, 60.0)
            last_status, last_msg = status, detail
            continue
        if status == "auth":
            if any(k in detail.upper() for k in ("API_KEY_INVALID", "API KEY NOT VALID", "INVALID_API_KEY")):
                _KEY_POOL.mark_dead(api_key)
                last_status, last_msg = status, detail
                continue
            return status, detail
        return status, detail

    return last_status, last_msg


def generate_composite_image(
    config: dict,
    product_image_path: str,
    model_image_path: str,
    prompt: str,
    out_path: str,
    *,
    aspect: str = "9:16",
    fallback_gemini_keys: Optional[list] = None,
) -> Tuple[bool, str]:
    """Tạo ảnh ghép người mẫu + sản phẩm (Phase 1 Tab Shopee) bằng Gemini Image API chính thức.
    Trả (True, out_path) hoặc (False, err_msg).
    """
    from google.genai import types

    cfg = normalize_config(config, fallback_gemini_keys)
    ratio = resolve_aspect_ratio(aspect)

    try:
        if cfg["provider"] == "vertex":
            client, _ = _make_vertex_client(cfg)
        else:
            api_key, _ = _KEY_POOL.pick(cfg["gemini_api_keys"])
            if not api_key:
                return False, "Không có Gemini API Key khả dụng cho Phase 1"
            client = _make_gemini_client(api_key)

        p_bytes, p_mime = prepare_image_bytes(product_image_path, max_dim=1536)
        m_bytes, m_mime = prepare_image_bytes(model_image_path, max_dim=1536)

        parts = [
            types.Part.from_bytes(data=m_bytes, mime_type=m_mime),
            types.Part.from_bytes(data=p_bytes, mime_type=p_mime),
            prompt,
        ]
        resp = client.models.generate_content(
            model="gemini-2.5-flash-image",
            contents=parts,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio=ratio),
            ),
        )
        candidates = getattr(resp, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            for part in (getattr(content, "parts", None) or []):
                inline = getattr(part, "inline_data", None)
                if inline and getattr(inline, "data", None):
                    raw_img = inline.data
                    if isinstance(raw_img, str):
                        raw_img = base64.b64decode(raw_img)
                    sz = _write_bytes_atomic(bytes(raw_img), out_path)
                    if sz > 1000:
                        return True, out_path
        return False, "Gemini Image không trả về ảnh đầu ra"
    except Exception as ex:
        return False, str(ex)


# ── Kiểm tra kết nối (Test Connection cho Modal Cài đặt) ────────────────────

def test_connection(config: dict, fallback_gemini_keys: Optional[list] = None) -> Tuple[bool, str]:
    """Kiểm tra xác thực và khả năng kết nối tới Vertex AI hoặc Gemini API."""
    cfg = normalize_config(config, fallback_gemini_keys)
    ok_cfg, err_cfg = validate_config(cfg, fallback_gemini_keys)
    if not ok_cfg:
        return False, err_cfg

    if cfg["provider"] == "vertex":
        model = cfg["vertex_model"]
        try:
            client, creds = _make_vertex_client(cfg)
            if creds is not None:
                from google.auth.transport.requests import Request as AuthRequest
                creds.refresh(AuthRequest())
                sa_email = getattr(creds, "service_account_email", None) or "ADC/OAuth2"
                token_ok = bool(getattr(creds, "token", None))
                if not token_ok:
                    return False, "Không lấy được OAuth2 access token từ Google Cloud."
                # Kiểm tra endpoint Vertex AI có phản hồi xác thực hợp lệ không
                url = (
                    f"https://{cfg['vertex_location']}-aiplatform.googleapis.com/v1/"
                    f"projects/{cfg['vertex_project_id']}/locations/{cfg['vertex_location']}/"
                    f"publishers/google/models/{model}"
                )
                r = requests.get(url, headers={"Authorization": f"Bearer {creds.token}"}, timeout=15)
                if r.status_code in (200, 404):
                    # Lưu ý: một số publisher model endpoint chỉ mở :predictLongRunning và trả 404 cho GET metadata,
                    # nhưng đã qua lớp xác thực OAuth2 + IAM của GCP (nếu sai quyền/project sẽ là 401/403).
                    note = f" (HTTP {r.status_code})" if r.status_code != 200 else " (Model sẵn sàng)"
                    return True, f"✅ Kết nối Vertex AI OK! Auth: {sa_email} · Project: {cfg['vertex_project_id']} · Region: {cfg['vertex_location']} · Model: {model}{note}"
                if r.status_code in (401, 403):
                    return False, f"❌ Lỗi quyền/xác thực Vertex AI (HTTP {r.status_code}): {r.text[:220]}"
                return True, f"✅ Token GCP hợp lệ ({sa_email}), phản hồi endpoint HTTP {r.status_code}."
            else:
                # Vertex AI Express API Key
                m = client.models.get(model=model)
                return True, f"✅ Kết nối Vertex AI Express OK! Model: {getattr(m, 'name', model)}"
        except Exception as ex:
            return False, f"❌ Lỗi kết nối Vertex AI: {ex}"

    # Gemini Developer API
    keys = cfg["gemini_api_keys"]
    model = cfg["gemini_model"]
    ok_count = 0
    model_found = False
    last_err = ""
    for k in keys[:5]:
        try:
            client = _make_gemini_client(k)
            try:
                client.models.get(model=model)
                model_found = True
                ok_count += 1
            except Exception as ex_m:
                # Nếu key hợp lệ nhưng model chưa được list ở models.get (vd interactions model), kiểm tra models.list()
                msg_m = str(ex_m).upper()
                if any(w in msg_m for w in ("API_KEY_INVALID", "API KEY NOT VALID", "401", "403")):
                    last_err = str(ex_m)
                    continue
                # Kiểm tra key bằng 1 lệnh list nhẹ
                it = iter(client.models.list(config={"page_size": 5}))
                next(it, None)
                ok_count += 1
                last_err = str(ex_m)
        except Exception as ex:
            last_err = str(ex)

    if ok_count > 0:
        if model_found:
            return True, f"✅ Kết nối Gemini API OK! ({ok_count}/{min(len(keys), 5)} key hợp lệ · Model '{model}' sẵn sàng)"
        return True, f"✅ Key Gemini hợp lệ ({ok_count}/{min(len(keys), 5)} key). Lưu ý: '{model}' chạy qua Interactions/Billing tier ({last_err[:120]})"
    return False, f"❌ Không có Gemini API Key nào kết nối thành công: {last_err[:220]}"
