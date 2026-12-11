#!/usr/bin/env python3
"""Son üretilen Shorts'u Instagram Reels olarak yayınlar (Instagram API + Facebook Login, resumable upload).
Ortam: IG_ACCESS_TOKEN (süresiz Sayfa token'ı), IG_USER_ID ; isteğe bağlı IG_API_VERSION, TELEGRAM_*
Hata verirse YouTube akışını etkilemez (workflow'da continue-on-error)."""
import os, re, sys, json, time, pathlib, subprocess, requests
KOK=pathlib.Path(__file__).resolve().parent
SUR=os.getenv('IG_API_VERSION') or 'v24.0'
G=f'https://graph.facebook.com/{SUR}'
def dene(fonk,deneme=3,bekle=20):
    r=None
    for i in range(deneme):
        try:
            r=fonk()
            if r.status_code<500 and r.status_code!=429: return r
            print(f'::warning::Geçici hata ({r.status_code}), yeniden deneniyor {i+1}/{deneme}',flush=True)
        except requests.RequestException as e:
            if i==deneme-1: raise
            print(f'::warning::Ağ hatası ({type(e).__name__}), yeniden deneniyor {i+1}/{deneme}',flush=True)
        if i<deneme-1: time.sleep(bekle*(i+1))
    return r
def hata(r):
    try:
        j=r.json(); e=j.get('error') if isinstance(j,dict) else None
        if e: return f"{r.status_code} kod={e.get('code')} alt={e.get('error_subcode')} {str(e.get('message'))[:300]}"
    except Exception: pass
    return f'{r.status_code} {" ".join(r.text.split())[:400]}'
def yazi(s):
    """Instagram açıklaması: başlık + metin + hashtag + görsel kaynakları, en çok 2200 karakter (kaynak/hashtag korunur)."""
    baslik=s['title'].strip(); aciklama=s['description'].strip()
    aciklama=re.sub(r'#shorts\b[ \t]*','',aciklama,flags=re.I)     # Instagram'da işe yaramaz, hem gövdeden hem sondan çıkar
    ix=[x for x in (aciklama.find('\n\n#'),aciklama.find('\n\nGörseller')) if x>=0]; i=min(ix) if ix else -1
    govde,kuyruk=(aciklama[:i],aciklama[i:]) if i>=0 else (aciklama,'')
    govde=govde.strip()
    if govde.lower().startswith(baslik.lower()):                       # başlık iki kez yazılmasın
        kalan=govde[len(baslik):]
        if not kalan.strip() or not kalan.strip()[0].isalnum(): govde=kalan.lstrip(' .:-–—\n')
    kuyruk=kuyruk.strip()
    kuyruk=re.sub(r'https?://\S+','',kuyruk)          # bağlantılar Instagram'da tıklanmaz; lisans adı yeterli
    kuyruk=re.sub(r'[ \t]+\n','\n',kuyruk); kuyruk=re.sub(r'\n{3,}','\n\n',kuyruk).strip()
    kuyruk=re.sub(r'(?:^|\n)\s*(?=\n)','\n',kuyruk).strip()
    ek='\n\n'+kuyruk if kuyruk else ''
    ust=baslik+'\n\n'
    kalan=2150-len(ust)-len(ek)
    govde=govde if len(govde)<=kalan else govde[:max(0,kalan)].rsplit(' ',1)[0]
    return (ust+govde.strip()+ek).strip()[:2200]
def bekle_yayinla(kap,jeton,ig):
    """Kapsayıcının işlenmesini bekler, hazır olunca yayınlar. (mid, link) döndürür."""
    son=''
    for _ in range(60):                      # en çok ~15 dakika
        time.sleep(15)
        d=dene(lambda: requests.get(f'{G}/{kap}',timeout=60,params={'fields':'status_code,status','access_token':jeton}),deneme=2,bekle=10)
        if not d.ok: son=hata(d); continue
        dj=d.json(); son=dj.get('status_code','')
        if son=='FINISHED': break
        if son in ('ERROR','EXPIRED'): raise RuntimeError(f"Instagram videoyu reddetti ({son}): {dj.get('status')}")
    else: raise RuntimeError('İşleme zaman aşımı, son durum: '+str(son))
    r=dene(lambda: requests.post(f'{G}/{ig}/media_publish',timeout=60,data={'creation_id':kap,'access_token':jeton}))
    if not r.ok: raise RuntimeError('Yayınlanamadı: '+hata(r))
    mid=r.json()['id']; link=''
    try:
        p=requests.get(f'{G}/{mid}',timeout=30,params={'fields':'permalink','access_token':jeton})
        if p.ok: link=p.json().get('permalink','')
    except requests.RequestException: pass
    return mid,link
def yol_resumable(video,metin,jeton,ig):
    """Yol 1: Meta'ya doğrudan yükleme (resumable). Kapsayıcı kimliğini döndürür."""
    boyut=video.stat().st_size
    r=dene(lambda: requests.post(f'{G}/{ig}/media',timeout=60,data={'media_type':'REELS','upload_type':'resumable',
        'caption':metin,'share_to_feed':'true','access_token':jeton}))
    if not r.ok: raise RuntimeError('Kapsayıcı oluşturulamadı: '+hata(r))
    j=r.json(); kap=j['id']; uri=j.get('uri') or f'https://rupload.facebook.com/ig-api-upload/{SUR}/{kap}'
    veri=video.read_bytes(); hatalar=[]
    for sema,ek in (('OAuth',{}),('OAuth',{'Content-Type':'application/octet-stream'}),('Bearer',{})):
        h={'Authorization':f'{sema} {jeton}','offset':'0','file_size':str(boyut),**ek}
        try: r=dene(lambda: requests.post(uri,data=veri,timeout=600,headers=h),deneme=2,bekle=30)
        except requests.RequestException as e: hatalar.append(type(e).__name__); continue
        if r.ok: return kap
        hatalar.append(hata(r)); print('::warning::Yükleme denemesi başarısız:',hatalar[-1],flush=True)
    raise RuntimeError('Video yüklenemedi: '+' || '.join(hatalar)[:500])
