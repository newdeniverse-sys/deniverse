#!/usr/bin/env python3
"""Son üretilen videoyu başlık, açıklama, etiket ve hashtag ile YouTube'a yükler.
Ortam: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN ; isteğe bağlı YT_GIZLILIK (private|unlisted|public)"""
import os, re, sys, json, time, pathlib, requests
import otomatik, kapak, medya
KOK=pathlib.Path(__file__).resolve().parent
def temiz(s): return ' '.join(str(s).replace('<','').replace('>','').split())
def kirp(s,n):
    return s if len(s)<=n else s[:n].rsplit(' ',1)[0]
def bilgi(k):
    s=bilgi_yaz(k)
    if k.get('seri') and k.get('no'):          # "Soru? | Seri #3"
        ek=f" | {k['seri']} #{k['no']}"; s['title']=kirp(s['title'],100-len(ek))+ek
    return s
def bilgi_yaz(k):
    metin=' '.join(s['metin'] for s in [k['kanca'],*k['sahneler'],k['kapanis']])
    try:
        y=k.get('yt')
        if y:      # ekipçe elle yazılmış ve kaynaktan doğrulanmış bilgi: yapay zekâ çağrısı gerekmez
            m={**y,'hashtagler':[k.get('seri','bilgi'),*y['etiketler'][:3]],'aciklama':y['aciklama']+(f"\n\nBilgi kaynağı: {y['kaynaklar']}" if y.get('kaynaklar') else '')}
        else: m=otomatik.gemini(f'''Aşağıdaki Türkçe YouTube Shorts videosu için SEO bilgisi yaz. Konu: {k['baslik']}
Metin: {metin}
Yalnızca JSON döndür: {{"baslik":"en çok 70 karakter, merak uyandıran, yanıltıcı olmayan, ana arama kelimesi başta",
"aciklama":"ilk cümlesinde ana arama kelimesi geçen 3-5 cümle, sonda yorum sorusu",
"yorum":"kanal sahibinin videonun altına yazacağı ilk yorum: konuya özgü tek bir soru, ardından doğal bir takip çağrısı; 1-3 emoji, en çok 230 karakter, hashtag ve bağlantı yok","etiketler":["10-15 arama ifadesi"],"hashtagler":["#... 3-5 adet"],
"kapak":{{"rozet":"tek çarpıcı kelime, ünlemli","ust":"küçük resimdeki patlayıcı ifadenin ilk satırı, en çok 12 karakter",
"vurgu":"ikinci satır, en çok 14 karakter","alt":"içeriği anlatan başlık, en çok 24 karakter","serit":"merak uyandıran kısa not, en çok 28 karakter"}}}}
Metinde olmayan bilgi ekleme.''')
        baslik=temiz(m['baslik']); aciklama=str(m['aciklama']).replace('<','').replace('>','').strip()
        etiket=[temiz(e).replace(',','') for e in m['etiketler']]; hs=['#'+re.sub(r'\W','',str(h)) for h in m['hashtagler']]
        kp=m.get('kapak') if isinstance(m.get('kapak'),dict) else {}
        yorum=temiz(m.get('yorum',''))[:300]
        assert baslik and aciklama
    except (Exception,SystemExit) as e:
        print('SEO üretilemedi, varsayılan kullanılıyor:',type(e).__name__)
        baslik=k['baslik']; aciklama=k.get('aciklama',k['baslik']); etiket=[k['baslik']]; hs=['#bilgi','#keşfet']; kp={}; yorum=''
    yorum=yorum or 'Sence en şaşırtıcı olanı hangisiydi? 🤔 Yorumlara yaz 👇 Daha fazlası için takip et! 🌍'
    hs=[h for h in dict.fromkeys(hs) if len(h)>1 and h.lower()!='#shorts'][:5]
    sec=[]; toplam=0
    for e in etiket:
        toplam+=len(e)+3
        if e and toplam<=450: sec.append(e)
    kuyruk='\n\n'+' '.join(hs)
    kn=medya.kunye(k)
    if kn: kuyruk+='\n\n'+kn
    # YouTube sınırı 5000 bayt: kaynak listesi korunur, gerekirse açıklama metni kısalır
    aciklama=aciklama.encode()[:max(200,4950-len(kuyruk.encode()))].decode('utf-8','ignore')+kuyruk
    return {'kapak':kp,'yorum':yorum,'title':kirp(baslik,100),'description':aciklama,'tags':sec,'categoryId':'27','defaultLanguage':'tr','defaultAudioLanguage':'tr'}
