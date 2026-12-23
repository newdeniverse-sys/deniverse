"""Telegram'a kısa bildirim gönderir. Kullanım: python bildir.py basari|hata  (token yoksa sessizce geçer)"""
import os, sys, json, pathlib, urllib.request, urllib.parse
tur=sys.argv[1] if len(sys.argv)>1 else 'basari'
tok=os.environ.get('TELEGRAM_BOT_TOKEN'); sohbet=os.environ.get('TELEGRAM_CHAT_ID')
if not tok or not sohbet: print('Telegram ayarlı değil, bildirim atlandı'); sys.exit(0)
run=f"https://github.com/{os.environ.get('GITHUB_REPOSITORY','')}/actions/runs/{os.environ.get('GITHUB_RUN_ID','')}"
ozel=sys.argv[2] if len(sys.argv)>2 else None
if ozel: msg=ozel
elif tur=='hata':
    msg='❌ Video üretimi/yüklemesi HATA verdi.\nGünlük: '+run+'\nVideo üretildi ama yüklenemediyse: Actions → kurtar → Run workflow → numara: '+os.environ.get('GITHUB_RUN_ID','')
    kf=pathlib.Path('cikti/kalite.txt')
    if kf.exists(): msg+='\n'+kf.read_text(encoding='utf-8')
else:
    baslik=''
    try:
        ad=pathlib.Path('cikti/son.txt').read_text(encoding='utf-8').strip()
        baslik=json.loads(pathlib.Path(f'cikti/{ad}.yt.json').read_text(encoding='utf-8')).get('baslik','')
    except Exception: pass
    bf=pathlib.Path('cikti/bildirim.txt')
    msg=bf.read_text(encoding='utf-8') if bf.exists() else '✅ Video yüklendi.'+(f'\n{baslik}' if baslik else '')+'\nKanalı kontrol et: https://studio.youtube.com'
try:
    veri=urllib.parse.urlencode({'chat_id':sohbet,'text':msg,'disable_web_page_preview':'true'}).encode()
    urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendMessage',data=veri),timeout=20)
    print('Telegram bildirimi gönderildi')
except Exception as e: print('Telegram hatası:',e)