GECICI_DAL='ig-gecici'
def _git(d,*a,gizli=''):
    gizli=gizli or os.environ.get('GH_TOKEN','')
    r=subprocess.run(['git',*a],cwd=d,capture_output=True,text=True)
    if r.returncode:
        m=(r.stderr or r.stdout or '')
        if gizli: m=m.replace(gizli,'***')
        raise RuntimeError('git hatası: '+m[:200])
def herkese_ac(video):
    """Videoyu geçici bir dala koyup herkese açık raw adresini döndürür (Meta videoyu bu adresten çeker)."""
    import tempfile, shutil
    repo=os.environ['GITHUB_REPOSITORY']; jt=os.environ['GH_TOKEN']; ad=f'v{int(time.time())}.mp4'
    d=tempfile.mkdtemp(); shutil.copy(video,f'{d}/{ad}')
    _git(d,'init','-q'); _git(d,'config','user.name','video-bot'); _git(d,'config','user.email','bot@users.noreply.github.com')
    _git(d,'checkout','-q','-b',GECICI_DAL); _git(d,'add',ad); _git(d,'commit','-q','-m','gecici video')
    _git(d,'push','-q','-f',f'https://x-access-token:{jt}@github.com/{repo}.git',GECICI_DAL,gizli=jt)
    url=f'https://raw.githubusercontent.com/{repo}/{GECICI_DAL}/{ad}'
    for i in range(8):
        try:
            x=requests.get(url,headers={'Range':'bytes=0-1023'},timeout=30,stream=True)
            print(f'Geçici adres denemesi {i+1}: {x.status_code} {x.headers.get("content-type")}',flush=True)
            if x.status_code in (200,206): return url
        except requests.RequestException as e: print('Adres denemesi hatası:',type(e).__name__)
        time.sleep(10)
    raise RuntimeError('Geçici adres açılmadı')
def temizle():
    try:
        import tempfile
        d=tempfile.mkdtemp(); _git(d,'init','-q')
        _git(d,'push','-q',f"https://x-access-token:{os.environ['GH_TOKEN']}@github.com/{os.environ['GITHUB_REPOSITORY']}.git",f':{GECICI_DAL}',gizli=os.environ['GH_TOKEN'])
        print('Geçici dal silindi.')
    except Exception as e: print('::warning::Geçici dal silinemedi:',str(e)[:120])
def yol_video_url(video,metin,jeton,ig):
    """Yol 2: videoyu herkese açık adrese koyup Meta'ya adresi ver. (mid, link) döndürür."""
    url=herkese_ac(video)
    try:
        r=dene(lambda: requests.post(f'{G}/{ig}/media',timeout=60,data={'media_type':'REELS','video_url':url,'caption':metin,'share_to_feed':'true','access_token':jeton}))
        if not r.ok: raise RuntimeError('video_url kapsayıcısı oluşturulamadı: '+hata(r))
        return bekle_yayinla(r.json()['id'],jeton,ig)
    finally: temizle()
def yayinla(video,metin,jeton,ig):
    hatalar=[]
    try: return bekle_yayinla(yol_resumable(video,metin,jeton,ig),jeton,ig)
    except Exception as e: hatalar.append('doğrudan: '+str(e)[:300]); print('::warning::Doğrudan yükleme yolu başarısız, adres yolu deneniyor:',hatalar[-1],flush=True)
    if os.getenv('GH_TOKEN') and os.getenv('GITHUB_REPOSITORY'):
        try: return yol_video_url(video,metin,jeton,ig)
        except Exception as e: hatalar.append('adres: '+str(e)[:300])
    raise RuntimeError(' || '.join(hatalar)[:700])
def bildir(msg):
    try: subprocess.run([sys.executable,str(KOK/'bildir.py'),'basari',msg],timeout=60)
    except Exception as e: print('Telegram atlandı:',type(e).__name__)
def main():
    jeton=os.getenv('IG_ACCESS_TOKEN'); ig=os.getenv('IG_USER_ID')
    if not jeton or not ig: print('Instagram anahtarları yok, atlandı.'); return
    ad=(KOK/'cikti'/'son.txt').read_text(encoding='utf-8').strip()
    video=KOK/'cikti'/f'{ad}.mp4'; s=json.loads((KOK/'cikti'/f'{ad}.yt.json').read_text(encoding='utf-8'))
    metin=yazi(s)
    try: mid,link=yayinla(video,metin,jeton,ig)
    except Exception as e:
        print('::error::Instagram yayını başarısız:',e)
        bildir(f"⚠️ Instagram'a yüklenemedi: {s['title']}\n{str(e)[:300]}\n(YouTube yüklemesi etkilenmedi.)")
        sys.exit(1)
    print('Instagram Reels yayınlandı:',mid,link)
    bildir(f"📸 Instagram Reels yayınlandı: {s['title']}\n{link}")
if __name__=='__main__': main()
