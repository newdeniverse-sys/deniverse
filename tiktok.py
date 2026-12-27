#!/usr/bin/env python3
"""Son üretilen Shorts'u TikTok'a da gönderir (TikTok Content Posting API, Direct Post, dosya yükleme).
Ortam: TT_CLIENT_KEY, TT_CLIENT_SECRET ; refresh token TT_REFRESH_TOKEN sırrında ya da repoda şifreli
tiktok_jeton.enc dosyasında (TT_CLIENT_SECRET ile AES-256 şifreli) durur ; isteğe bağlı TT_GIZLILIK (varsayılan PUBLIC_TO_EVERYONE)
İlk yetki: python tiktok.py yetki KOD  (tiktok_yetki.yml iş akışı bunu yapar ve şifreli dosyayı kaydeder)
Anahtarlar yoksa sessizce atlar. Hata verirse YouTube akışını etkilemez (workflow'da continue-on-error).
Not: TikTok, denetimden (audit) geçmemiş uygulamaların yalnızca gizli (SELF_ONLY) paylaşım yapmasına izin verir.
Denetim bitene kadar Actions değişkeni TT_GIZLILIK=SELF_ONLY yapılmalı."""
import os, sys, json, time, pathlib, subprocess, requests
KOK=pathlib.Path(__file__).resolve().parent
A='https://open.tiktokapis.com/v2/'
JETON=KOK/'tiktok_jeton.enc'
def _ssl(arg,veri):
    r=subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-salt','-a','-A',*arg,'-pass','env:TT_CLIENT_SECRET'],input=veri,capture_output=True,text=True)
    if r.returncode: sys.exit('TikTok jeton dosyası işlenemedi: '+r.stderr[:200])
    return r.stdout
def sakla(t,gonder=False):
    """Refresh token'ı TT_CLIENT_SECRET ile şifreleyip repoya yazar (herkese açık repoda düz metin durmaz)."""
    JETON.write_text(_ssl([],t)+'\n',encoding='utf-8')
    if gonder:      # token yenilendiyse kaydı main'e gönder (başarısız olursa eski token bir süre daha geçerli)
        g=lambda *a: subprocess.run(['git',*a],cwd=KOK,capture_output=True)
        g('config','user.name','video-bot'); g('config','user.email','bot@users.noreply.github.com')
        g('add',JETON.name); g('commit','-m','tiktok jetonu yenilendi'); g('pull','--rebase'); g('push')
def yenileme():
    if os.getenv('TT_REFRESH_TOKEN'): return os.environ['TT_REFRESH_TOKEN']
    if JETON.exists(): return _ssl(['-d'],JETON.read_text(encoding='utf-8').strip()+'\n').strip()
    return ''
def istek(veri):
    r=requests.post(A+'oauth/token/',timeout=60,headers={'Content-Type':'application/x-www-form-urlencoded'},data={
        'client_key':os.environ['TT_CLIENT_KEY'],'client_secret':os.environ['TT_CLIENT_SECRET'],**veri})
    j=r.json()
    if not r.ok or 'access_token' not in j: sys.exit(f'TikTok yetkisi alınamadı ({r.status_code}): {j.get("error")} {j.get("error_description")}')
    return j
def jeton():
    eski=yenileme(); j=istek({'grant_type':'refresh_token','refresh_token':eski})
    if j.get('refresh_token') and j['refresh_token']!=eski:
        if os.getenv('TT_REFRESH_TOKEN'): print('::warning::TikTok yeni bir refresh token verdi; TT_REFRESH_TOKEN sırrını silin, şifreli dosya kullanılacak.')
        sakla(j['refresh_token'],gonder=True)
    return j['access_token']
def yetki(kod):
    """Tek seferlik: TikTok'un verdiği yetki kodunu refresh token'a çevirip şifreli saklar. Gizli değer yazdırmaz."""
    from urllib.parse import unquote
    j=istek({'grant_type':'authorization_code','code':unquote(kod.strip()),'redirect_uri':'https://newdeniverse-sys.github.io/deniverse/'})
    sakla(j['refresh_token']); print('TikTok yetkisi alındı, şifreli jeton kaydedildi. Kapsam:',j.get('scope'))
def metin(ad):
    """Başlık + açıklama (görsel lisans atıfları dahil), TikTok sınırı 2200 karakter."""
    y=KOK/'cikti'/f'{ad}.yt.json'
    if y.exists():
        s=json.loads(y.read_text(encoding='utf-8')); t=s['title']+'\n\n'+s['description']
    else:
        k=json.loads((KOK/'konular'/f'{ad}.json').read_text(encoding='utf-8')); t=k['baslik']
    t=t.replace('#shorts','').replace('#Shorts','')
    return t[:2200]
def main():
    if not (os.getenv('TT_CLIENT_KEY') and os.getenv('TT_CLIENT_SECRET') and yenileme()):
        print('TikTok anahtarları yok, TikTok atlandı.'); return
    ad=(KOK/'cikti'/'son.txt').read_text(encoding='utf-8').strip(); video=KOK/'cikti'/f'{ad}.mp4'
    h={'Authorization':'Bearer '+jeton(),'Content-Type':'application/json; charset=UTF-8'}
    r=requests.post(A+'post/publish/creator_info/query/',headers=h,timeout=60); c=r.json().get('data',{})
    if not r.ok: sys.exit(f'TikTok hesap bilgisi alınamadı ({r.status_code}): {r.text[:300]}')
    secenek=c.get('privacy_level_options') or []
    gizlilik=os.getenv('TT_GIZLILIK') or 'PUBLIC_TO_EVERYONE'
    if secenek and gizlilik not in secenek: sys.exit(f'TikTok gizlilik seçeneği {gizlilik} izinli değil; izinliler: {secenek}')
    boyut=video.stat().st_size
    r=requests.post(A+'post/publish/video/init/',headers=h,timeout=60,json={
        'post_info':{'title':metin(ad),'privacy_level':gizlilik,'disable_duet':False,'disable_comment':False,'disable_stitch':False},
        'source_info':{'source':'FILE_UPLOAD','video_size':boyut,'chunk_size':boyut,'total_chunk_count':1}})
    j=r.json()
    if not r.ok or j.get('error',{}).get('code') not in (None,'ok'): sys.exit(f'TikTok yükleme başlatılamadı ({r.status_code}): {str(j)[:400]}')
    url=j['data']['upload_url']; pid=j['data']['publish_id']
    r=requests.put(url,data=video.read_bytes(),timeout=900,headers={'Content-Type':'video/mp4','Content-Length':str(boyut),
        'Content-Range':f'bytes 0-{boyut-1}/{boyut}'})
    if not r.ok: sys.exit(f'TikTok dosya yüklenemedi ({r.status_code}): {r.text[:300]}')
    for i in range(20):      # TikTok videoyu işleyip yayınlar
        time.sleep(15)
        d=requests.post(A+'post/publish/status/fetch/',headers=h,timeout=60,json={'publish_id':pid}).json().get('data',{})
        durum=d.get('status'); print('TikTok durumu:',durum,flush=True)
        if durum=='PUBLISH_COMPLETE': print('TikTok yayınlandı:',ad); return
        if durum=='FAILED': sys.exit('TikTok yayını başarısız: '+str(d.get('fail_reason')))
    print('::warning::TikTok yayını henüz tamamlanmadı; TikTok uygulamasından kontrol edin.')
if __name__=='__main__':
    yetki(sys.argv[2]) if sys.argv[1:2]==['yetki'] else main()
