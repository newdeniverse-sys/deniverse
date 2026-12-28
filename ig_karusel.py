#!/usr/bin/env python3
"""Günde bir kez, en son yayınlanan soru videosunun senaryosundan Instagram kaydırmalı gönderisi (karusel) üretip yayınlar.
Slaytlar: kapak (soru) + 5 sahne (seçili fotoğraf + kısa metin) + kapanış sorusu. Fotoğraflar senaryodaki 'secili' alanından
(Wikimedia Commons) indirilir; açıklamaya bilgi kaynakları ve görsel lisans atıfları yazılır.
Ortam: IG_ACCESS_TOKEN, IG_USER_ID, GH_TOKEN, GITHUB_REPOSITORY ; isteğe bağlı DENEME=evet (yayınlamadan slaytları cikti/karusel/ altına yazar)"""
import os, re, io, sys, json, time, pathlib, tempfile, shutil, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import instagram as ig
KOK=pathlib.Path(__file__).resolve().parent
DURUM=KOK/'ig_karusel_durum.json'
W,H=1080,1350
DAL='ig-karusel-gecici'
UA={'User-Agent':'NewDeniverseBot/1.0 (https://newdeniverse-sys.github.io/deniverse/)'}
def font(boy,kalin='Black'):
    f=ImageFont.truetype(str(KOK/'motor'/'Montserrat.ttf'),boy)
    try: f.set_variation_by_name(kalin)
    except Exception: pass
    return f
def dosya(konu): return re.sub(r'[^a-z0-9]+','_',konu.lower().translate(str.maketrans('çğıöşü','cgiosu'))).strip('_')[:50]
def sec_konu():
    """Kuyrukta 'yapıldı' olan, tüm sahnelerinde seçili fotoğraf bulunan ve daha önce karusel yapılmamış en yeni soru."""
    yapilan=set(json.loads(DURUM.read_text())['yapilan']) if DURUM.exists() else set()
    for s in reversed((KOK/'kuyruk.txt').read_text(encoding='utf-8').splitlines()):
        if not s.startswith('# yapıldı: '): continue
        ad=dosya(s[len('# yapıldı: '):]); y=KOK/'konular'/f'{ad}.json'
        if ad in yapilan or not y.exists(): continue
        k=json.loads(y.read_text(encoding='utf-8'))
        # okunmak için yazılmış 'karusel' metni şart: seslendirme cümleleri slaytta yarım kalıyor. Ayrıca yalnızca kaynak denetiminden geçmiş (yt.kaynaklar dolu) senaryolar: karusel yeni bilgi eklemez, senaryonun metnini kullanır
        if k.get('bicim')=='soru' and len(re.split(r',| ve ',(k.get('yt') or {}).get('kaynaklar','')))>=2 and all((x.get('secili') or {}).get('url') and x.get('karusel') for x in k['sahneler']) and k['kanca'].get('karusel'): return ad,k
    return None,None
def indir(url):
    for i in range(3):
        try:
            r=requests.get(url,headers=UA,timeout=60)
            if r.ok: return Image.open(io.BytesIO(r.content)).convert('RGB')
        except Exception: pass
        time.sleep(5*(i+1))
    raise RuntimeError('Fotoğraf indirilemedi: '+url[:120])
def kapla(im,w,h):
    o=max(w/im.width,h/im.height); im=im.resize((round(im.width*o),round(im.height*o)),Image.LANCZOS)
    x=(im.width-w)//2; y=(im.height-h)//2; return im.crop((x,y,x+w,y+h))
def sar(d,metin,f,gen):
    satir=[];s=''
    for k in metin.split():
        t=(s+' '+k).strip()
        if d.textlength(t,font=f)<=gen: s=t
        else: satir.append(s); s=k
    if s: satir.append(s)
    return satir
def yaz_blok(d,satirlar,f,x,y,renk,ara=1.18):
    for s in satirlar: d.text((x,y),s,font=f,fill=renk); y+=int(f.size*ara)
    return y