def paketle(k,ad):
    """Videonun yanına başlık/açıklama (.txt, .yt.json) ve küçük resim (.jpg) koyar."""
    c=KOK/'cikti'; s=bilgi(k); y=s.pop('kapak'); yorum=s.pop('yorum')
    (c/f'{ad}.yorum.txt').write_text(yorum,encoding='utf-8')
    (c/f'{ad}.yt.json').write_text(json.dumps(s,ensure_ascii=False,indent=1),encoding='utf-8')
    (c/f'{ad}.txt').write_text(f"BAŞLIK:\n{s['title']}\n\nAÇIKLAMA:\n{s['description']}\n\nETİKETLER:\n{', '.join(s['tags'])}\n",encoding='utf-8')
    kapak.uret(k,y,c/f'{ad}.mp4',c/f'{ad}.jpg')
    print('Paket hazır:',s['title'],flush=True)
def dene(fonk,deneme=3,bekle=20):
    """Geçici ağ/sunucu hatalarında (bağlantı kopması, 5xx, 429) yeniden dener."""
    r=None
    for i in range(deneme):
        try:
            r=fonk()
            if r.status_code<500 and r.status_code!=429: return r
            print(f'::warning::Geçici hata ({r.status_code}), yeniden deneniyor {i+1}/{deneme}',flush=True)
        except requests.RequestException as e:
            if i==deneme-1: raise
            print(f'::warning::Ağ hatası ({type(e).__name__}), yeniden deneniyor {i+1}/{deneme}',flush=True)
        if i<deneme-1: time.sleep(bekle*(i+1))
    return r
def kucuk_resim(kimlik,dosya,erisim):
    r=requests.post('https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media&videoId='+kimlik,timeout=120,
        headers={'Authorization':'Bearer '+erisim,'Content-Type':'image/jpeg'},data=dosya.read_bytes())
    if r.ok: print('Küçük resim yüklendi.')
    else: print(f'::warning::Küçük resim yüklenemedi ({r.status_code}). Kanal telefonla doğrulanmış olmalı (youtube.com/verify). Dosya çıktılarda: {dosya.name}\n{r.text[:300]}')
def jeton():
    r=dene(lambda: requests.post('https://oauth2.googleapis.com/token',timeout=60,data={'client_id':os.environ['YT_CLIENT_ID'],
        'client_secret':os.environ['YT_CLIENT_SECRET'],'refresh_token':os.environ['YT_REFRESH_TOKEN'],'grant_type':'refresh_token'}))
    if not r.ok: sys.exit(f'YouTube yetkisi alınamadı ({r.status_code}): {r.json().get("error")}')
    return r.json()['access_token']
def yorum_yaz(kimlik,metin):
    """Videonun altına kanal sahibi olarak ilk yorumu yazar. (Sabitleme API ile yapılamaz; elle sabitlenir.) Başarılıysa True."""
    try:
        r=requests.post('https://www.googleapis.com/youtube/v3/commentThreads?part=snippet',timeout=60,
            headers={'Authorization':'Bearer '+jeton()},json={'snippet':{'videoId':kimlik,'topLevelComment':{'snippet':{'textOriginal':metin}}}})
    except (requests.RequestException,SystemExit) as e: print('::warning::Yorum yazılamadı:',type(e).__name__); return False
    if r.ok: print('İlk yorum yazıldı.'); return True
    print(f'::warning::Yorum yazılamadı ({r.status_code}): {r.text[:200]}'); return False
