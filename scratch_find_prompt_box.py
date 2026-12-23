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

# Inspect all input-like elements
elements = page.run_js('''
    let els = Array.from(document.querySelectorAll('input, [contenteditable="true"], [role="textbox"], textarea')).map(e => ({
        tag: e.tagName,
        id: e.id,
        className: e.className,
        placeholder: e.placeholder || e.getAttribute('placeholder') || e.getAttribute('aria-label'),
        contenteditable: e.getAttribute('contenteditable'),
        visible: e.offsetParent !== null
    }));
    return els;
''')

print('Input-like elements:', json.dumps(elements, indent=2))

pool.stop_all()
FB.stop()
