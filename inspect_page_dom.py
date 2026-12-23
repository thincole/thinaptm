import recaptcha_farm as RF
import flow_bridge as FB
import json
import time
import sys
try: sys.stdout.reconfigure(encoding='utf-8')
except: pass

acc = json.load(open('accounts.json', encoding='utf-8'))[0]
FB.start()
pool = RF.get_extension_pool()
pool.set_proxy_resolver(lambda em: acc['proxy'])
pool.start_account(acc['email'], acc['cookie'], acc['flow_project_id'])
page = pool._pages[acc['email']]
time.sleep(4)

dialog_info = page.run_js("""
    let text = document.body.innerText;
    let buttons = Array.from(document.querySelectorAll('button')).map(b => b.innerText.trim()).filter(Boolean);
    let dialogs = Array.from(document.querySelectorAll('[role="dialog"], modal, .modal')).map(d => d.innerText.trim());
    return {
        url: window.location.href,
        text_snippet: text.substring(0, 1000),
        buttons: buttons.slice(0, 30),
        dialogs: dialogs
    };
""")
print(json.dumps(dialog_info, indent=2, ensure_ascii=False))

pool.stop_all()
FB.stop()
