#!/usr/bin/env python3
"""Arşivdeki (Actions artifact) eski Shorts videolarını sırayla Instagram Reels olarak yayınlar.
Her çalıştırmada `adet` kadar video; KESIM tarihinden önce üretilenler. Bitince bitti=true yazar.
Ortam: GH_TOKEN, GITHUB_REPOSITORY, IG_ACCESS_TOKEN, IG_USER_ID, TELEGRAM_*"""
import os, re, sys, json, zipfile, pathlib, subprocess, tempfile, datetime, difflib
import instagram
KOK=pathlib.Path(__file__).resolve().parent
DURUM=KOK/'ig_eski_durum.json'
KESIM=datetime.datetime(2026,12,11,18,0,tzinfo=datetime.timezone(datetime.timedelta(hours=3)))   # bu andan sonrakiler normal akışla yayınlanır
def cikti(k,v):
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f: f.write(f'{k}={v}\n')
def artifactlar():
    r=subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts?per_page=100",'--paginate','-q',
        '.artifacts[]|select(.expired==false and (.name|startswith("video-")))|[.id,.created_at,.name]|@tsv'],capture_output=True,text=True,check=True).stdout
    ls=[]
    for l in r.splitlines():
        if not l.strip(): continue
        i,t,n=l.split('\t'); ls.append((datetime.datetime.fromisoformat(t.replace('Z','+00:00')),int(i),n))
    return sorted(ls)
def txt_oku(yol,mp4=None):
    """Başlık+açıklama: önce .txt (güncel biçim), sonra gevşek ayrıştırma, son çare konular/<ad>.json. Bulamazsa None."""
    try: ham=yol.read_text(encoding='utf-8-sig').replace('\r\n','\n') if yol.exists() else ''
    except Exception: ham=''
    b=re.search(r'BAŞLIK:\s*\n(.*?)\n\s*AÇIKLAMA:\s*\n(.*?)\n\s*ETİKETLER?:',ham,re.S) or re.search(r'BAŞLIK:\s*\n(.*?)\n\s*AÇIKLAMA:\s*\n(.*)',ham,re.S)
    if b and b.group(1).strip() and b.group(2).strip(): return b.group(1).strip(),b.group(2).strip()
    if mp4 is not None:
        kj=KOK/'konular'/(mp4.stem+'.json')
        if kj.exists():
            try:
                k=json.loads(kj.read_text(encoding='utf-8')); bs=str(k.get('baslik','')).strip()
                if bs:
                    ac=str(k.get('aciklama') or bs).strip()
                    if '#' not in ac: ac+='\n\n#bilgi #şaşırtıcı #ilginçbilgiler'
                    try:
                        import medya; kn=medya.kunye(k)
                        if kn: ac+='\n\n'+kn
                    except Exception: pass
                    print(f'{mp4.stem}: .txt okunamadı, konular/ kaydı kullanıldı')
                    return bs,ac
            except Exception as e: print('konular kaydı okunamadı:',type(e).__name__)
    print('::warning::Metin okunamadı. txt başı:',repr(ham[:200])); return None
def benzer(a,b):
    """Aynı konunun farklı başlıklı kopyalarını yakalar (büyük/küçük harf ve noktalama yok sayılır)."""
    n=lambda s: re.sub(r'[^a-z0-9ğüşıöç ]','',s.replace('İ','i').replace('I','ı').lower()).strip()
    a,b=n(a),n(b)
    if a==b or difflib.SequenceMatcher(None,a,b).ratio()>=.72: return True
    ka=lambda s:{w[:5] for w in s.split() if len(w)>=5}
    x,y=ka(a),ka(b)
    return bool(x and y) and len(x&y)/len(x|y)>=.45
def bildir(msg): instagram.bildir(msg)
def main():
    adet=int(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1].isdigit() else 1
    if not os.getenv('IG_ACCESS_TOKEN') or not os.getenv('IG_USER_ID'): sys.exit('Instagram anahtarları yok.')
    d=json.loads(DURUM.read_text(encoding='utf-8')) if DURUM.exists() else {}
    d.setdefault('yapildi',[]); d.setdefault('deneme',{}); d.setdefault('basliklar',[])
    sira=[a for a in artifactlar() if a[0]<KESIM]
    kalan=[a for a in sira if a[1] not in d['yapildi'] and d['deneme'].get(str(a[1]),0)<3]
    print(f'Arşivde {len(sira)} eski video, yapılan {len(d["yapildi"])}, kalan {len(kalan)}',flush=True)
    islenen=0
    for t,kimlik,ad in list(kalan):
        if islenen>=adet: break
        tmp=pathlib.Path(tempfile.mkdtemp()); z=tmp/'a.zip'
        with z.open('wb') as f: f.write(subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{kimlik}/zip"],capture_output=True,check=True).stdout)
        zipfile.ZipFile(z).extractall(tmp/'x')
        mp4=next((tmp/'x').rglob('*.mp4'),None)
        if not mp4:
            print(f'::warning::{ad}: video/metin dosyası yok, atlandı'); d['yapildi'].append(kimlik); kalan.remove((t,kimlik,ad)); continue
        bulunan=txt_oku(mp4.with_suffix('.txt'),mp4)
        if not bulunan:
            d['deneme'][str(kimlik)]=3; kalan.remove((t,kimlik,ad)); print(f'::warning::{ad}: metin bulunamadı, atlandı'); continue
        baslik,aciklama=bulunan
        if any(benzer(baslik,x) for x in d['basliklar']):
            print(f'{ad}: aynı başlık daha önce yüklenmiş, atlandı'); d['yapildi'].append(kimlik); kalan.remove((t,kimlik,ad)); continue
        try:
            mid,link=instagram.yayinla(mp4,instagram.yazi({'title':baslik,'description':aciklama}),os.environ['IG_ACCESS_TOKEN'],os.environ['IG_USER_ID'])
        except Exception as e:
            d['deneme'][str(kimlik)]=d['deneme'].get(str(kimlik),0)+1
            print('::error::Instagram (arşiv) hatası:',e); bildir(f'⚠️ Eski video Instagram\'a yüklenemedi: {baslik}\n{str(e)[:300]}')
            DURUM.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf-8'); cikti('bitti','false'); sys.exit(1)
        d['yapildi'].append(kimlik); d['basliklar'].append(baslik); kalan.remove((t,kimlik,ad)); islenen+=1
        print('Yayınlandı:',baslik,link,flush=True)
        bildir(f'📸 Instagram Reels (arşiv): {baslik}\n{link}\nKalan eski video: {len(kalan)}')
    DURUM.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf-8')
    if not kalan:
        bildir('✅ Eski videoların Instagram yüklemesi tamamlandı. Bu iş akışı kapatılıyor.'); cikti('bitti','true')
    else: cikti('bitti','false')
if __name__=='__main__': main()
