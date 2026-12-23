#!/usr/bin/env python3
"""Her sahne için Wikimedia Commons'tan serbest lisanslı GERÇEK görsel bulur. API anahtarı gerekmez.
Yalnızca kamu malı, CC0 ve CC BY alınır. Uygunluğu Gemini görseli inceleyerek seçer; uygun yoksa görsel konmaz."""
import os, json, re, sys, html, time, base64, pathlib, requests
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
def wiki(url,params):
    """Wikimedia API çağrısı. Yoğunlukta 200 koduyla 'error' döner; bu 'sonuç yok' DEĞİLDİR: beklenip yeniden denenir."""
    for bekle in (3,8,20,0):
        d=al(url,params=params).json()
        if not d.get('error'): time.sleep(1); return d
        kod=str(d['error'].get('code'))
        if not re.search(r'busy|ratelimit|maxlag|readonly|internal|timeout|backend',kod): break
        if bekle: print(f'Wikimedia yoğun ({kod}), {bekle} sn bekleniyor',flush=True); time.sleep(bekle)
    raise ValueError(f'Wikimedia araması yanıt vermedi: {kod}')
def madde_gorseli(sorgu):
    """İngilizce Vikipedi'de bulunan maddenin ana görseli: en güvenilir eşleşme."""
    d=wiki(WIKI,{'action':'query','format':'json','generator':'search','gsrsearch':sorgu,'gsrlimit':1,'prop':'pageimages','piprop':'name'})
    for s in d.get('query',{}).get('pages',{}).values():
        if s.get('pageimage'):
            r=coz(wiki(API,{'action':'query','format':'json','titles':'File:'+s['pageimage'],**BILGI}))
            for a in r: a['madde']=s.get('title','')
            return r
    return []
BILGI={'prop':'imageinfo','iiprop':'url|size|mime|extmetadata','iiurlwidth':1280}
def ara(sorgu,adet=50):
    """Commons araması. Yanıt parça parça gelebilir ('continue'); hepsi birleştirilir, yoksa sonuçların çoğu kaybolur."""
    p={'action':'query','format':'json','generator':'search','gsrsearch':sorgu+' filetype:bitmap','gsrnamespace':6,'gsrlimit':adet,**BILGI}
    sayfalar={}; ek={}
    for _ in range(12):
        d=wiki(API,{**p,**ek})
        for no,s in d.get('query',{}).get('pages',{}).items(): sayfalar.setdefault(no,{}).update(s)
        ek=d.get('continue') or {}
        if not ek or 'gsroffset' in ek and 'iicontinue' not in ek and 'iistart' not in ek: break
    return coz({'query':{'pages':sayfalar}})
def topla(url,p,tur=8):
    sayfalar={}; ek={}
    for _ in range(tur):
        d=wiki(url,{**p,**ek})
        for no,s in d.get('query',{}).get('pages',{}).items(): sayfalar.setdefault(s.get('title') or no,{}).update(s)
        ek=d.get('continue') or {}
        if not ek or not any(x.startswith('ii') for x in ek): break
    return coz({'query':{'pages':sayfalar}})
def dogrudan(ad):
    """Arama motorunu kullanmadan: 'ad' adlı İngilizce Vikipedi maddesinin ve Commons kategorisinin fotoğrafları (arama yoğunken de çalışır)."""
    sonuc={}
    for url,p in ((WIKI,{'generator':'images','titles':ad,'gimlimit':50,'redirects':1}),(API,{'generator':'categorymembers','gcmtitle':'Category:'+ad,'gcmtype':'file','gcmlimit':50})):
        try:
            for a in topla(url,{'action':'query','format':'json',**p,**BILGI}): sonuc.setdefault(a['ad'],a)
        except (requests.RequestException,ValueError) as e: print('doğrudan erişim hatası:',ad,type(e).__name__,flush=True)
    return [a for a in sonuc.values() if not re.search(r'logo|icon|flag of|map|coat of arms|signature',a['ad'],re.I)]
