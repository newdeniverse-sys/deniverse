#!/usr/bin/env python3
"""Haftalık uzun derleme: son 7 günün Shorts videolarını tek bir yatay (16:9) videoda birleştirip yükler.
Açıklamaya bölüm zaman damgaları (YouTube bölümleri), bilgi kaynakları ve görsel lisans atıfları yazılır.
Ortam: GH_TOKEN, GITHUB_REPOSITORY, YT_*, YT_GIZLILIK ; isteğe bağlı GUN (varsayılan 7), DENEME=evet (yüklemeden yalnızca üretir)"""
import os, re, sys, json, zipfile, pathlib, subprocess, datetime, tempfile
import yukle, yatay
KOK=pathlib.Path(__file__).resolve().parent
TR=datetime.timezone(datetime.timedelta(hours=3))
def sure(f):
    return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(f)],capture_output=True,text=True,check=True).stdout)
def zaman(s): s=int(s); return f'{s//60:02}:{s%60:02}'
def videolar(gun):
    sinir=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=gun)
    r=subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts?per_page=100",'-q',
        '.artifacts[]|select(.expired==false and (.name|startswith("video-")))|[.id,.created_at]|@tsv'],capture_output=True,text=True,check=True).stdout
    L=[]
    for l in r.splitlines():
        i,t=l.split('\t')
        if datetime.datetime.fromisoformat(t.replace('Z','+00:00'))>=sinir: L.append((t,int(i)))
    return [i for _,i in sorted(L)]
def indir(i,z):
    z.write_bytes(subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{i}/zip"],capture_output=True,check=True).stdout)
def ayir(aciklama):
    """Shorts açıklamasından gövde, bilgi kaynağı ve görsel atıf satırlarını ayırır."""
    kaynak=re.findall(r'^Bilgi kaynağı:.*$',aciklama,re.M)
    gi=aciklama.find('Görseller:')
    gorsel=aciklama[gi:].strip() if gi>=0 else ''
    return kaynak,gorsel
def main():
    gun=int(os.getenv('GUN') or 7); d=pathlib.Path(tempfile.mkdtemp())
    ids=videolar(gun)
    if len(ids)<3: print(f'Son {gun} günde yalnızca {len(ids)} video var, derleme atlandı.'); return
    parcalar=[]; bolum=[]; kaynaklar=[]; gorseller=[]; etiketler=[]; t=0.0; kapak=None
    for n,i in enumerate(ids):
        z=d/f'{n}.zip'; indir(i,z)
        x=d/f'x{n}'; zipfile.ZipFile(z).extractall(x)
        mp4=next((m for m in x.rglob('*.mp4') if not m.name.endswith('_seslendirmesiz.mp4')),None)
        if not mp4 or not mp4.with_suffix('.txt').exists(): continue
        try: baslik,aciklama,etiket=yatay.txt_oku(mp4.with_suffix('.txt'))
        except AttributeError: continue
        baslik=re.sub(r'\s*\|.*$','',baslik).strip()          # "| Seri #3" ekini at
        y=d/f'y{n}.mp4'; yatay.yatay_video(mp4,y)
        if kapak is None and mp4.with_suffix('.jpg').exists(): kapak=mp4.with_suffix('.jpg')
        bolum.append(f'{zaman(t)} {baslik}'); t+=sure(y); parcalar.append(y)
        k,g=ayir(aciklama); kaynaklar+=[s for s in k if s not in kaynaklar]; gorseller.append(g) if g else None
        etiketler+=[e for e in etiket if e.lower()!='shorts' and e not in etiketler]
    if len(parcalar)<3: print('Derlenecek yeterli video yok.'); return
    liste=d/'liste.txt'; liste.write_text(''.join(f"file '{p}'\n" for p in parcalar))
    son=d/'haftalik.mp4'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(liste),'-c:v','libx264','-preset','veryfast','-crf','21',
        '-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart',str(son)],check=True)
    hafta=datetime.datetime.now(TR).strftime('%d.%m.%Y')
    baslik=yukle.kirp(f'{len(parcalar)} Merak Edilen Soru Tek Videoda: '+', '.join(re.sub(r'\?$','',b.split(' ',1)[1]) for b in bolum[:2])+' ve dahası',100)
    govde=(f'Bu hafta kanalda yanıtladığımız {len(parcalar)} soru tek videoda. Her gün yeni bir soru için abone ol!\n\n'
        +'\n'.join(bolum)+'\n\n'+'\n'.join(kaynaklar)+'\n\n#NewDeniverse #bilim #ilginçbilgiler\n\n'+'\n\n'.join(gorseller))
    govde=govde.replace('<','').replace('>','').encode()[:4900].decode('utf-8','ignore')
    snippet={'title':baslik,'description':govde,'tags':etiketler[:30],'categoryId':'27','defaultLanguage':'tr','defaultAudioLanguage':'tr'}
    print(json.dumps(snippet,ensure_ascii=False,indent=1)[:3000],flush=True)
    if os.getenv('DENEME')=='evet':
        cik=KOK/'cikti'; cik.mkdir(exist_ok=True); son.rename(cik/'haftalik.mp4'); print('Deneme: yüklenmedi, cikti/haftalik.mp4'); return
    yr=None
    if kapak: yr=d/'kapak.jpg'; yatay.yatay_resim(kapak,yr)
    v=yukle.yukle(son,snippet,os.getenv('YT_GIZLILIK') or 'private',yr)
    link='https://youtu.be/'+v['id']; print('Haftalık derleme yüklendi:',baslik,link)
    yorum='Bu haftanın sorularından hangisi seni en çok düşündürdü? Numarasını yaz 👇 Her gün yeni soru için abone ol 🔔'
    ok=yukle.yorum_yaz(v['id'],yorum)
    subprocess.run([sys.executable,str(KOK/'bildir.py'),'basari','🎬 Haftalık derleme yüklendi: '+baslik+'\n'+link+('\n💬 İlk yorum yazıldı, sabitlemeyi unutma.' if ok else '\n💬 Yorumu elle yaz ve sabitle:\n'+yorum)])
if __name__=='__main__':
    try: main()
    except BaseException as e:
        print('::error::Haftalık derleme hatası:',repr(e)[:300])
        subprocess.run([sys.executable,str(KOK/'bildir.py'),'hata','⚠️ Haftalık derleme yüklenemedi: '+repr(e)[:200]]); raise