def temiz(m):
    m=m.split(' Sıradaki soru: ')[0]
    return re.sub(r'\s*[^.!?]*için abone ol!\s*$','',m).strip()   # videodaki abone çağrısı karuselde yok (yerine son slayttaki takip çağrısı)
def slayt_sahne(foto,s,no,toplam):
    im=Image.new('RGB',(W,H),'#101018'); im.paste(kapla(foto,W,700),(0,0)); d=ImageDraw.Draw(im)
    renk=s.get('renk','#ff9f1c'); d.rectangle((0,700,W,708),fill=renk); y=756; c=s['karusel']
    for bb,mb in ((68,52),(64,48),(60,44),(56,40)):      # sığan en büyük yazı
        fb,fm=font(bb),font(mb,'SemiBold'); sb,sm=sar(d,c['baslik'],fb,W-120),sar(d,c['metin'],fm,W-120)
        if y+len(sb)*int(bb*1.12)+26+len(sm)*int(mb*1.36)<H-80: break
    else: raise ValueError('slayt metni sığmıyor: '+c['baslik'])
    yaz_blok(d,sm,fm,60,yaz_blok(d,sb,fb,60,y,renk,1.12)+26,'#f2f2f7',1.36)
    d.text((W-60,H-50),f'{no}/{toplam}',font=font(30),fill='#8888a0',anchor='rs')
    return im
def slayt_kapak(foto,k,toplam):
    im=kapla(foto,W,H).filter(ImageFilter.GaussianBlur(14)); im=Image.blend(im,Image.new('RGB',(W,H),'#000000'),.55); d=ImageDraw.Draw(im)
    d.text((60,90),k.get('seri','').upper(),font=font(40),fill='#ff9f1c')
    sat=sar(d,k['baslik'],font(92),W-120); y=300
    y=yaz_blok(d,sat,font(92),60,y,'#ffffff',1.12)+40
    yaz_blok(d,sar(d,k['kanca']['karusel'],font(46,'SemiBold'),W-120),font(46,'SemiBold'),60,y,'#ffffff',1.34)   # en şaşırtıcı gerçek: kaydırma sebebi
    d.text((60,H-140),'Cevap için kaydır →',font=font(48),fill='#ffd23f')
    d.text((W-60,H-50),f'1/{toplam}',font=font(30),fill='#c0c0d0',anchor='rs')
    return im
def slayt_kapanis(foto,k,toplam):
    im=kapla(foto,W,H).filter(ImageFilter.GaussianBlur(18)); im=Image.blend(im,Image.new('RGB',(W,H),'#000000'),.65); d=ImageDraw.Draw(im)
    sat=sar(d,temiz(k['kapanis']['metin']),font(80),W-120); y=(H-len(sat)*95)//2-120
    y=yaz_blok(d,sat,font(80),60,y,'#ffffff',1.15)+40
    d.text((60,y),'Cevabını yorumlara yaz',font=font(46),fill='#ffd23f')
    d.text((60,H-170),'Her gün yeni bir soru',font=font(44),fill='#ffffff')
    d.text((60,H-110),'Takip et: @newdeniverse',font=font(44),fill='#ff9f1c')
    d.text((W-60,H-50),f'{toplam}/{toplam}',font=font(30),fill='#c0c0d0',anchor='rs')
    return im
def aciklama(k):
    yt=k.get('yt',{}); et=''   # Metricool 2026: hashtag'li gönderiler %31,7 daha az görüntülenmiş; karuselleri hashtag'siz deniyoruz
    atif=' · '.join(f"{s['secili'].get('yazar','')[:40]} ({s['secili'].get('lisans','')})" for s in k['sahneler'])
    t=(f"{k['baslik']}\n\n{yt.get('aciklama','')}\n\nCevabını yorumlara yaz, her gün yeni soru için takip et 🔔\n\n"
       f"Bilgi kaynağı: {yt.get('kaynaklar','')}\n\nGörseller: Wikimedia Commons (kırpılmış) — {atif}")
    return t[:2200]
