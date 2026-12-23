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
        document.execCommand("insertText", false, "A beautiful white cat with blue eyes sitting on green grass");
    ''')
    time.sleep(1.5)
    
    # Inspect the arrow button
    btn_info = page.run_js('''
        let btns = Array.from(document.querySelectorAll('button')).map(b => ({
            text: b.innerText.trim(),
            aria: b.getAttribute('aria-label'),
            className: b.className,
            disabled: b.disabled,
            html: b.outerHTML.slice(0, 150)
        })).filter(b => b.text.includes('arrow') || (b.aria && b.aria.toLowerCase().includes('tạo')) || (b.aria && b.aria.toLowerCase().includes('generate')) || b.html.includes('arrow_forward'));
        return btns;
    ''')
    print('Found buttons:', json.dumps(btn_info, indent=2))
    
    # Click the actual enabled button using real mouse click
    click_res = page.run_js('''
        let btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('arrow_forward') && !b.disabled);
        if (btn) {
            btn.click();
            return { clicked: true, html: btn.outerHTML.slice(0, 100) };
        }
        return { clicked: false };
    ''')
    print('Click result:', click_res)
    
    # Wait and observe
    for i in range(15):
        time.sleep(1)
        alerts = page.run_js('''
            let a = Array.from(document.querySelectorAll('[role="alert"], [role="status"], .snack-bar, mat-snack-bar-container, toast')).map(e => e.innerText.trim()).filter(Boolean);
            return a;
        ''')
        if alerts:
            print(f'[{i+1}s] ALERT:', alerts)
            
    page.get_screenshot(path='after_real_click.png')
    print('Saved after_real_click.png!')

pool.stop_all()
FB.stop()
