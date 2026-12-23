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

# Tìm ô input
input_box = page.ele('tag:textarea') or page.ele('@placeholder^Bạn muốn tạo')
print('Input box element:', input_box)
if input_box:
    input_box.click()
    time.sleep(0.5)
    input_box.input("A cute small golden retriever puppy running happily on green grass")
    time.sleep(1)
    page.get_screenshot(path='after_typed.png')
    print('Saved after_typed.png!')
    
    # Tìm nút arrow_forward
    btn = page.ele('text:arrow_forward') or page.ele('tag:button@@aria-label:Tạo')
    print('Button element:', btn)
    if btn:
        btn.click()
        print('Clicked button!')
        time.sleep(3)
        page.get_screenshot(path='after_clicked.png')
        print('Saved after_clicked.png!')

pool.stop_all()
FB.stop()
