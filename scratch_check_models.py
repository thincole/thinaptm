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

# Click on the model pill button
model_btn = page.ele('text:Nano Banana') or page.ele('tag:button@@aria-label:Mô hình') or page.ele('tag:button@@aria-label:Model')
if model_btn:
    print('Found model button! Clicking...')
    page.run_js('arguments[0].click();', model_btn)
    time.sleep(2)
    page.get_screenshot(path='model_menu.png')
    options = page.run_js('''
        let items = Array.from(document.querySelectorAll('[role="menuitem"], [role="option"], mat-option, .mat-menu-item, li')).map(e => e.innerText.trim()).filter(Boolean);
        return items;
    ''')
    print('Model menu items:', options)
else:
    print('Model button not found!')

pool.stop_all()
FB.stop()
