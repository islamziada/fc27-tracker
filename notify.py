import os, urllib.request, urllib.parse
t=os.environ.get('TG_TOKEN','').strip(); c=os.environ.get('TG_CHAT','').strip()
p='data/alerts.txt'
if not (t and c): print('no telegram secrets, skip')
elif not os.path.exists(p) or not open(p).read().strip(): print('no new alerts')
else:
    txt='🔥 فرص سنايب PS5\n\n'+open(p).read()
    r=urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{t}/sendMessage',urllib.parse.urlencode({'chat_id':c,'text':txt[:4000]}).encode()),timeout=20)
    print('sent', r.status)
