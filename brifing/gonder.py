"""Şifreli brifingi çözer, YouTube kanal özetini ekler, Orus sesiyle seslendirir, Telegram'a yollar.
Metnin içeriğini asla yazdırmaz (depo ve günlükler herkese açık)."""
import os, re, base64, subprocess, datetime, requests
SES='tr-TR-Chirp3-HD-Orus'; HIZ=1.0
tok=os.environ['TELEGRAM_BOT_TOKEN']; sohbet=os.environ['TELEGRAM_CHAT_ID']
def tg_mesaj(t):
    for i in range(0,len(t),3900):
        requests.post(f'https://api.telegram.org/bot{tok}/sendMessage',timeout=30,
                      data={'chat_id':sohbet,'text':t[i:i+3900],'disable_web_page_preview':'true'})
# 1) çöz
if not os.environ.get('BRIFING_SIFRE'):
    tg_mesaj('⚠️ Sabah brifingi: BRIFING_SIFRE secret\'ı GitHub\'a eklenmemiş.'); raise SystemExit(1)
p=subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-a','-A',
                  '-in','brifing/metin.enc','-pass','env:BRIFING_SIFRE'],capture_output=True)
if p.returncode: tg_mesaj('⚠️ Sabah brifingi çözülemedi (şifre uyuşmuyor olabilir).'); raise SystemExit(1)
metin=p.stdout.decode('utf-8').strip()
# 2) kanal özeti
def kanal():
    try:
        r=requests.post('https://oauth2.googleapis.com/token',timeout=30,data={'client_id':os.environ['YT_CLIENT_ID'].strip(),
            'client_secret':os.environ['YT_CLIENT_SECRET'].strip(),'refresh_token':os.environ['YT_REFRESH_TOKEN'].strip(),
            'grant_type':'refresh_token'}); r.raise_for_status(); h={'Authorization':'Bearer '+r.json()['access_token']}
        c=requests.get('https://www.googleapis.com/youtube/v3/channels',headers=h,timeout=30,
            params={'part':'statistics,contentDetails','mine':'true'}).json()['items'][0]
        st=c['statistics']; yuk=c['contentDetails']['relatedPlaylists']['uploads']
        pl=requests.get('https://www.googleapis.com/youtube/v3/playlistItems',headers=h,timeout=30,
            params={'part':'snippet','playlistId':yuk,'maxResults':10}).json().get('items',[])
        sinir=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(hours=30)
        dun=[x['snippet']['title'] for x in pl if datetime.datetime.fromisoformat(x['snippet']['publishedAt'].replace('Z','+00:00'))>sinir]
        s=f"Deniverse kanalında şu an {int(st.get('subscriberCount',0)):,} abone ve toplam {int(st.get('viewCount',0)):,} izlenme var.".replace(',','.')
        if dun: s+=f" Son bir günde {len(dun)} video yüklendi: "+'; '.join(dun)+'.'
        return s
    except Exception as e:
        print('Kanal bilgisi alınamadı:',type(e).__name__); return ''
k=kanal()
metin=metin.replace('[[KANAL]]',k).strip() if '[[KANAL]]' in metin else (metin+('\n\n'+k if k else ''))
metin=re.sub(r'\n{3,}','\n\n',metin)
# 3) seslendir (parça parça, MP3 parçaları uç uca eklenir)
def parcala(t,lim=1400):
    cumleler=re.split(r'(?<=[.!?…])\s+',t); out=[''] 
    for c in cumleler:
        if len(out[-1])+len(c)+1>lim and out[-1]: out.append('')
        out[-1]+=(' ' if out[-1] else '')+c
    return [x for x in out if x.strip()]
mp3=b''
try:
    for parca in parcala(metin):
        r=requests.post('https://texttospeech.googleapis.com/v1/text:synthesize',timeout=90,
            headers={'X-Goog-Api-Key':os.environ['GOOGLE_TTS_API_KEY']},
            json={'input':{'text':parca},'voice':{'languageCode':'tr-TR','name':SES},
                  'audioConfig':{'audioEncoding':'MP3','speakingRate':HIZ}})
        if not r.ok: raise RuntimeError(f'TTS {r.status_code}')
        mp3+=base64.b64decode(r.json()['audioContent'])
except Exception as e:
    print('Seslendirme hatası:',e); mp3=b''
gun=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3))).strftime('%d.%m.%Y')
if mp3:
    t=requests.post(f'https://api.telegram.org/bot{tok}/sendAudio',timeout=120,
        data={'chat_id':sohbet,'title':f'Sabah brifingi {gun}','performer':'Claude · Orus','caption':f'☀️ Sabah brifingi – {gun}'},
        files={'audio':(f'brifing_{gun}.mp3',mp3,'audio/mpeg')})
    print('Ses gönderildi' if t.ok else f'Telegram ses hatası {t.status_code}')
else:
    tg_mesaj('⚠️ Seslendirme yapılamadı, brifing yazılı olarak aşağıda.')
tg_mesaj(f'📝 Sabah brifingi – {gun}\n\n'+metin)
print('Metin gönderildi')
