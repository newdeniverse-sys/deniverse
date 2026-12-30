#!/usr/bin/env python3
"""Kalite kontrol: video yayınlanmadan ÖNCE izlenir ve dinlenir. Sorun varsa yalnızca sorunlu sahne düzeltilip video yeniden üretilir.
teknik(): boyut, süre, ses, siyah görüntü (yapay zekâ kullanmaz)  |  goz(): karelere bakar  |  kulak(): sesi yazıya döküp metinle karşılaştırır
'sorun' yayını durdurur ve düzeltilir; 'uyarı' yalnızca Telegram bildirimine yazılır."""
import re, sys, json, difflib, pathlib, subprocess
import otomatik
KOK=pathlib.Path(__file__).resolve().parent
TUR=3          # en çok 3 üretim: ilk + 2 düzeltme
ESIK=85        # göz kontrolünde en az bu kadar emin olunmalı
def sahne_adi(k,i):
    if i is None: return 'video'
    n=len(k['sahneler']); return 'giriş' if i==0 else 'kapanış' if i==n+1 else f'{i}. sahne'
def sorun(sahne,tur,neden): return {'sahne':sahne,'tur':tur,'neden':neden}
def ff(*a): return subprocess.run(['ffmpeg','-hide_banner','-nostats',*map(str,a)],capture_output=True)
def teknik(video,rapor):
    s=[]
    r=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type,width,height','-of','json',str(video)],capture_output=True,text=True)
    try: d=json.loads(r.stdout); sure=float(d['format']['duration'])
    except (ValueError,KeyError): return [sorun(None,'video','video dosyası açılmıyor')]
    v=next((x for x in d['streams'] if x['codec_type']=='video'),None); sesli=any(x['codec_type']=='audio' for x in d['streams'])
    if not v or (v['width'],v['height'])!=(1080,1920): s.append(sorun(None,'video','görüntü boyutu yanlış'))
    toplam=sum(x['dur'] for x in rapor)
    if abs(sure-toplam)>.7: s.append(sorun(None,'video',f'süre {sure:.1f} sn, olması gereken {toplam:.1f} sn'))
    if not 12<=sure<=75: s.append(sorun(None,'video',f'süre normal değil ({sure:.0f} sn)'))
    cikti=ff('-i',video,'-vf','scale=270:-2,blackdetect=d=0.3:pic_th=0.97:pix_th=0.08','-af','volumedetect','-f','null','-').stderr.decode('utf-8','ignore')
    for a in re.findall(r'black_start:([\d.]+)',cikti):
        i=next((j for j,x in enumerate(rapor) if x['bas']<=float(a)+.05<x['bas']+x['dur']),None); s.append(sorun(i,'video','siyah görüntü var'))
    ort=re.search(r'mean_volume: (-?[\d.]+)',cikti)
    if not sesli or not ort or float(ort[1])<-32: s.append(sorun(None,'video','ses yok ya da çok kısık'))
    for i,x in enumerate(rapor):      # seslendirme: boş, kesik ya da takılmış mı?
        hiz=x['konusma']/max(len(x['metin']),1)
        if x['guc']<.004 or not .025<=hiz<=.2: s.append(sorun(i,'ses',f'seslendirme bozuk ({x["konusma"]:.1f} sn)'))
    return s
def kareler(video,rapor):
    return [ff('-ss',f"{x['bas']+x['dur']*.6:.2f}",'-i',video,'-frames:v','1','-vf','scale=540:-2','-q:v','4','-f','image2pipe','-c:v','mjpeg','-').stdout for x in rapor]
