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
    metin=' '.join(s['metin'] for s in [k['kanca'],*k['sahneler'],k['kapanis']])
    try:
        m=otomatik.gemini(f'''Aşağıdaki Türkçe YouTube Shorts videosu için SEO bilgisi yaz. Konu: {k['baslik']}
Metin: {metin}
Yalnızca JSON döndür: {{"baslik":"en çok 70 karakter, merak uyandıran, yanıltıcı olmayan, ana arama kelimesi başta",
"aciklama":"ilk cümlesinde ana arama kelimesi geçen 3-5 cümle, sonda yorum sorusu","etiketler":["10-15 arama ifadesi"],"hashtagler":["#... 3-5 adet"],
"kapak":{{"rozet":"tek çarpıcı kelime, ünlemli","ust":"küçük resimdeki patlayıcı ifadenin ilk satırı, en çok 12 karakter",
"vurgu":"ikinci satır, en çok 14 karakter","alt":"içeriği anlatan başlık, en çok 24 karakter","serit":"merak uyandıran kısa not, en çok 28 karakter"}}}}
Metinde olmayan bilgi ekleme.''')
        baslik=temiz(m['baslik']); aciklama=str(m['aciklama']).replace('<','').replace('>','').strip()
        etiket=[temiz(e).replace(',','') for e in m['etiketler']]; hs=['#'+re.sub(r'\W','',str(h)) for h in m['hashtagler']]
        kp=m.get('kapak') if isinstance(m.get('kapak'),dict) else {}
        assert baslik and aciklama
    except (Exception,SystemExit) as e:
        print('SEO üretilemedi, varsayılan kullanılıyor:',type(e).__name__)
        baslik=k['baslik']; aciklama=k.get('aciklama',k['baslik']); etiket=[k['baslik']]; hs=['#bilgi','#keşfet']; kp={}
    hs=[h for h in dict.fromkeys(['#shorts',*hs]) if len(h)>1][:6]
    sec=[]; toplam=0
    for e in etiket:
        toplam+=len(e)+3
        if e and toplam<=450: sec.append(e)
    kuyruk='\n\n'+' '.join(hs)+'\n\nSeslendirme yapay zekâ ile üretilmiştir.'
    kn=medya.kunye(k)
    if kn: kuyruk+='\n\n'+kn
    # YouTube sınırı 5000 bayt: kaynak listesi korunur, gerekirse açıklama metni kısalır
    aciklama=aciklama.encode()[:max(200,4950-len(kuyruk.encode()))].decode('utf-8','ignore')+kuyruk
    return {'kapak':kp,'title':kirp(baslik,100),'description':aciklama,'tags':sec,'categoryId':'27','defaultLanguage':'tr','defaultAudioLanguage':'tr'}
def paketle(k,ad):
    """Videonun yanına başlık/açıklama (.txt, .yt.json) ve küçük resim (.jpg) koyar."""
    c=KOK/'cikti'; s=bilgi(k); y=s.pop('kapak')
    (c/f'{ad}.yt.json').write_text(json.dumps(s,ensure_ascii=False,indent=1),encoding='utf-8')
    (c/f'{ad}.txt').write_text(f"BAŞLIK:\n{s['title']}\n\nAÇIKLAMA:\n{s['description']}\n\nETİKETLER:\n{', '.join(s['tags'])}\n",encoding='utf-8')
    kapak.uret(k,y,c/f'{ad}.mp4',c/f'{ad}.jpg')
    print('Paket hazır:',s['title'],flush=True)
def kucuk_resim(kimlik,dosya,erisim):
    r=requests.post('https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media&videoId='+kimlik,timeout=120,
        headers={'Authorization':'Bearer '+erisim,'Content-Type':'image/jpeg'},data=dosya.read_bytes())
    if r.ok: print('Küçük resim yüklendi.')
    else: print(f'::warning::Küçük resim yüklenemedi ({r.status_code}). Kanal telefonla doğrulanmış olmalı (youtube.com/verify). Dosya çıktılarda: {dosya.name}\n{r.text[:300]}')
def jeton():
    r=requests.post('https://oauth2.googleapis.com/token',timeout=60,data={'client_id':os.environ['YT_CLIENT_ID'],
        'client_secret':os.environ['YT_CLIENT_SECRET'],'refresh_token':os.environ['YT_REFRESH_TOKEN'],'grant_type':'refresh_token'})
    if not r.ok: sys.exit(f'YouTube yetkisi alınamadı ({r.status_code}): {r.json().get("error")}')
    return r.json()['access_token']
def yukle(video,snippet,gizlilik,resim=None):
    h={'Authorization':'Bearer '+jeton(),'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(video.stat().st_size)}
    r=requests.post('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',headers=h,timeout=60,
        json={'snippet':snippet,'status':{'privacyStatus':gizlilik,'selfDeclaredMadeForKids':False}})
    if not r.ok: sys.exit(f'Yükleme başlatılamadı ({r.status_code}): {r.text[:500]}')
    with video.open('rb') as f:
        r=requests.put(r.headers['Location'],data=f,headers={'Authorization':h['Authorization'],'Content-Type':'video/mp4'},timeout=900)
    if not r.ok: sys.exit(f'Yükleme hatası ({r.status_code}): {r.text[:500]}')
    v=r.json()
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
    v=yukle(video,s,os.getenv('YT_GIZLILIK') or 'private',KOK/'cikti'/(yol.stem+'.jpg'))
    print('Yüklendi:',s['title'],'| durum:',v.get('status',{}).get('privacyStatus'),'| https://youtu.be/'+v['id'])
if __name__=='__main__': main()
