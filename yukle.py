#!/usr/bin/env python3
"""Son üretilen videoyu başlık, açıklama, etiket ve hashtag ile YouTube'a yükler.
Ortam: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN ; isteğe bağlı YT_GIZLILIK (private|unlisted|public)"""
import os, re, sys, json, pathlib, requests
import otomatik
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
"aciklama":"ilk cümlesinde ana arama kelimesi geçen 3-5 cümle, sonda yorum sorusu","etiketler":["10-15 arama ifadesi"],"hashtagler":["#... 3-5 adet"]}}
Metinde olmayan bilgi ekleme.''')
        baslik=temiz(m['baslik']); aciklama=str(m['aciklama']).replace('<','').replace('>','').strip()
        etiket=[temiz(e).replace(',','') for e in m['etiketler']]; hs=['#'+re.sub(r'\W','',str(h)) for h in m['hashtagler']]
        assert baslik and aciklama
    except (Exception,SystemExit) as e:
        print('SEO üretilemedi, varsayılan kullanılıyor:',type(e).__name__)
        baslik=k['baslik']; aciklama=k.get('aciklama',k['baslik']); etiket=[k['baslik']]; hs=['#bilgi','#keşfet']
    hs=[h for h in dict.fromkeys(['#shorts',*hs]) if len(h)>1][:6]
    sec=[]; toplam=0
    for e in etiket:
        toplam+=len(e)+3
        if e and toplam<=450: sec.append(e)
    aciklama=aciklama[:3500]+'\n\n'+' '.join(hs)+'\n\nSeslendirme yapay zekâ ile üretilmiştir.'
    return {'title':kirp(baslik,100),'description':aciklama,'tags':sec,'categoryId':'27','defaultLanguage':'tr','defaultAudioLanguage':'tr'}
def jeton():
    r=requests.post('https://oauth2.googleapis.com/token',timeout=60,data={'client_id':os.environ['YT_CLIENT_ID'],
        'client_secret':os.environ['YT_CLIENT_SECRET'],'refresh_token':os.environ['YT_REFRESH_TOKEN'],'grant_type':'refresh_token'})
    if not r.ok: sys.exit(f'YouTube yetkisi alınamadı ({r.status_code}): {r.json().get("error")}')
    return r.json()['access_token']
def yukle(video,snippet,gizlilik):
    h={'Authorization':'Bearer '+jeton(),'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(video.stat().st_size)}
    r=requests.post('https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status',headers=h,timeout=60,
        json={'snippet':snippet,'status':{'privacyStatus':gizlilik,'selfDeclaredMadeForKids':False}})
    if not r.ok: sys.exit(f'Yükleme başlatılamadı ({r.status_code}): {r.text[:500]}')
    with video.open('rb') as f:
        r=requests.put(r.headers['Location'],data=f,headers={'Authorization':h['Authorization'],'Content-Type':'video/mp4'},timeout=900)
    if not r.ok: sys.exit(f'Yükleme hatası ({r.status_code}): {r.text[:500]}')
    return r.json()
def main():
    if not os.getenv('YT_REFRESH_TOKEN'): print('YouTube anahtarları yok, yükleme atlandı.'); return
    son=KOK/'cikti'/'son.txt'; yol=KOK/'konular'/(son.read_text(encoding='utf-8').strip()+'.json')
    k=json.loads(yol.read_text(encoding='utf-8')); video=KOK/'cikti'/(yol.stem+'.mp4')
    s=bilgi(k); v=yukle(video,s,os.getenv('YT_GIZLILIK') or 'private')
    print('Yüklendi:',s['title'],'| durum:',v.get('status',{}).get('privacyStatus'),'| https://youtu.be/'+v['id'])
if __name__=='__main__': main()
