#!/usr/bin/env python3
"""Her sahne için Wikimedia Commons'tan serbest lisanslı GERÇEK görsel bulur. API anahtarı gerekmez.
Yalnızca kamu malı, CC0 ve CC BY alınır. Uygunluğu Gemini görseli inceleyerek seçer; uygun yoksa görsel konmaz."""
import re, sys, html, time, base64, pathlib, requests
import xml.etree.ElementTree as ET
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
WIKI='https://en.wikipedia.org/w/api.php'
def madde_gorseli(sorgu):
    """İngilizce Vikipedi'de bulunan maddenin ana görseli: en güvenilir eşleşme."""
    d=al(WIKI,params={'action':'query','format':'json','generator':'search','gsrsearch':sorgu,'gsrlimit':1,'prop':'pageimages','piprop':'name'}).json()
    for s in d.get('query',{}).get('pages',{}).values():
        if s.get('pageimage'):
            r=coz(al(API,params={'action':'query','format':'json','titles':'File:'+s['pageimage'],**BILGI}).json())
            for a in r: a['madde']=s.get('title','')
            return r
    return []
BILGI={'prop':'imageinfo','iiprop':'url|size|mime|extmetadata','iiurlwidth':1280}
def ara(sorgu,adet=12):
    return coz(al(API,params={'action':'query','format':'json','generator':'search','gsrsearch':sorgu+' filetype:bitmap','gsrnamespace':6,'gsrlimit':adet,**BILGI}).json())
def coz(d):
    sonuc=[]
    for s in sorted(d.get('query',{}).get('pages',{}).values(),key=lambda s:s.get('index',99)):
        try:
            i=s['imageinfo'][0]; m=i['extmetadata']; lisans=duz(m['LicenseShortName']['value'])
            if i['mime'] not in ('image/jpeg','image/png') or min(i['width'],i['height'])<500 or not serbest(lisans): continue
            sonuc.append({'url':i['thumburl'],'ad':duz(s['title'].removeprefix('File:').rsplit('.',1)[0]),'lisans':lisans,
                'lisans_url':m.get('LicenseUrl',{}).get('value',''),'yazar':duz(m.get('Artist',{}).get('value',''))[:50] or 'bilinmiyor',
                'sayfa':f"https://commons.wikimedia.org/?curid={s['pageid']}",
                'aciklama':duz(m.get('ImageDescription',{}).get('value',''))[:200]})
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
    liste='\n'.join(f'{i}: {a["ad"]} | {a.get("aciklama","")}'+(f' | "{a["madde"]}" Vikipedi maddesinin ana görseli' if a.get('madde') else '') for i,a in enumerate(var))
    c=otomatik.gemini(f'''Video konusu: {konu}
Sahne: {sahne.get('ad','')} — {sahne['metin']}
Ekteki görseller sırayla numaralı (0'dan başlar). Dosya adı ve açıklamaları:\n{liste}
Sahnede ADI GEÇEN şeyin kendisini gösteren görseli seç. Yalnızca benzemesi YETMEZ: aynı türün akrabası, benzer bir cihaz, başka bir yapı veya temsili resim reddedilir.
Dosya adı ya da açıklaması görselin o şey olduğunu doğrulamalı. Yanlış tür, belge taraması, logo, okunmaz veya rahatsız edici görsel seçilmez.
Yalnızca {{"secim":numara_veya_-1,"emin":0-100}} JSON döndür; "emin" görselin gerçekten o şey olduğuna güvenin.''',resimler=resimler,en_cok=2,azalt=True)
    n=int(c['secim'])
    if int(c.get('emin',0))<85: return None
    return var[n] if 0<=n<len(var) else None
def dogrula_gorsel(sahne,konu,a):
    """İkinci, bağımsız kontrol: dosya adı verilmez, yalnızca resme bakılır (ör. 'zeer' = Hollandaca 'çok' tuzağı)."""
    time.sleep(4); r=al(re.sub(r'/\d+px-',"/500px-",a['url']))
    c=otomatik.gemini(f'''Önce ekteki görselde gerçekte ne olduğunu tarafsızca belirle. Sonra karar ver:
Video konusu: {konu}\nSahne: {sahne.get('ad','')} ({sahne.get('latin','')}) — {sahne['metin']}
Bir izleyici bu resme bakınca sahnede anlatılan şeyin kendisini açıkça görür mü? Yakın ama farklı bir şeyse, nesne seçilmiyorsa ya da emin değilsen hayır.
Yalnızca {{"gorulen":"...","uygun":true|false}} JSON döndür.''',resimler=[(r.headers.get('content-type','image/jpeg').split(';')[0],r.content)],en_cok=2,azalt=True)
    if c.get('uygun') is not True: print('ikinci kontrol reddetti:',a['ad'][:60],'| görülen:',str(c.get('gorulen'))[:80],flush=True); return False
    return True
