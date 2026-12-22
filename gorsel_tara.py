"""Bekleyen senaryolar için Wikimedia Commons adaylarını toplar (yapay zekâ kullanmaz): konu başına bir önizleme + aday listesi.
Ekip en doğru fotoğrafı elle seçip senaryoya 'secili' olarak yazar; üretim o zaman arama yapmaz."""
import io,json,re,sys,pathlib,requests
from PIL import Image,ImageDraw
import medya
KOK=pathlib.Path(__file__).resolve().parent; C=KOK/'cikti'/'tara'; C.mkdir(parents=True,exist_ok=True)
def dosya(konu): return re.sub(r'[^a-z0-9]+','_',konu.lower().translate(str.maketrans('çğıöşü','cgiosu'))).strip('_')[:50]
if len(sys.argv)>1:      # teşhis: python gorsel_tara.py teshis
    for q in ('Mars sunset','Hagia Sophia interior','Falkirk Wheel boat','Helicobacter pylori'):
        p={'action':'query','format':'json','generator':'search','gsrsearch':q+' filetype:bitmap','gsrnamespace':6,'gsrlimit':50,**medya.BILGI}; ek={}
        for n in range(6):
            r=medya.al(medya.API,params={**p,**ek}); d=r.json(); pg=d.get('query',{}).get('pages',{}).values()
            ii=[s['imageinfo'][0] for s in pg if s.get('imageinfo')]
            print(q,n,'durum',r.status_code,'sayfa',len(pg),'bilgi',len(ii),'ext',sum('extmetadata' in x for x in ii),'thumb',sum('thumburl' in x for x in ii),'devam',d.get('continue'),'hata',d.get('error'),'uyari',str(d.get('warnings'))[:200],flush=True)
            if n==0: print('   lisans',sorted({x.get('extmetadata',{}).get('LicenseShortName',{}).get('value','YOK') for x in ii}),{x['mime'] for x in ii})
            ek=d.get('continue') or {}
            if not ek: break
    sys.exit()
EN,BOY,N=230,175,16
hepsi={}
for konu in [s.strip() for s in (KOK/'kuyruk.txt').read_text(encoding='utf-8').splitlines() if s.strip() and not s.startswith('#')]:
    y=KOK/'konular'/f'{dosya(konu)}.json'
    if not y.exists(): continue
    k=json.loads(y.read_text(encoding='utf-8')); ss=k['sahneler']; hepsi[y.stem]=[]
    sayfa=Image.new('RGB',(EN*8,(BOY+18)*2*len(ss)),(20,20,20)); d=ImageDraw.Draw(sayfa)
    for i,s in enumerate(ss):
        adaylar={}
        for n,q in enumerate(s.get('ara') or [s['ad']]):
            try:
                for a in ([*medya.madde_gorseli(q),*medya.ara(q)] if n==0 else medya.ara(q)): adaylar.setdefault(a['sayfa'],a)
            except Exception as e: print('arama hatası',q,type(e).__name__)
        gor=[set(a['sayfa'] for a in x) for x in hepsi[y.stem]]
        L=[a for a in adaylar.values() if not any(a['sayfa'] in g for g in gor)][:N]; hepsi[y.stem].append(L)
        for j,a in enumerate(L):
            try:
                im=Image.open(io.BytesIO(medya.al(re.sub(r'/\d+px-','/330px-',a['url'])).content)).convert('RGB'); im.thumbnail((EN-4,BOY)); sayfa.paste(im,(j%8*EN,(2*i+j//8)*(BOY+18)))
            except Exception as e: print('önizleme hatası',type(e).__name__,a['ad'][:50])
            d.text((j%8*EN+2,(2*i+j//8)*(BOY+18)+BOY+3),f"{i}.{j} {a['ad'][:30]}".encode('latin-1','replace').decode('latin-1'),fill=(255,255,0))
        print(y.stem,i,len(L),flush=True)
    sayfa.save(C/f'{y.stem}.jpg',quality=80)
(C/'adaylar.json').write_text(json.dumps(hepsi,ensure_ascii=False,indent=1),encoding='utf-8')
