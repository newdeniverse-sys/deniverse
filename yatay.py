#!/usr/bin/env python3
"""Akşam (günün 3. videosundan sonra) Shorts'lardan birini yatay (16:9) normal video olarak da yükler.
Sıra: 1. gün o günün 1., 2. gün 2., 3. gün 3. videosu; 4. gün 2. günün 1.'i, 5. gün 2. günün 2.'si ... (gün = ceil(n/3), sıra = (n-1)%3)
Ortam: GH_TOKEN, GITHUB_REPOSITORY, YT_*, GEMINI_API_KEY, YT_GIZLILIK"""
import os, re, sys, json, zipfile, pathlib, subprocess, datetime, tempfile
import otomatik, yukle
KOK=pathlib.Path(__file__).resolve().parent
DURUM=KOK/'yatay_durum.json'
TR=datetime.timezone(datetime.timedelta(hours=3))
def gun(t): return datetime.datetime.fromisoformat(t.replace('Z','+00:00')).astimezone(TR).date().isoformat()
def artifactlar():
    r=subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts?per_page=100",'--paginate','-q',
        '.artifacts[]|select(.expired==false and (.name|startswith("video-")))|[.id,.created_at]|@tsv'],capture_output=True,text=True,check=True).stdout
    liste=sorted((l.split('\t')[1],int(l.split('\t')[0])) for l in r.splitlines() if l.strip())
    gunler={}
    for t,i in liste: gunler.setdefault(gun(t),[]).append(i)
    return gunler
def yatay_video(giris,cikis):
    f='[0:v]split[a][b];[a]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=40:6,eq=brightness=-0.08[bg];[b]scale=-2:1080[fg];[bg][fg]overlay=(W-w)/2:0,format=yuv420p'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(giris),'-filter_complex',f,'-c:v','libx264','-crf','21','-preset','veryfast','-c:a','copy','-movflags','+faststart',str(cikis)],check=True)
def yatay_resim(giris,cikis):
    f='[0:v]split[a][b];[a]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,boxblur=30:5,eq=brightness=-0.1[bg];[b]scale=-2:720[fg];[bg][fg]overlay=(W-w)/2:0'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(giris),'-filter_complex',f,'-frames:v','1','-q:v','3',str(cikis)],check=True)
def txt_oku(yol):
    t=yol.read_text(encoding='utf-8')
    b=re.search(r'BAŞLIK:\n(.*?)\n\nAÇIKLAMA:\n(.*?)\n\nETİKETLER:\n(.*)',t,re.S)
    return b.group(1).strip(),b.group(2).strip(),[e.strip() for e in b.group(3).split(',') if e.strip()]
YORUM_YEDEK=''   # kısa sürümün yorum dosyası yoksa Gemini'den gelen yatay-sürüm yorumu
def metin(baslik,aciklama,etiket):
    global YORUM_YEDEK
    i=aciklama.find('\n\n#'); govde,kuyruk=(aciklama[:i],aciklama[i:]) if i>=0 else (aciklama,'')
    kuyruk=re.sub(r'\s*#shorts\b','',kuyruk,flags=re.I)
    kuyruk=re.sub(r'\s*Ses: yapay zek[âa]\.?','',kuyruk)
    try:
        m=otomatik.gemini(f'''Aşağıdaki kısa dikey videonun YATAY, normal YouTube sürümü için başlık ve açıklama yaz. Başlık ve açıklama özgün olsun, kısa sürümünkini tekrar etmesin.
Kısa sürüm başlığı: {baslik}
Kısa sürüm açıklaması: {govde}
Yalnızca JSON döndür: {{"baslik":"en çok 70 karakter, merak uyandıran, yanıltıcı olmayan, farklı kelimelerle","aciklama":"3-4 cümle, ilk cümlesinde ana arama kelimesi, sonda yorum sorusu","yorum":"kanal sahibinin videonun altına yazacağı ilk yorum: konuya özgü tek bir soru, ardından doğal bir takip çağrısı; 1-3 emoji, en çok 230 karakter, hashtag ve bağlantı yok"}}
Metinde olmayan bilgi ekleme; #shorts yazma.''',hafif=True)
        b=yukle.temiz(m['baslik']); g=str(m['aciklama']).replace('<','').replace('>','').strip(); assert b and g and b!=baslik
        YORUM_YEDEK=yukle.temiz(m.get('yorum',''))[:300]
    except (Exception,SystemExit) as e:
        print('Yatay metin üretilemedi, kısa sürümünki kullanılıyor:',type(e).__name__); b=baslik+' (Tam Video)'; g=govde
    g=g.encode()[:max(200,4950-len(kuyruk.encode()))].decode('utf-8','ignore')+kuyruk
    return {'title':yukle.kirp(b,100),'description':g,'tags':[e for e in etiket if e.lower()!='shorts'],'categoryId':'27','defaultLanguage':'tr','defaultAudioLanguage':'tr'}
