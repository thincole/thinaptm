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
time.sleep(6)

info = page.run_js('''
    let cfg = window.___grecaptcha_cfg || {};
    let clients = cfg.clients || {};
    let client_keys = [];
    for (let k in clients) {
        if (clients[k] && clients[k].sitekey) client_keys.push({id: k, sitekey: clients[k].sitekey});
    }
    let scripts = Array.from(document.querySelectorAll('script')).map(s => s.src).filter(s => s.includes('recaptcha'));
    let fk_hijack = window.__fk_hijack ? {
        has_pristine: typeof window.__fk_hijack.pristine === 'function',
        trapped: window.__fk_hijack.trapped,
        source: window.__fk_hijack.source
    } : null;
    return { client_keys, scripts, fk_hijack };
''')

print('INFO:', json.dumps(info, indent=2))

# Thử gọi mint trực tiếp trong console
test_token = page.run_js('''
    return (async () => {
        try {
            let key = (window.___grecaptcha_cfg?.clients && Object.values(window.___grecaptcha_cfg.clients)[0]?.sitekey) || '6LdsFiUsAAAAAIjVDZcuLhaHiDn5nnHVXVRQGeMV';
            let p = window.__fk_hijack?.pristine;
            if (p) {
                let tok = await p(key, { action: 'VIDEO_GENERATION' });
                return { success: true, length: tok?.length, preview: tok?.slice(0, 50) };
            }
            return { error: 'no pristine' };
        } catch(e) {
            return { error: e.message };
        }
    })();
''')
print('TEST MINT:', test_token)

pool.stop_all()
FB.stop()
