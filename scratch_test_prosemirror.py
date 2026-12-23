import recaptcha_farm as RF
import flow_bridge as FB
import json, time

with open('accounts.json', 'r', encoding='utf-8') as f:
    accs = json.load(f)
acc = accs[0]

FB.start()
pool = RF.get_extension_pool()
pool.set_proxy_resolver(lambda em: acc.get('proxy'))
pool.start_account(acc['email'], acc['cookie'], acc.get('flow_project_id'))
page = pool._pages.get(acc['email'])
time.sleep(5)

# Tìm ô ProseMirror
pm = page.ele('.ProseMirror')
print('ProseMirror found:', pm)
if pm:
    pm.click()
    time.sleep(0.5)
    # Clear and type
    page.run_js('''
        let el = document.querySelector(".ProseMirror");
        el.focus();
        document.execCommand("selectAll", false, null);
        document.execCommand("insertText", false, "A cute tiny kitten running on grass in sunset");
    ''')
    time.sleep(1)
    page.get_screenshot(path='pm_typed.png')
    print('Typed prompt into ProseMirror! Saved pm_typed.png')
    
    # Click submit arrow
    send_btn = page.ele('text:arrow_forward') or page.ele('tag:button@@aria-label:Tạo') or page.ele('tag:button@@aria-label:Generate')
    if send_btn:
        print('Found send button! Clicking...')
        page.run_js('arguments[0].click();', send_btn)
        for i in range(12):
            time.sleep(1)
            alerts = page.run_js('''
                return Array.from(document.querySelectorAll('[role="alert"], [role="status"], .snack-bar, toast, .error, mat-snack-bar-container')).map(e => e.innerText.trim()).filter(Boolean);
            ''')
            if alerts:
                print(f'[{i+1}s] Alert found:', alerts)
        page.get_screenshot(path='after_pm_send.png')
        print('Saved after_pm_send.png!')
    else:
        print('Send button not found!')

pool.stop_all()
FB.stop()