def coz(d):
    sonuc=[]
    for s in sorted(d.get('query',{}).get('pages',{}).values(),key=lambda s:s.get('index',99)):
        try:
            i=s['imageinfo'][0]; m=i['extmetadata']; lisans=duz(m['LicenseShortName']['value'])
            if i['mime'] not in ('image/jpeg','image/png') or min(i['width'],i['height'])<500 or not serbest(lisans): continue
            sonuc.append({'url':i['thumburl'],'ad':duz(s['title'].removeprefix('File:').rsplit('.',1)[0]),'lisans':lisans,
                'lisans_url':m.get('LicenseUrl',{}).get('value',''),'yazar':duz(m.get('Artist',{}).get('value',''))[:50] or 'bilinmiyor',
                'sayfa':i.get('descriptionurl') or f"https://commons.wikimedia.org/?curid={s['pageid']}",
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
CIZIM_JS="""async s=>{const im=new Image();im.src='data:image/svg+xml;base64,'+btoa(unescape(encodeURIComponent(s)));await im.decode();
const W=99,H=81,c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d');x.drawImage(im,0,0,W,H);
const d=x.getImageData(0,0,W,H).data,cnt=new Map();
for(let i=0;i<d.length;i+=4){const k=((d[i]>>4)<<8)|((d[i+1]>>4)<<4)|(d[i+2]>>4);cnt.set(k,(cnt.get(k)||0)+1)}
let bk=0,bn=0;for(const [k,n] of cnt)if(n>bn){bn=n;bk=k}
const br=((bk>>8)&15)<<4,bg=((bk>>4)&15)<<4,bb=(bk&15)<<4;let dis=0;const g=Array(9).fill(0),gn=Array(9).fill(0);
for(let y=0;y<H;y++)for(let u=0;u<W;u++){const i=(y*W+u)*4,f=Math.abs(d[i]-br)+Math.abs(d[i+1]-bg)+Math.abs(d[i+2]-bb)>60,h=Math.floor(y/27)*3+Math.floor(u/33);gn[h]++;if(f){dis++;g[h]++}}
return {dis:dis/(W*H),g:g.map((v,i)=>v/gn[i]),renk:cnt.size}}"""
def cizim_yeterli(svg):
    """SVG'yi gerçek tarayıcıda küçük boyutta çizer. Nesne alanın merkezini ve dört yönünü (üst, alt, sol, sağ) makul dolduruyor mu?
    Tek bir banda sıkışmış, köşede küçük kalmış ya da görünmez çizimler reddedilir. Tarayıcı açılamazsa çizim reddedilmez."""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b=p.chromium.launch(); pg=b.new_page(); r=pg.evaluate(CIZIM_JS,svg); b.close()
    except Exception as e:
        print('çizim denetimi yapılamadı, çizim kabul edildi:',type(e).__name__,str(e)[:100],flush=True); return True
    g=r['g']; artı=[g[1],g[3],g[4],g[5],g[7]]     # üst-orta, sol-orta, merkez, sağ-orta, alt-orta
    ok=r['dis']>=0.15 and g[4]>=0.20 and min(artı)>=0.07 and r['renk']>=10
    print(f"çizim denetimi: dolu %{r['dis']*100:.0f}, merkez %{g[4]*100:.0f}, en az yön %{min(artı)*100:.0f}, renk {r['renk']} -> {'tamam' if ok else 'YETERSİZ'}",flush=True)
    return ok
def ciz(s,konu):
    ek=f"\nÇizimde özellikle şu olsun: {s['ciz']}" if s.get('ciz') else ''
    istem=f'''Konu: {konu}\nSahne: {s.get('ad',konu)} ({s.get('latin','')}) — {s['metin']}
Sahnede adı geçen şeyi anlatan AYRINTILI, bilimsel ansiklopedi tarzında bir SVG illüstrasyon çiz. viewBox="0 0 1000 820", koyu zemin tüm alanı kaplasın, vurgu rengi {s['renk']}.
Nesne ortada ve büyük olsun, alanın en az yarısını kaplasın; degrade, gölge, parlama ve ayırt edici parçalar kullan (en az 40 şekil). Yazı, logo, marka, telifli karakter ve gerçek kişi çizme.
Her şeklin görünür bir fill ya da stroke rengi olsun; degrade kullanırsan <defs> içinde tanımla; tüm şekiller viewBox içinde kalsın, koyu zeminde parlak ve belirgin renkler kullan.
Script, dış bağlantı, image ve foreignObject kullanma.{ek} Yalnızca {{"svg":"<svg ...>...</svg>"}} JSON döndür.'''
    for deneme in range(3):
        try:
            svg=temiz_svg(otomatik.gemini(istem,azalt=True)['svg'])
            if cizim_yeterli(svg): return svg
            print(f'çizim boş/yetersiz, yeniden çiziliyor ({deneme+1}/3)',flush=True)
        except (AssertionError,KeyError,ValueError,TypeError,ET.ParseError,SystemExit) as e: print('çizim reddedildi:',str(e)[:150],flush=True)
    return None
INAT='https://api.inaturalist.org/v1'
def inat_gorselleri(latin,adet=6):
    """Latince adı tam eşleşen türün, araştırma onaylı ve CC0/CC BY lisanslı iNaturalist fotoğrafları. Bulunamazsa []."""
    latin=' '.join(str(latin or '').split())
    if len(latin.split())<2: return []
    d=al(INAT+'/taxa',params={'q':latin,'per_page':5}).json().get('results',[])
    tx=next((x for x in d if str(x.get('name','')).lower()==latin.lower()),None)
    if not tx: return []
    o=al(INAT+'/observations',params={'taxon_id':tx['id'],'quality_grade':'research','photo_license':'cc0,cc-by','photos':'true','order_by':'votes','per_page':adet}).json().get('results',[])
    sonuc=[]
    for g in o:
        for f in g.get('photos',[])[:1]:
            lc=str(f.get('license_code') or '').lower()
            if lc not in ('cc0','cc-by') or not f.get('url'): continue
            yazar=(re.search(r'\(c\)\s*(.+?),',f.get('attribution') or '') or [None,None])[1] or (g.get('user') or {}).get('login') or 'bilinmiyor'
            sonuc.append({'url':f['url'].replace('/square.','/large.'),'ad':f"{latin} (iNaturalist)",'yazar':duz(yazar)[:50],
                'lisans':'CC0' if lc=='cc0' else 'CC BY 4.0','lisans_url':'' if lc=='cc0' else 'https://creativecommons.org/licenses/by/4.0/',
                'sayfa':g.get('uri') or f"https://www.inaturalist.org/observations/{g.get('id')}",'aciklama':f"{latin} türünün araştırma onaylı gözlemi"})
    return sonuc
ICON='https://api.iconify.design'
IKON_SETLERI=('noto','fluent-emoji-flat','lucide','tabler','ph')     # renkli emoji setleri önce; hepsi serbest (Apache/MIT/ISC)
def ikon_al(anahtar,renk):
    """Anahtar kelimeye uyan ilk simgeyi (iç svg, viewBox) döndürür."""
    d=al(ICON+'/search',params={'query':anahtar,'limit':16,'prefixes':','.join(IKON_SETLERI)}).json().get('icons',[])
    sirali=sorted((i for i in d if ':' in i),key=lambda i:IKON_SETLERI.index(i.split(':')[0]) if i.split(':')[0] in IKON_SETLERI else 99)
    YASAK=('cross','close','cancel','multiply','forbid','prohibit','error','denied','delete','remove','block','wrong','fail','x-mark','xmark','x-circle','x-square','no-entry','stop')
    for i in [x for x in sirali if not any(y in x.split(':',1)[1].lower() for y in YASAK) and x.split(':',1)[1].lower() not in ('x','cross')][:3]:
        on,ad=i.split(':',1); print('ikon seçildi:',anahtar,'->',i,flush=True); s=al(f'{ICON}/{on}/{ad}.svg').text.replace('currentColor',renk)
        if '<svg' not in s or re.search(r'<script|<image|<foreignObject|href\s*=\s*["\'](?!#)',s,re.I): continue
        kok=ET.fromstring(s); vb=kok.get('viewBox') or '0 0 24 24'
        ic=re.sub(r'^.*?<svg[^>]*>','',s,count=1,flags=re.S); ic=ic[:ic.rindex('</svg>')]
        oz=' '.join(f'{n}="{html.escape(kok.get(n),quote=True)}"' for n in ('fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','fill-rule','clip-rule') if kok.get(n) is not None)
        return (f'<g {oz}>{ic}</g>' if oz else ic),vb
    return None
def ikon_sahne(s,konu):
    """Gerçek görsel bulunamayan sahne için sade, düz renkli ikon sahnesi (SVG). Başaramazsa None (bilgi kartı gösterilir)."""
    renk=s.get('renk') or '#06d6a0'
    try:
        c=otomatik.gemini(f'''Sahne: {s.get('ad',konu)} ({s.get('latin','')}) — {s['metin']}
Bu sahneyi anlatan SADE simgeler (ikon) arıyoruz. En çok 3 İNGİLİZCE, tek kelimelik, somut nesne adı ver; ilki ana nesne olsun (hayvansa türün sınıfı: lizard, fish, frog, insect, bird gibi; yapıysa: bridge, tower, building).
Yalnızca {{"anahtar":["...","..."]}} JSON döndür.''',hafif=True,azalt=True)
        anahtarlar=[str(x).strip() for x in c['anahtar'] if str(x).strip()][:3]
    except (KeyError,TypeError,ValueError,SystemExit) as e:
        print('ikon anahtarı alınamadı:',type(e).__name__); return None
    bulunan=[]
    for n,a in enumerate(anahtarlar):
        try:
            r=ikon_al(a,renk)
            if r: bulunan.append(r)
            elif n==0: print('ana ikon bulunamadı, bilgi kartına düşülüyor:',a,flush=True); return None   # ana nesne yoksa yan simgelerle sahne kurulmaz
        except (requests.RequestException,ET.ParseError,ValueError,KeyError) as e: print('ikon hatası:',a,type(e).__name__)
        if len(bulunan)>=3: break
    if not bulunan: return None
    def yer(ic,vb,x,y,b,opak=1): return f'<svg x="{x}" y="{y}" width="{b}" height="{b}" viewBox="{vb}" opacity="{opak}">{ic}</svg>'
    izgara=''.join(f'<line x1="0" y1="{y}" x2="1000" y2="{y}" stroke="#ffffff" stroke-opacity=".035" stroke-width="2"/>' for y in range(40,820,40))
    govde=yer(*bulunan[0],270,170,460)
    if len(bulunan)>1: govde+=yer(*bulunan[1],70,520,200,.75)
    if len(bulunan)>2: govde+=yer(*bulunan[2],730,120,200,.75)
    svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="820" viewBox="0 0 1000 820"><defs>'
        f'<radialGradient id="z" cx=".5" cy=".5" r=".75"><stop offset="0" stop-color="#16214a"/><stop offset="1" stop-color="#05060d"/></radialGradient>'
        f'<radialGradient id="p" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="{renk}" stop-opacity=".38"/><stop offset="1" stop-color="{renk}" stop-opacity="0"/></radialGradient></defs>'
        f'<rect width="1000" height="820" fill="url(#z)"/>{izgara}<circle cx="500" cy="410" r="380" fill="url(#p)"/>'
        f'<circle cx="500" cy="410" r="270" fill="none" stroke="{renk}" stroke-opacity=".35" stroke-width="3" stroke-dasharray="6 14"/>{govde}</svg>')
    try: ET.fromstring(svg)
    except ET.ParseError: return None
    return svg
STILLER={
 'vektor':'modern flat vector illustration, bold clean shapes, smooth gradients, saturated harmonious palette, soft lighting, editorial infographic look, no text',
 'boyama':'rich digital painting, painterly brush strokes, dramatic lighting, cinematic depth, detailed environment, no text',
 'karakalem':'highly detailed black and white pencil and ink illustration, fine cross-hatching, no text',
 'bilim':'clean educational science illustration, simplified accurate anatomy or structure, flat colors with soft shading, dark blue background, glowing accents, no text',
}
RESIM_SAYAC=[0]
def resim_uret(s,konu,dosya):
    """Fotoğraf bulunamayan sahne için Gemini görsel modeliyle illüstrasyon. Konuya göre stil seçilir.
    Kapatmak: RESIM_URET=0. Videoda en çok RESIM_LIMIT (varsayılan 4). Her hatada False döner (ikon sahnesine düşülür)."""
    if os.getenv('RESIM_URET','1')=='0' or RESIM_SAYAC[0]>=int(os.getenv('RESIM_LIMIT') or 4): return False
    ad=s.get('ad') or konu; latin=s.get('latin') or ''
    try:
        sec=otomatik.gemini(f'Konu: "{konu}". Sahne: "{ad}" {latin}. Bu sahne için en uygun illüstrasyon stilini seç. '
            'vektor = hayvan/canlı/nesne/genel konu, bilim = insan vücudu/organ/fizik/kimya/uzay mekanizması, '
            'boyama = manzara/uzay/tarih/doğa atmosferi, karakalem = tarihi yapı/eski eser. '
            'İkinci kelime: hareket = canlı/hayvan, gök cismi, araç, makine veya organ (hafif hareketlendirilir); sabit = bina, manzara, eser, harita, nesne. '
            'Yalnızca iki kelime yaz: stil ve hareket/sabit.',hafif=True,azalt=True)
        sec=sec if isinstance(sec,str) else json.dumps(sec,ensure_ascii=False)   # Gemini JSON döndürür (liste/sözlük olabilir)
        sec=sec.lower()
        stil=next((a for a in STILLER if a in sec),'vektor'); hareket='hareket' in sec and 'sabit' not in sec
        istem=(f'Illustration of: {ad}{(" ("+latin+")") if latin else ""}. Context: {konu}. Subject large and centered, fills most of the frame, '
               f'accurate and recognizable, single clear composition. Style: {STILLER[stil]}.')
        for cfg in ({'responseModalities':['IMAGE'],'imageConfig':{'aspectRatio':'5:4'}},{'responseModalities':['IMAGE']}):
            r=requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{os.getenv('RESIM_MODEL') or 'gemini-2.5-flash-image'}:generateContent",
                timeout=(30,150),headers={'x-goog-api-key':os.environ['GEMINI_API_KEY']},
                json={'contents':[{'parts':[{'text':istem}]}],'generationConfig':cfg})
            if r.status_code==400 and 'imageConfig' in cfg: continue
            r.raise_for_status(); break
        for c in r.json().get('candidates',[]):
            for pr in c.get('content',{}).get('parts',[]):
                d=pr.get('inlineData') or pr.get('inline_data')
                if d and d.get('data'):
                    veri=base64.b64decode(d['data'])
                    if len(veri)<15000: continue
                    dosya.write_bytes(veri); RESIM_SAYAC[0]+=1; s['hareket']=hareket; print(f'sahne illüstrasyonu üretildi (stil: {stil}, {"hareketli" if hareket else "sabit"})',flush=True); return True
        print('illüstrasyon yanıtında görsel yok'); return False
    except (requests.RequestException,KeyError,ValueError,TypeError,AttributeError,IndexError,SystemExit) as e:
        print('illüstrasyon hatası:',type(e).__name__,str(e)[:150]); return False
