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

# Find the help link
link = page.run_js('''
    let a = Array.from(document.querySelectorAll('a')).find(x => x.innerText.includes('Trung tâm trợ giúp') || x.innerText.includes('Help'));
    return a ? { text: a.innerText, href: a.href } : null;
''')
print('Help link:', link)

pool.stop_all()
FB.stop()
