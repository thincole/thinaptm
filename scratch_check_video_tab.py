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

# Click model button to open popup
model_btn = page.ele('text:Nano Banana')
if model_btn:
    page.run_js('arguments[0].click();', model_btn)
    time.sleep(1)
    
    # Click Video tab in popup
    vid_tab = page.ele('text:Video')
    if vid_tab:
        print('Found Video tab! Clicking...')
        page.run_js('arguments[0].click();', vid_tab)
        time.sleep(1)
        page.get_screenshot(path='video_menu.png')
        print('Saved video_menu.png!')
        
        # Click the model dropdown inside Video tab
        dropdown = page.ele('tag:button@@aria-haspopup:menu') or page.ele('.mat-select') or page.ele('tag:div@@role:combobox')
        # Let's inspect all text inside popup
        popup_text = page.run_js('''
            let popup = document.querySelector('[role="dialog"], .mat-dialog-container, .cdk-overlay-pane');
            return popup ? popup.innerText : document.body.innerText;
        ''')
        print('Popup text after clicking Video:\n', popup_text)

pool.stop_all()
FB.stop()