def sorgular(k):
    liste=otomatik.metinler(k)
    anlat='\n'.join(f"{i}: {s.get('ad',k['baslik'])} | {s.get('latin','')} | {s['metin']}" for i,s in enumerate(liste))
    c=otomatik.gemini(f'''Konu: {k['baslik']}\n{anlat}
Her satır için Wikimedia Commons'ta fotoğraf aramaya uygun 2 KISA İNGİLİZCE arama ifadesi ver (1-4 kelime). İlki sahnedeki şeyin İngilizce Vikipedi madde adı (canlılarda Latince ad), ikincisi aynı şeyi anlatan başka bir özgül arama; genel kategori yazma.
Yalnızca {{"sorgular":[["...","..."],...]}} JSON döndür; {len(liste)} satır, aynı sırada.''',hafif=True)['sorgular']
    assert len(c)==len(liste),'arama listesi eksik'
    return [[str(q) for q in x][:2] for x in c]
def temiz_svg(s):
    """Yalnızca kendi içinde kapalı, geçerli SVG kabul edilir; boyutu sabitlenir."""
    s=s[s.index('<svg'):s.rindex('</svg>')+6]
    s=re.sub(r'<!--.*?-->','',s,flags=re.S)   # zararsız yorumlar çizimi boşuna reddettirmesin
    assert 800<=len(s)<=60000,'çizim çok basit ya da çok büyük'
    assert not re.search(r'<script|<foreignObject|<image|<!|@import|\son\w+\s*=|href\s*=\s*["\'](?!#)|url\(\s*["\']?(?!#)',s,re.I),'güvensiz öğe'
    if 'xmlns=' not in s[:s.index('>')]: s=s.replace('<svg','<svg xmlns="http://www.w3.org/2000/svg"',1)
    ET.register_namespace('','http://www.w3.org/2000/svg'); ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
    kok=ET.fromstring(s); kok.set('width','1000'); kok.set('height','820'); kok.set('viewBox',kok.get('viewBox','0 0 1000 820'))
    assert sum(1 for _ in kok.iter())>=15,'çizimde ayrıntı az'
    return ET.tostring(kok,encoding='unicode')
def ciz(s,konu):
    ek=f"\nÇizimde özellikle şu olsun: {s['ciz']}" if s.get('ciz') else ''
    istem=f'''Konu: {konu}\nSahne: {s.get('ad',konu)} ({s.get('latin','')}) — {s['metin']}
Sahnede adı geçen şeyi anlatan AYRINTILI, bilimsel ansiklopedi tarzında bir SVG illüstrasyon çiz. viewBox="0 0 1000 820", koyu zemin tüm alanı kaplasın, vurgu rengi {s['renk']}.
Nesne ortada ve büyük olsun; degrade, gölge, parlama ve ayırt edici parçalar kullan (en az 40 şekil). Yazı, logo, marka, telifli karakter ve gerçek kişi çizme.
Script, dış bağlantı, image ve foreignObject kullanma.{ek} Yalnızca {{"svg":"<svg ...>...</svg>"}} JSON döndür.'''
    for deneme in range(2):
        try: return temiz_svg(otomatik.gemini(istem,azalt=True)['svg'])
        except (AssertionError,KeyError,ValueError,TypeError,ET.ParseError,SystemExit) as e: print('çizim reddedildi:',str(e)[:150],flush=True)
    return None