def main():
    bugun=datetime.datetime.now(TR).date().isoformat()
    durum=json.loads(DURUM.read_text()) if DURUM.exists() else None
    if durum and durum.get('son')==bugun: print('Bugün yatay video zaten yüklendi.'); return
    gunler=artifactlar()
    if len(gunler.get(bugun,[]))<3: print('Bugün henüz 3 video yok, yatay video atlandı.'); return
    if not durum: durum={'baslangic':bugun,'n':0,'son':''}
    gunler=[g for g in sorted(gunler.items()) if g[0]>=durum['baslangic']]
    n=durum['n']+1; gi,vi=(n-1)//3,(n-1)%3
    if gi>=len(gunler): sys.exit(f'Kaynak gün bulunamadı (n={n})')
    tarih,idler=gunler[gi]; kimlik=idler[min(vi,len(idler)-1)]
    print(f'Yatay video #{n}: {tarih} gününün {vi+1}. videosu (artifact {kimlik})',flush=True)
    d=pathlib.Path(tempfile.mkdtemp()); z=d/'a.zip'
    with z.open('wb') as f: f.write(subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{kimlik}/zip"],capture_output=True,check=True).stdout)
    zipfile.ZipFile(z).extractall(d/'x')
    mp4=next((d/'x').rglob('*.mp4')); jpg=mp4.with_suffix('.jpg'); txt=mp4.with_suffix('.txt')
    baslik,aciklama,etiket=txt_oku(txt)
    snippet=metin(baslik,aciklama,etiket)
    yv=d/'yatay.mp4'; yr=d/'yatay.jpg'; yatay_video(mp4,yv); yatay_resim(jpg,yr)
    v=yukle.yukle(yv,snippet,os.getenv('YT_GIZLILIK') or 'private',yr)
    print('Yatay video yüklendi:',snippet['title'],'| https://youtu.be/'+v['id'])
    yf=mp4.with_suffix('.yorum.txt'); yorum=yf.read_text(encoding='utf-8').strip() if yf.exists() else ''
    yorum=yorum or YORUM_YEDEK or 'Sence en şaşırtıcı olanı hangisiydi? 🤔 Yorumlara yaz 👇 Daha fazlası için takip et! 🌍'
    ok=yukle.yorum_yaz(v['id'],yorum)
    durum.update(n=n,son=bugun); DURUM.write_text(json.dumps(durum),encoding='utf-8')
    subprocess.run([sys.executable,str(KOK/'bildir.py'),'basari','🎬 Yatay (normal) video yüklendi: '+snippet['title']+'\nhttps://youtu.be/'+v['id']+('\n💬 İlk yorum yazıldı, sabitlemeyi unutma.' if ok else '\n💬 Yorum otomatik yazılamadı. Şunu yapıştırıp sabitle:\n'+yorum)])
if __name__=='__main__':
    try: main()
    except BaseException as e:
        print('::warning::Yatay video hatası:',repr(e)[:300])
        subprocess.run([sys.executable,str(KOK/'bildir.py'),'hata','⚠️ Yatay video yüklenemedi: '+repr(e)[:200]])