TASARIM='''Tasarım böyle, bunlar sorun DEĞİL: bulanık arka plan, fotoğrafın çerçeve içinde kırpılması, üstteki ince ilerleme çubukları, eğik renkli kutu, altyazıda cümlenin yalnızca 1-3 sözcüğünün görünmesi, giriş ve kapanışta dört fotoğraflı kolaj ile soru işareti, "TEMSİLİ ÇİZİM" etiketi, kanal adı ve ABONE OL kartı.
Şunlara bak:
- "bozuk": fotoğraf alanı boş, siyah, tek renk, yarım yüklenmiş ya da ne olduğu hiç seçilemiyor; veya fotoğraf yerine yalnızca soru işareti var (giriş/kapanış hariç).
- "yazi": bir yazı ekrandan taşıyor, kesiliyor, başka yazının üstüne biniyor ya da okunmuyor.
- "uyumsuz": fotoğraf cümlede anlatılan şeyle açıkça ilgisiz (izleyici "bu ne alaka" der). Dolaylı ama mantıklı bağlantı uyumsuz sayılmaz.'''
def goz(k,video,rapor):
    """Her sahneden bir kareye bakar. İşaretlenen kare tek başına ikinci kez sorulur; ikisi de aynı şeyi derse geçerlidir."""
    kare=kareler(video,rapor); liste=otomatik.metinler(k)
    anlat='\n'.join(f"{i}: {s.get('ad') or ('giriş' if i==0 else 'kapanış')} — {s['metin']}" for i,s in enumerate(liste))
    alan='{"sahne":0,"bozuk":false,"yazi":false,"uyumsuz":false,"emin":0-100,"neden":"kısa Türkçe açıklama"}'
    def sor(istem,r): 
        c=otomatik.gemini(istem,resimler=[('image/jpeg',b) for b in r],en_cok=3,azalt=True)
        c=c.get('sahneler',c) if isinstance(c,dict) else c
        return c if isinstance(c,list) else [c]
    ilk=sor(f'''Yayından önce bir dikey bilgi videosunu denetliyorsun. Konu: {k['baslik']}
Ekteki {len(kare)} kare sırayla şu sahnelerden (0'dan başlar):\n{anlat}\n{TASARIM}
Her kare için bir öğe ver. Yalnızca {{"sahneler":[{alan}]}} JSON döndür.''',kare)
    s,u=[],[]
    for x in ilk:
        i=int(x['sahne']); tur=[t for t in ('bozuk','yazi','uyumsuz') if x.get(t) is True]
        if not tur or int(x.get('emin') or 0)<ESIK or not 0<=i<len(liste): continue
        y=sor(f'''Bir dikey bilgi videosunun karesini denetliyorsun. Konu: {k['baslik']}
Sahne: {liste[i].get('ad') or ('giriş' if i==0 else 'kapanış')} — {liste[i]['metin']}\n{TASARIM}
Önce karede gerçekte ne gördüğünü belirle, sonra karar ver. Yalnızca {alan} JSON döndür.''',[kare[i]])[0]
        tur=[t for t in tur if y.get(t) is True and int(y.get('emin') or 0)>=ESIK]
        if not tur: print(f'göz kontrolü: {sahne_adi(k,i)} ikinci bakışta temiz',flush=True); continue
        neden=str(y.get('neden') or x.get('neden') or '')[:140]
        ic=0<i<len(liste)-1     # giriş ve kapanış diğer sahnelerin fotoğraflarını kullanır, tek başına düzeltilemez
        if ic and ('bozuk' in tur or 'uyumsuz' in tur and not elle(liste[i])): s.append(sorun(i,'gorsel',neden))
        else: u.append(f'{sahne_adi(k,i)}: {neden}')
    return s,u
def elle(s): return bool(s.get('secili')) and (s.get('kaynak') or {}).get('sayfa')==s['secili'].get('sayfa')
def sozcukler(m): return re.findall(r'[a-zçğıöşüâîû]+',m.replace('İ','i').replace('I','ı').lower())
def kulak(k,video,rapor):
    """Sesi yazıya döktürür; bir sahnenin sözcüklerinin yarısından azı duyuluyorsa seslendirme yenilenir."""
    mp3=ff('-i',video,'-vn','-ac','1','-b:a','64k','-f','mp3','-').stdout
    c=otomatik.gemini('Ekteki Türkçe seslendirmeyi baştan sona, duyduğun gibi yazıya dök. Tahmin ekleme; duymadığını yazma. Yalnızca {"metin":"..."} JSON döndür.',resimler=[('audio/mp3',mp3)],en_cok=3,azalt=True)
    duyulan=set(sozcukler(str(c['metin']))); s=[]
    for i,x in enumerate(rapor):
        w=[z for z in sozcukler(x['metin']) if len(z)>2]
        if len(w)<3: continue
        oran=sum(z in duyulan or bool(difflib.get_close_matches(z,duyulan,1,.75)) for z in w)/len(w)
        if oran<.5: s.append(sorun(i,'ses',f'cümlenin yalnızca %{oran*100:.0f} kadarı duyuluyor'))
    if len(s)>len(rapor)/2: raise ValueError('döküm güvenilir değil')   # ses gerçekten yoksa teknik kontrol yakalar
    return s