def yayinla(yollar,metin):
    jeton=os.environ['IG_ACCESS_TOKEN']; hesap=os.environ['IG_USER_ID']; repo=os.environ['GITHUB_REPOSITORY']; jt=os.environ['GH_TOKEN']
    d=tempfile.mkdtemp(); adlar=[]
    for i,p in enumerate(yollar): a=f'k{int(time.time())}_{i}.jpg'; shutil.copy(p,f'{d}/{a}'); adlar.append(a)
    ig._git(d,'init','-q'); ig._git(d,'config','user.name','video-bot'); ig._git(d,'config','user.email','bot@users.noreply.github.com')
    ig._git(d,'checkout','-q','-b',DAL); ig._git(d,'add','.'); ig._git(d,'commit','-q','-m','gecici karusel')
    ig._git(d,'push','-q','-f',f'https://x-access-token:{jt}@github.com/{repo}.git',DAL,gizli=jt)
    try:
        urller=[f'https://raw.githubusercontent.com/{repo}/{DAL}/{a}' for a in adlar]
        for _ in range(8):
            if requests.get(urller[-1],timeout=30).status_code==200: break
            time.sleep(10)
        cocuk=[]
        for u in urller:
            r=ig.dene(lambda u=u: requests.post(f'{ig.G}/{hesap}/media',timeout=60,data={'image_url':u,'is_carousel_item':'true','access_token':jeton}))
            if not r.ok: raise RuntimeError('Slayt kapsayıcısı oluşturulamadı: '+ig.hata(r))
            cocuk.append(r.json()['id'])
        r=ig.dene(lambda: requests.post(f'{ig.G}/{hesap}/media',timeout=60,data={'media_type':'CAROUSEL','children':','.join(cocuk),'caption':metin,'access_token':jeton}))
        if not r.ok: raise RuntimeError('Karusel kapsayıcısı oluşturulamadı: '+ig.hata(r))
        return ig.bekle_yayinla(r.json()['id'],jeton,hesap)
    finally:
        try: ig._git(d,'push','-q',f'https://x-access-token:{jt}@github.com/{repo}.git',f':{DAL}',gizli=jt)
        except Exception as e: print('::warning::Geçici dal silinemedi:',str(e)[:120])
def main():
    deneme=os.getenv('DENEME')=='evet'
    if not deneme and not (os.getenv('IG_ACCESS_TOKEN') and os.getenv('IG_USER_ID')): print('Instagram anahtarları yok, atlandı.'); return
    ad,k=sec_konu()
    if not ad: print('Karusel yapılacak yeni konu yok.'); return
    print('Karusel:',k['baslik'],flush=True)
    fotolar=[indir(s['secili']['url']) for s in k['sahneler']]
    n=len(k['sahneler'])+2
    slaytlar=[slayt_kapak(fotolar[0],k,n)]+[slayt_sahne(f,s,i+2,n) for i,(f,s) in enumerate(zip(fotolar,k['sahneler']))]+[slayt_kapanis(fotolar[0],k,n)]
    c=KOK/'cikti'/'karusel'; c.mkdir(parents=True,exist_ok=True); yollar=[]
    for i,s in enumerate(slaytlar): p=c/f'{i+1:02}.jpg'; s.save(p,quality=90); yollar.append(p)
    metin=aciklama(k)
    if deneme: (c/'aciklama.txt').write_text(metin,encoding='utf-8'); print('Deneme: yayınlanmadı,',c); return
    try: mid,link=yayinla(yollar,metin)
    except Exception as e:
        print('::error::Karusel yayınlanamadı:',e); ig.bildir(f"⚠️ Instagram karuseli yayınlanamadı: {k['baslik']}\n{str(e)[:300]}"); sys.exit(1)
    d=json.loads(DURUM.read_text()) if DURUM.exists() else {'yapilan':[]}
    d['yapilan'].append(ad); DURUM.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf-8')
    print('Karusel yayınlandı:',link); ig.bildir(f"🖼️ Instagram karuseli yayınlandı: {k['baslik']}\n{link}")
if __name__=='__main__': main()