def listeye_ekle(kimlik,seri):
    """Videoyu serinin oynatma listesine ekler; liste yoksa açar. Hata olursa yayını etkilemez."""
    try:
        h={'Authorization':'Bearer '+jeton()}; u='https://www.googleapis.com/youtube/v3/'
        r=requests.get(u+'playlists?part=snippet&mine=true&maxResults=50',headers=h,timeout=60); r.raise_for_status()
        pid=next((p['id'] for p in r.json().get('items',[]) if p['snippet']['title']==seri),None)
        if not pid:
            r=requests.post(u+'playlists?part=snippet,status',headers=h,timeout=60,json={'snippet':{'title':seri,'defaultLanguage':'tr'},'status':{'privacyStatus':'public'}}); r.raise_for_status(); pid=r.json()['id']
        for i in range(4):
            r=requests.post(u+'playlistItems?part=snippet',headers=h,timeout=60,json={'snippet':{'playlistId':pid,'resourceId':{'kind':'youtube#video','videoId':kimlik}}})
            if r.status_code!=409: break
            time.sleep(10*(i+1))      # yeni açılan liste kısa süre 409 verebiliyor
        r.raise_for_status()
        print('Oynatma listesine eklendi:',seri); return 'https://www.youtube.com/playlist?list='+pid
    except (requests.RequestException,KeyError,ValueError,SystemExit) as e: print('::warning::Oynatma listesine eklenemedi:',type(e).__name__,str(e)[:150]); return ''
def yukle(video,snippet,gizlilik,resim=None,yuklenince=None):
    h={'Authorization':'Bearer '+jeton(),'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(video.stat().st_size)}
    r=dene(lambda: requests.post('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',headers=h,timeout=60,
        json={'snippet':snippet,'status':{'privacyStatus':gizlilik,'selfDeclaredMadeForKids':False}}))
    if not r.ok: sys.exit(f'Yükleme başlatılamadı ({r.status_code}): {r.text[:500]}')
    oturum=r.headers['Location']
    def koy():
        with video.open('rb') as f: return requests.put(oturum,data=f,headers={'Authorization':h['Authorization'],'Content-Type':'video/mp4'},timeout=900)
    r=dene(koy,deneme=2,bekle=30)
    if not r.ok: sys.exit(f'Yükleme hatası ({r.status_code}): {r.text[:500]}')
    v=r.json()
    if yuklenince: yuklenince(v['id'])
    if resim and resim.exists():
        # Shorts'ta kapak, video işlenmeden gönderilirse uygulanmayabiliyor: bekleyip iki kez gönder.
        for dakika in (6,8):
            print(f'Video işlenmesi için {dakika} dakika bekleniyor...',flush=True); time.sleep(dakika*60)
            try: kucuk_resim(v['id'],resim,h['Authorization'].split()[1])
            except requests.RequestException as e: print('::warning::Küçük resim yüklenemedi:',type(e).__name__)
    return v
def main():
    if not os.getenv('YT_REFRESH_TOKEN'): print('YouTube anahtarları yok, yükleme atlandı.'); return
    son=KOK/'cikti'/'son.txt'; yol=KOK/'konular'/(son.read_text(encoding='utf-8').strip()+'.json')
    k=json.loads(yol.read_text(encoding='utf-8')); video=KOK/'cikti'/(yol.stem+'.mp4')
    hazir=KOK/'cikti'/(yol.stem+'.yt.json')
    if not hazir.exists(): paketle(k,yol.stem)
    s=json.loads(hazir.read_text(encoding='utf-8'))
    yf=KOK/'cikti'/(yol.stem+'.yorum.txt'); yorum=yf.read_text(encoding='utf-8').strip() if yf.exists() else ''
    durum={'ok':False}
    def hemen(kimlik):      # izleyici videoyu gördüğünde ilk yorum hazır olsun
        print('Yüklendi:',s['title'],'| https://youtu.be/'+kimlik,flush=True)
        if k.get('seri'): listeye_ekle(kimlik,k['seri'])
        if yorum: time.sleep(90); durum['ok']=yorum_yaz(kimlik,yorum)      # yayından ~1,5 dakika sonra
    v=yukle(video,s,os.getenv('YT_GIZLILIK') or 'private',KOK/'cikti'/(yol.stem+'.jpg'),hemen)
    link='https://youtu.be/'+v['id']; ok=durum['ok'] or (yorum_yaz(v['id'],yorum) if yorum else False)   # ilk deneme olmadıysa bekleme sonrası bir kez daha
    msg=f"✅ Video yüklendi: {s['title']}\n{link}\n"+("💬 İlk yorum yazıldı. Sabitle: Yorumlar → ⋮ → Sabitle" if ok else f"💬 Yorum otomatik yazılamadı. Şunu yapıştırıp sabitle:\n{yorum}")
    kf=KOK/'cikti'/'kalite.txt'
    if kf.exists(): msg+='\n'+kf.read_text(encoding='utf-8')
    (KOK/'cikti'/'bildirim.txt').write_text(msg,encoding='utf-8')
if __name__=='__main__': main()