def hazirla(k,ad,koru=(),yasak=()):
    """k içindeki her sahneye 'gorsel' (dosya yolu veya boş) ve 'kaynak' ekler.
    Kalite düzeltmesinde: koru = dokunulmayacak sahne sıraları, yasak = bir daha kullanılmayacak fotoğraf sayfaları."""
    klasor=KOK/'cikti'/'_gorsel'/ad; klasor.mkdir(parents=True,exist_ok=True)
    try: ar=[[] for _ in otomatik.metinler(k)] if all(s.get('secili') for s in k['sahneler']) else sorgular(k)   # hepsi elle seçilmişse yapay zekâ çağrısı gerekmez
    except (AssertionError,KeyError,ValueError,TypeError,SystemExit) as e:
        print('arama ifadeleri alınamadı:',e); ar=[[s.get('latin') or s.get('ad') or k['baslik'], s.get('ad') or k['baslik']] for s in otomatik.metinler(k)]
    kullanilan=set(yasak); liste=otomatik.metinler(k); gemini_kesinti=0   # Gemini art arda yanıt vermezse konu atlanmaz, çalışma durur ve sonra yeniden denenir
    kullanilan|={liste[i]['kaynak']['sayfa'] for i in koru if liste[i].get('kaynak')}
    for i,s in enumerate(liste):
        if i in koru and s in k['sahneler'] and s.get('gorsel'): continue
        s['gorsel']=''; s.pop('kolaj',None); s.pop('kaynak',None); s.pop('cizim',None); s.pop('hareket',None); s.pop('parcalar',None); s['model']='kristal'
        if s is k['kanca'] or s is k['kapanis']: continue
        if s.get('secili') and s['secili'].get('sayfa') not in yasak:      # ekibin elle seçtiği fotoğraf: arama ve yapay zekâ kontrolü gerekmez
            try:
                a=s['secili']; veri=al(a['url']).content; dosya=klasor/f'{i:02}.jpg'; dosya.write_bytes(veri)
                s['gorsel']=dosya.relative_to(KOK).as_posix(); s['kaynak']={x:a[x] for x in ('ad','yazar','lisans','lisans_url','sayfa')}; kullanilan.add(a['sayfa'])
                print(f"görsel {i+1}/{len(liste)}: {a['ad']} (elle seçilmiş)",flush=True); continue
            except (requests.RequestException,KeyError,OSError) as e: print('seçili görsel alınamadı, aranacak:',type(e).__name__)
        if s.get('ciz') or s.get('hazir'): continue   # giriş/kapanış kolaj olur; 'ciz' sahnesi çizilir
        ozel=s.get('ara')
        for q in dict.fromkeys([*(ozel or []),*ar[i]]):
            try:
                bulunanlar=dogrudan(q)
                try: bulunanlar=[*bulunanlar[:3],*(madde_gorseli(q) if not ozel and q==ar[i][0] else []),*ara(q),*bulunanlar[3:]]
                except ValueError as e: print(str(e)[:120],flush=True)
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
        if not s['gorsel'] and not ozel and s.get('latin'):      # Commons'ta bulunamadı: türün iNaturalist fotoğrafı
            try:
                for a in [x for x in inat_gorselleri(s['latin']) if x['sayfa'] not in kullanilan][:3]:
                    if not dogrula_gorsel(s,k['baslik'],a): continue
                    veri=al(a['url']).content; dosya=klasor/f'{i:02}.jpg'; dosya.write_bytes(veri)
                    s['gorsel']=dosya.relative_to(KOK).as_posix(); s['kaynak']={x:a[x] for x in ('ad','yazar','lisans','lisans_url','sayfa')}
                    kullanilan.add(a['sayfa']); print('iNaturalist fotoğrafı kullanıldı:',s['latin'],flush=True); break
            except (requests.RequestException,AssertionError,KeyError,ValueError,TypeError,SystemExit) as e: print('iNaturalist hatası:',type(e).__name__,str(e)[:120])
        print(f"görsel {i+1}/{len(liste)}: {s.get('kaynak',{}).get('ad','bulunamadı')}",flush=True)
    foto=sum(bool(s['gorsel']) for s in k['sahneler'])
    if foto>=max(3,round(len(k['sahneler'])*.5)):   # konu üretilecekse eksik sahneleri çizimle tamamla
        for i,s in enumerate(liste):
            if s['gorsel'] or s not in k['sahneler']: continue
            h=None
            if s.get('hazir'):
                ad_=pathlib.Path(s['hazir']).name
                for yol in (KOK/s['hazir'],KOK/'konular'/ad_,KOK/ad_,KOK/'konular'/'cizim'/ad_):
                    if yol.exists(): h=yol; break
            if not (h and h.exists()) and not s.get('ciz'):
                png=klasor/f'{i:02}.png'
                if resim_uret(s,k['baslik'],png):
                    s['gorsel']=png.relative_to(KOK).as_posix(); s['cizim']=True; continue
            svg=temiz_svg(h.read_text(encoding='utf-8')) if h and h.exists() else (ciz(s,k['baslik']) if s.get('ciz') else ikon_sahne(s,k['baslik']))
            if svg:
                dosya=klasor/f'{i:02}.svg'; dosya.write_text(svg,encoding='utf-8')
                s['gorsel']=dosya.relative_to(KOK).as_posix(); s['cizim']=True; print(f'sahne {i+1}: çizim hazır',flush=True)
    # giriş (hook) ve kapanış: videodaki en iyi dört görselden hareketli kolaj
    dolu=sorted((s for s in k['sahneler'] if s['gorsel']),key=lambda s:(bool(s.get('cizim')),s['sira']))
    for s,parca in ((k['kanca'],dolu[:4]),(k['kapanis'],dolu[4:8] if len(dolu)>=8 else dolu[:4])):
        if parca:
            s['gorsel']=parca[0]['gorsel']; s['kolaj']=[x['gorsel'] for x in parca]
    print(f"gerçek görsel bulunan sahne: {foto}/{len(k["sahneler"])}, çizim: {sum(bool(s.get('cizim')) for s in k['sahneler'])}")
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
