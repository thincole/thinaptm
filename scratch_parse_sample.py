import re

with open('project_media_sample.txt', 'r', encoding='utf-8') as f:
    text = f.read()

models = set(re.findall(r'(veo[A-Za-z0-9_]+|abra[A-Za-z0-9_]+|omni[A-Za-z0-9_]+)', text))
print('Models found in project media:', models)

prompts = re.findall(r'\"([^\"]{15,100})\"', text)
for p in prompts[:15]:
    if any(k in p.lower() for k in ['video', 'product', 'review', 'ad', 'quảng cáo', 'tvc', 'tạo']):
        print('Prompt sample:', p)