def hazirla(k,ad):
    """k içindeki her sahneye 'gorsel' (dosya yolu veya boş) ve 'kaynak' ekler."""
    klasor=KOK/'cikti'/'_gorsel'/ad; klasor.mkdir(parents=True,exist_ok=True)
    try: ar=sorgular(k)
    except (AssertionError,KeyError,ValueError,TypeError,SystemExit) as e:
        print('arama ifadeleri alınamadı:',e); ar=[[s.get('latin') or s.get('ad') or k['baslik'], s.get('ad') or k['baslik']] for s in otomatik.metinler(k)]
    kullanilan=set(); liste=otomatik.metinler(k); gemini_kesinti=0   # Gemini art arda yanıt vermezse konu atlanmaz, çalışma durur ve sonra yeniden denenir
    for i,s in enumerate(liste):
        s['gorsel']=''; s.pop('kolaj',None); s.pop('kaynak',None); s.pop('cizim',None); s.pop('parcalar',None); s['model']='kristal'
        if s is k['kanca'] or s is k['kapanis'] or s.get('ciz') or s.get('hazir'): continue   # giriş/kapanış kolaj olur; 'ciz' sahnesi çizilir
        ozel=s.get('ara')
        for q in (ozel or ar[i]):
            try:
                bulunanlar=(madde_gorseli(q) if not ozel and q==ar[i][0] else [])+ara(q)
                adaylar=list({a['sayfa']:a for a in bulunanlar if a['sayfa'] not in kullanilan}.values())[:5]
                a=sec(s,k['baslik'],adaylar) if adaylar else None
                if not a or not dogrula_gorsel(s,k['baslik'],a): continue
                veri=al(a['url']).content; dosya=klasor/f'{i:02}.jpg'; dosya.write_bytes(veri)
                s['gorsel']=dosya.relative_to(KOK).as_posix(); s['kaynak']={x:a[x] for x in ('ad','yazar','lisans','lisans_url','sayfa')}
                kullanilan.add(a['sayfa']); break
            except (requests.RequestException,AssertionError,KeyError,ValueError,TypeError,SystemExit) as e:
                print('görsel hatası:',type(e).__name__,str(e)[:150])
                if isinstance(e,SystemExit) and 'Gemini' in str(e):
                    gemini_kesinti+=1
                    if gemini_kesinti>=4: sys.exit('Gemini şu an çok yoğun; konu atlanmadı, çalışma durduruldu. Sonraki kontrolde yeniden denenecek.')
                else: gemini_kesinti=0
        print(f"görsel {i+1}/{len(liste)}: {s.get('kaynak',{}).get('ad','bulunamadı')}",flush=True)
    foto=sum(bool(s['gorsel']) for s in k['sahneler'])
    if foto>=5:   # konu üretilecekse eksik sahneleri çizimle tamamla
        for i,s in enumerate(liste):
            if s['gorsel'] or s not in k['sahneler']: continue
            h=None
            if s.get('hazir'):
                ad_=pathlib.Path(s['hazir']).name
                for yol in (KOK/s['hazir'],KOK/'konular'/ad_,KOK/ad_,KOK/'konular'/'cizim'/ad_):
                    if yol.exists(): h=yol; break
            svg=temiz_svg(h.read_text(encoding='utf-8')) if h and h.exists() else ciz(s,k['baslik'])
            if svg:
                dosya=klasor/f'{i:02}.svg'; dosya.write_text(svg,encoding='utf-8')
                s['gorsel']=dosya.relative_to(KOK).as_posix(); s['cizim']=True; print(f'sahne {i+1}: çizim hazır',flush=True)
    # giriş (hook) ve kapanış: videodaki en iyi dört görselden hareketli kolaj
    dolu=sorted((s for s in k['sahneler'] if s['gorsel']),key=lambda s:(bool(s.get('cizim')),s['sira']))
    for s,parca in ((k['kanca'],dolu[:4]),(k['kapanis'],dolu[4:8] if len(dolu)>=8 else dolu[:4])):
        if parca:
            s['gorsel']=parca[0]['gorsel']; s['kolaj']=[x['gorsel'] for x in parca]
    print(f"gerçek görsel bulunan sahne: {foto}/10, çizim: {sum(bool(s.get('cizim')) for s in k['sahneler'])}")
    return foto
def kunye(k,sinir=2200):
    """Açıklamaya eklenecek SADE kaynak satırı: yazar (lisans) listesi + CC lisans bağlantıları. Kamu malı görseller listelenmez."""
    ks=[s['kaynak'] for s in otomatik.metinler(k) if s.get('kaynak')]
    if not ks: return ''
    def serbest(l): l=l.lower(); return 'public domain' in l or l.startswith('cc0') or l.startswith('pd')
    atif=list(dict.fromkeys(f"{(x['yazar'] or 'Wikimedia Commons')[:30]} ({x['lisans']})" for x in ks if not serbest(x['lisans'])))   # aynı kaynak tekrarlanmaz
    lis=sorted({f"{x['lisans']}: {x['lisans_url']}" for x in ks if x['lisans_url'] and x['lisans'].lower().startswith('cc') and not serbest(x['lisans'])})
    ilk='Görseller: Wikimedia Commons (kırpılmış)'+(' — '+' · '.join(atif) if atif else '')
    return '\n'.join([ilk,*lis]).replace('<','').replace('>','')[:sinir]
