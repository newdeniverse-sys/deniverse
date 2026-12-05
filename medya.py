#!/usr/bin/env python3
"""Her sahne için Wikimedia Commons'tan serbest lisanslı GERÇEK görsel bulur. API anahtarı gerekmez.
Yalnızca kamu malı, CC0 ve CC BY alınır. Uygunluğu Gemini görseli inceleyerek seçer; uygun yoksa görsel konmaz."""
import re, html, time, base64, pathlib, requests
import otomatik
KOK=pathlib.Path(__file__).resolve().parent
API='https://commons.wikimedia.org/w/api.php'
UA={'User-Agent':'DeniverseVideoBot/1.0 (https://github.com/newdeniverse-sys/deniverse)'}
def duz(s): return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',str(s))).split())
def serbest(lisans):
    return bool(re.fullmatch(r'(public domain|pd([- ].*)?|cc0([- ].*)?|cc[- ]by[- ]\d\.\d( [a-z]{2,})?)',lisans.strip().lower()))
def al(url,**kw):
    for i in range(3):
        r=requests.get(url,headers=UA,timeout=60,**kw)
        if r.status_code!=429 and r.status_code<500: break
        time.sleep(5*(i+1))
    r.raise_for_status(); return r
def ara(sorgu,adet=12,genislik=1280):
    d=al(API,params={'action':'query','format':'json','generator':'search','gsrsearch':sorgu+' filetype:bitmap','gsrnamespace':6,'gsrlimit':adet,
        'prop':'imageinfo','iiprop':'url|size|mime|extmetadata','iiurlwidth':genislik}).json()
    sonuc=[]
    for s in sorted(d.get('query',{}).get('pages',{}).values(),key=lambda s:s.get('index',99)):
        try:
            i=s['imageinfo'][0]; m=i['extmetadata']; lisans=duz(m['LicenseShortName']['value'])
            if i['mime'] not in ('image/jpeg','image/png') or min(i['width'],i['height'])<500 or not serbest(lisans): continue
            sonuc.append({'url':i['thumburl'],'ad':duz(s['title'].removeprefix('File:').rsplit('.',1)[0]),'lisans':lisans,
                'lisans_url':m.get('LicenseUrl',{}).get('value',''),'yazar':duz(m.get('Artist',{}).get('value',''))[:50] or 'bilinmiyor',
                'sayfa':f"https://commons.wikimedia.org/?curid={s['pageid']}"})
        except (KeyError,IndexError,TypeError): continue
    return sonuc
def sec(sahne,konu,adaylar):
    """Adaylara bakıp sahneye gerçekten uyanın sırasını döndürür; hiçbiri uymazsa None."""
    time.sleep(4)  # Gemini dakikalık istek sınırı
    resimler=[]; var=[]
    for a in adaylar:
        try:
            r=al(re.sub(r'/\d+px-',"/500px-",a['url'])); resimler.append((r.headers.get('content-type','image/jpeg').split(';')[0],r.content)); var.append(a)
        except requests.RequestException: continue
    if not var: return None
    liste='\n'.join(f'{i}: {a["ad"]}' for i,a in enumerate(var))
    c=otomatik.gemini(f'''Video konusu: {konu}
Sahne: {sahne.get('ad','')} — {sahne['metin']}
Ekteki görseller sırayla numaralı (0'dan başlar). Dosya adları:\n{liste}
Sahnede anlatılan şeyi DOĞRU ve net gösteren en iyi görseli seç. Yanlış nesne, yanlış tür, belge taraması, logo, okunmaz görsel veya rahatsız edici içerik seçilmez.
Emin değilsen -1 ver. Yalnızca {{"secim":numara}} JSON döndür.''',hafif=True,resimler=resimler)
    n=int(c['secim'])
    return var[n] if 0<=n<len(var) else None
def sorgular(k):
    liste=otomatik.metinler(k)
    anlat='\n'.join(f"{i}: {s.get('ad',k['baslik'])} | {s.get('latin','')} | {s['metin']}" for i,s in enumerate(liste))
    c=otomatik.gemini(f'''Konu: {k['baslik']}\n{anlat}
Her satır için Wikimedia Commons'ta fotoğraf aramaya uygun 2 KISA İNGİLİZCE arama ifadesi ver (1-4 kelime). İlki en özgül (özel ad / Latince ad), ikincisi daha genel.
Yalnızca {{"sorgular":[["...","..."],...]}} JSON döndür; {len(liste)} satır, aynı sırada.''',hafif=True)['sorgular']
    assert len(c)==len(liste),'arama listesi eksik'
    return [[str(q) for q in x][:2] for x in c]
def hazirla(k,ad):
    """k içindeki her sahneye 'gorsel' (dosya yolu veya boş) ve 'kaynak' ekler."""
    klasor=KOK/'cikti'/'_gorsel'/ad; klasor.mkdir(parents=True,exist_ok=True)
    try: ar=sorgular(k)
    except (AssertionError,KeyError,ValueError,TypeError,SystemExit) as e:
        print('arama ifadeleri alınamadı:',e); ar=[[s.get('latin') or s.get('ad') or k['baslik'], s.get('ad') or k['baslik']] for s in otomatik.metinler(k)]
    kullanilan=set(); liste=otomatik.metinler(k)
    for i,s in enumerate(liste):
        s['gorsel']=''; s.pop('kaynak',None); s.pop('parcalar',None); s['model']='kristal'
        for q in ar[i]:
            try:
                adaylar=[a for a in ara(q) if a['sayfa'] not in kullanilan][:5]
                a=sec(s,k['baslik'],adaylar) if adaylar else None
                if not a: continue
                veri=al(a['url']).content; dosya=klasor/f'{i:02}.jpg'; dosya.write_bytes(veri)
                s['gorsel']=dosya.relative_to(KOK).as_posix(); s['kaynak']={x:a[x] for x in ('ad','yazar','lisans','lisans_url','sayfa')}
                kullanilan.add(a['sayfa']); break
            except (requests.RequestException,AssertionError,KeyError,ValueError,TypeError,SystemExit) as e: print('görsel hatası:',type(e).__name__,str(e)[:150])
        print(f"görsel {i+1}/{len(liste)}: {s.get('kaynak',{}).get('ad','bulunamadı')}",flush=True)
    # giriş ve kapanış boş kaldıysa videodaki en güçlü görselleri kullan
    dolu=sorted((s for s in k['sahneler'] if s['gorsel']),key=lambda s:s['sira'])
    for s,y in ((k['kanca'],dolu[:1]),(k['kapanis'],dolu[1:2] or dolu[:1])):
        if not s['gorsel'] and y: s['gorsel']=y[0]['gorsel']
    bulunan=sum(bool(s['gorsel']) for s in k['sahneler'])
    print(f'gerçek görsel bulunan sahne: {bulunan}/10')
    return bulunan
def kunye(k,sinir=2200):
    """Açıklamaya eklenecek kaynak ve lisans listesi."""
    ks=[s['kaynak'] for s in otomatik.metinler(k) if s.get('kaynak')]
    if not ks: return ''
    satir=[f"• {x['yazar'][:30]} ({x['lisans']}) {x['sayfa']}" for x in ks]
    lis=sorted({f"{x['lisans']}: {x['lisans_url']}" for x in ks if x['lisans_url'] and x['lisans'].lower().startswith('cc')})
    return '\n'.join(['Görseller: Wikimedia Commons (kırpılmış ve hareketlendirilmiştir)',*satir,*lis]).replace('<','').replace('>','')[:sinir]
