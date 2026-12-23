/**
 * Content script — cầu nối giữa background.js (ISOLATED world) và injected.js (MAIN world).
 *
 * MỌI script trong MAIN world (hijack_bypass.js, recaptcha_enterprise.js,
 * recaptcha__en.js, injected.js) hiện được nạp qua manifest.json content_scripts
 * với "world": "MAIN" — vượt qua hoàn toàn Trusted Types CSP của Google Flow.
 * KHÔNG dùng document.createElement('script') nữa.
 *
 * Đồng thời duy trì các tính năng đặc thù của ThinAPTM:
 * 1. Đọc email tài khoản từ URL (?_tam_email=...) để gắn định danh chính xác cho WebSocket.
 * 2. Tự phát hiện Flow Project UUID từ URL (/project/<uuid>) và tự động bấm "Dự án mới" khi ở màn hình chính.
 * 3. Chuyển tiếp sự kiện GET_CAPTCHA / CAPTCHA_RESULT và TRPC_MEDIA_URLS.
 */

// --- Báo email tài khoản cho background.js (chỉ 1 lần, nếu URL có tham số) ---
try {
  const params = new URLSearchParams(window.location.search);
  const email = params.get('_tam_email');
  if (email) {
    chrome.runtime.sendMessage({ type: 'SET_ACCOUNT_EMAIL', email }).catch(() => {});
  }
} catch {}

// --- Tự phát hiện Flow project UUID từ URL tab + tự bấm "Dự án mới" nếu đang
// ở màn hình chính (chưa vào project nào) ---
(function () {
  const PROJECT_RE = /\/project\/([0-9a-fA-F-]{36})/;
  const NEW_PROJECT_RE = /dự án mới|du an moi|new project|nouveau projet|nuevo proyecto|neues projekt|新規プロジェクト|새 프로젝트|新项目/i;
  let lastProjectId = null;
  let clickAttempts = 0;
  const MAX_CLICK_ATTEMPTS = 6;

  function reportProjectId(pid) {
    if (!pid || pid === lastProjectId) return;
    lastProjectId = pid;
    clickAttempts = 0;
    chrome.runtime.sendMessage({ type: 'PROJECT_DETECTED', projectId: pid }).catch(() => {});
  }

  function findNewProjectButton() {
    const nodes = document.querySelectorAll('button, [role="button"], a, div, span');
    for (const el of nodes) {
      const text = (el.textContent || '').trim();
      if (text && text.length <= 40 && NEW_PROJECT_RE.test(text)) {
        return el;
      }
    }
    return null;
  }

  function tick() {
    const m = window.location.pathname.match(PROJECT_RE);
    if (m) {
      reportProjectId(m[1]);
      return;
    }
    if (clickAttempts >= MAX_CLICK_ATTEMPTS) return;
    const btn = findNewProjectButton();
    if (btn) {
      clickAttempts++;
      try { btn.click(); } catch {}
      if (clickAttempts >= MAX_CLICK_ATTEMPTS) {
        chrome.runtime.sendMessage({
          type: 'PROJECT_AUTOCREATE_FAILED',
          note: `Đã thử bấm "Dự án mới" ${MAX_CLICK_ATTEMPTS} lần nhưng URL không đổi sang /project/<uuid> — vào flow.google.com tự bấm tạo project thủ công 1 lần.`,
        }).catch(() => {});
      }
    }
  }

  try {
    chrome.storage.local.get(['accountEmail'], (data) => {
      if (data && data.accountEmail) {
        tick();
        setInterval(tick, 5000);
      }
    });
  } catch {}
})();

// --- Bridge giải reCAPTCHA giữa background và MAIN world ---
chrome.runtime.onMessage.addListener((msg, _, reply) => {
  if (msg.type !== 'GET_CAPTCHA') return;

  const { requestId, pageAction } = msg;

  const handler = (e) => {
    if (e.detail?.requestId === requestId) {
      window.removeEventListener('CAPTCHA_RESULT', handler);
      clearTimeout(timer);
      reply({ token: e.detail.token, error: e.detail.error });
    }
  };

  const timer = setTimeout(() => {
    window.removeEventListener('CAPTCHA_RESULT', handler);
    reply({ error: 'CONTENT_TIMEOUT' });
  }, 25000);

  window.addEventListener('CAPTCHA_RESULT', handler);

  window.dispatchEvent(new CustomEvent('GET_CAPTCHA', {
    detail: { requestId, pageAction },
  }));

  return true; // Giữ channel mở cho reply bất đồng bộ
});

// --- TRPC Media URL Monitor ---
window.addEventListener('TRPC_MEDIA_URLS', (e) => {
  const { url, body } = e.detail || {};
  if (!body) return;
  chrome.runtime.sendMessage({
    type: 'TRPC_MEDIA_URLS',
    trpcUrl: url,
    body,
  }).catch(() => {});
});