def kontrol(k,video,rapor):
    s=teknik(video,rapor); y=KOK/'cikti'/'yedek_ses.txt'; u=['anlatıcı sesi alınamadı, yedek ses kullanıldı'] if y.exists() else []; y.unlink(missing_ok=True)
    if any(x['tur']=='video' for x in s): return s,u       # görüntü dosyası bozuksa yapay zekâya sormanın anlamı yok
    for ad,f in (('göz',lambda: goz(k,video,rapor)),('kulak',lambda: (kulak(k,video,rapor),[]))):
        try: a,b=f(); s+=a; u+=b; print(f'{ad} kontrolü: {len(a)} sorun, {len(b)} uyarı',flush=True)
        except (Exception,SystemExit) as e: u.append(f'{ad} kontrolü yapılamadı'); print(f'::warning::{ad} kontrolü yapılamadı: {type(e).__name__} {str(e)[:150]}',flush=True)
    return s,u
def duzelt(k,ad,sorunlar,rapor,yasak):
    """Yalnızca sorunlu sahneleri değiştirir; sağlam sahneler önbellekten gelir."""
    import medya
    from motor import tts
    liste=otomatik.metinler(k); is_=KOK/'cikti'/('_'+ad)
    if any(x['tur']=='video' for x in sorunlar):
        for f in is_.glob('*.mp4'): f.unlink()
    for x in sorunlar:
        if x['tur']=='ses':
            tts.yol(liste[x['sahne']]['metin'],KOK/'cikti'/'_tts').unlink(missing_ok=True)
            tts.anlatim_yolu([s['metin'] for s in liste],KOK/'cikti'/'_tts').unlink(missing_ok=True)      # bütün anlatım yeniden okunur
    kotu={x['sahne'] for x in sorunlar if x['tur']=='gorsel'}
    if kotu:
        yasak|={liste[i]['kaynak']['sayfa'] for i in kotu if liste[i].get('kaynak')}
        medya.hazirla(k,ad,koru=set(range(len(liste)))-kotu,yasak=yasak)
def uret_kontrollu(yol,ad):
    """Üret → kontrol et → gerekirse düzelt ve yeniden üret. Döner: (geçti mi, Telegram notu)"""
    gecmis=[]; yasak=set()
    for tur in range(1,TUR+1):
        subprocess.run([sys.executable,str(KOK/'uret.py'),str(yol)],check=True)
        k=json.loads(yol.read_text(encoding='utf-8')); rapor=json.loads((KOK/'cikti'/('_'+ad)/'rapor.json').read_text(encoding='utf-8'))
        s,u=kontrol(k,KOK/'cikti'/f'{ad}.mp4',rapor)
        for x in s: print(f"KALİTE SORUNU ({tur}. üretim) {sahne_adi(k,x['sahne'])}: {x['neden']}",flush=True)
        for x in u: print('kalite uyarısı:',x,flush=True)
        metin='; '.join(f"{sahne_adi(k,x['sahne'])}: {x['neden']}" for x in s)
        if not s:
            n='🔍 Kalite kontrol: geçti'+(f' ({len(gecmis)} kez düzeltildi)\nDüzeltilen: '+' / '.join(gecmis) if gecmis else '')+(f"\n⚠️ Göz at: {'; '.join(u)}" if u else '')
            print(n,flush=True); return True,n
        gecmis.append(metin)
        if tur<TUR:
            duzelt(k,ad,s,rapor,yasak); yol.write_text(json.dumps(k,ensure_ascii=False,indent=1),encoding='utf-8')
    return False,f"⛔ Kalite kontrolden geçemedi, yayınlanmadı: {k['baslik']}\nSon sorun: {metin}"
