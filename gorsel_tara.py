"""Bekleyen senaryolar için Wikimedia Commons adaylarını toplar (yapay zekâ kullanmaz): konu başına bir önizleme + aday listesi.
Ekip en doğru fotoğrafı elle seçip senaryoya 'secili' olarak yazar; üretim o zaman arama yapmaz."""
import io,json,re,sys,pathlib,requests
from PIL import Image,ImageDraw
import medya
KOK=pathlib.Path(__file__).resolve().parent; C=KOK/'cikti'/'tara'; C.mkdir(parents=True,exist_ok=True)
def dosya(konu): return re.sub(r'[^a-z0-9]+','_',konu.lower().translate(str.maketrans('çğıöşü','cgiosu'))).strip('_')[:50]
if 'onizle' in sys.argv:      # seçilmiş fotoğraflarla gerçek kareleri üretir (Gemini ve seslendirme kullanmaz)
    import subprocess
    for konu in [s.strip() for s in (KOK/'kuyruk.txt').read_text(encoding='utf-8').splitlines() if s.strip() and not s.startswith('#')]:
        ad=dosya(konu); y=KOK/'konular'/f'{ad}.json'
        if not y.exists(): continue
        k=json.loads(y.read_text(encoding='utf-8'))
        if not all(s.get('secili') for s in k['sahneler']): print('ATLANDI (eksik seçim):',ad); continue
        n=medya.hazirla(k,ad); print('ONIZLEME',ad,n,flush=True)
        g=KOK/'konular'/'zz_onizleme.json'; g.write_text(json.dumps(k,ensure_ascii=False),encoding='utf-8')
        subprocess.run([sys.executable,'uret.py',str(g),'--kare'],cwd=KOK,check=True); g.unlink()
        L=sorted((KOK/'cikti'/'_zz_onizleme').glob('k*.jpg')); o=Image.new('RGB',(270*len(L),480))
        for j,x in enumerate(L): o.paste(Image.open(x).resize((270,480)),(270*j,0)); x.unlink()
        o.save(C/f'onizleme_{ad}.jpg',quality=82)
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
        for q in s.get('ara') or [s['ad']]:
            for a in medya.dogrudan(q): adaylar.setdefault(a['sayfa'],a)
        if len(adaylar)<4:
            for q in s.get('ara') or [s['ad']]:
                try:
                    for a in medya.ara(q): adaylar.setdefault(a['sayfa'],a)
                except Exception as e: print('arama hatası',q,str(e)[:80])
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
