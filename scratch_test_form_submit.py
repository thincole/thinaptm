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

# Type into ProseMirror
pm = page.ele('.ProseMirror')
if pm:
    pm.click()
    page.run_js('''
        let el = document.querySelector(".ProseMirror");
        el.focus();
        document.execCommand("selectAll", false, null);
        document.execCommand("insertText", false, "A cute puppy playing with a ball");
    ''')
    time.sleep(1)
    
    # Try finding the parent form and dispatching submit
    res = page.run_js('''
        let el = document.querySelector(".ProseMirror");
        let form = el.closest("form");
        if (form) {
            form.requestSubmit ? form.requestSubmit() : form.submit();
            return { submitted_form: true };
        }
        return { submitted_form: false };
    ''')
    print('Form submit result:', res)
    
    # Also simulate Enter key on ProseMirror
    pm.input('\n')
    print('Sent Enter key!')
    
    for i in range(10):
        time.sleep(1)
        alerts = page.run_js('''
            return Array.from(document.querySelectorAll('[role="alert"], [role="status"], .snack-bar, mat-snack-bar-container, toast')).map(e => e.innerText.trim()).filter(Boolean);
        ''')
        if alerts:
            print(f'[{i+1}s] Alert:', alerts)
            
    page.get_screenshot(path='after_form_submit.png')
    print('Saved after_form_submit.png!')

pool.stop_all()
FB.stop()
