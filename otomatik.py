#!/usr/bin/env python3
"""Kuyruktaki sıradaki konuyu alır, senaryoyu Gemini ile yazdırır, videoyu üretir.
Ortam: GOOGLE_TTS_API_KEY, GEMINI_API_KEY   (isteğe bağlı: GEMINI_MODEL)"""
import os, re, sys, json, base64, time, random, pathlib, subprocess, requests
KOK=pathlib.Path(__file__).resolve().parent
SAHNE=6   # videodaki madde sayısı (35-45 sn hedefi); başlıklardaki "10" bu sayıya çevrilir
ABONE_CAGRILARI=['Her gün yeni bir bilgi için abone ol!','Bunun gibi bilgiler için abone ol!','Daha fazlası için abone olmayı unutma!','Her gün bir bilgi daha: abone ol!']
MODELLER='zakkum yuksuk belladonna kurtbogan porsuk baldiran subaldirani mansinel hintyagi boncuk mantar kristal gezegen'.split()
def sayi(v,a,b): return max(a,min(b,float(v)))
def nokta(v):
    x,y,z=v; return [sayi(x,-1.3,1.3),sayi(y,-1.5,1.9),sayi(z,-1.3,1.3)]
def parca(q):
    t=q['tip']; r={'tip':t,'renk':q['renk']}
    assert re.fullmatch('#[0-9a-fA-F]{6}',r['renk']),'parça rengi hatalı'
    if t=='tup':
        n=[nokta(v) for v in q['noktalar']][:4]; assert len(n)>=2,'tüp için en az 2 nokta'
        r.update(noktalar=n,r0=sayi(q['r0'],.005,.6),r1=sayi(q['r1'],.002,.6)); return r
    r['p']=nokta(q['p'])
    if t=='kure': r.update(r=sayi(q['r'],.02,1.2),olcek=[sayi(v,.05,2) for v in q.get('olcek',[1,1,1])][:3])
    elif t=='kutu': r.update(boyut=[sayi(v,.02,2.4) for v in q['boyut']][:3])
    elif t=='halka': r.update(r=sayi(q['r'],.05,1.4),kalinlik=sayi(q['kalinlik'],.005,.3),egim=sayi(q.get('egim',0),-3.15,3.15))
    elif t=='yaprak': r.update(yon=[float(v) for v in q['yon']][:3],boy=sayi(q['boy'],.05,1.6),en=sayi(q['en'],.01,.6))
    else: raise AssertionError('bilinmeyen parça: '+str(t))
    return r
def dogrula(k):
    assert len(k['sahneler'])==SAHNE,f'{SAHNE} sahne olmalı'
    for s in [k['kanca'],*k['sahneler'],k['kapanis']]:
        assert s['metin'].strip() and re.fullmatch('#[0-9a-fA-F]{6}',s['renk']),'metin/renk hatalı'
        if s.get('parcalar'):
            s['parcalar']=[parca(q) for q in s['parcalar'][:70]]; s['model']='ozel'
            assert len(s['parcalar'])>=6,'model için en az 6 parça'
        else: assert s.get('model') in MODELLER,'sahnede 3D model yok'
    for s in k['sahneler']:
        for a in ('sira','ad','latin','toksin','tehlike'): assert a in s,a
        s['tehlike']=max(1,min(10,int(s['tehlike']))); s['sira']=int(s['sira'])
    n=sum(len(s['metin']) for s in [k['kanca'],*k['sahneler'],k['kapanis']])
    assert 330<=n<=820,f'metin uzunluğu {n}; 330-820 karakter olmalı'
    return k
def metinler(k): return [k['kanca'],*k['sahneler'],k['kapanis']]
def uzunluk(k): return sum(len(s['metin']) for s in metinler(k))
def kisalt(k):
    """Uzun senaryoyu reddetmek yerine metinleri kısalttırır (hedef yaklaşık 40 sn)."""
    for deneme in range(3):
        n=uzunluk(k)
        if n<=700: return
        print(f'metin {n} karakter, kısaltılıyor',flush=True)
        eski=[s['metin'] for s in metinler(k)]
        try:
            y=gemini(f'Aşağıdaki Türkçe video seslendirme cümlelerini kısalt. Toplam şu an {n} karakter; toplam en çok 640 olmalı, her cümle en çok 75 karakter. '
                'Sayı sırası, anlam ve bilgiler korunsun, yeni bilgi ekleme. Yalnızca {"metinler":[...]} JSON döndür; aynı sayıda ve sırada.\n'+json.dumps(eski,ensure_ascii=False),hafif=True)['metinler']
            assert len(y)==len(eski) and all(isinstance(m,str) and m.strip() for m in y),'kısaltma yanıtı hatalı'
            if 330<=sum(map(len,y))<n:
                for s,m in zip(metinler(k),y): s['metin']=m.strip()
        except (AssertionError,KeyError,ValueError,TypeError) as e: print('kısaltma reddedildi:',e,flush=True)
def yaz(konu):
    konu=re.sub(r'\b10\b',str(SAHNE),konu)   # kuyruktaki "10 ..." başlıkları SAHNE maddeye çevrilir
    o=json.loads((KOK/'konular'/'zehirli_bitkiler.json').read_text(encoding='utf-8'))
    o['sahneler']=o['sahneler'][:SAHNE]
    for n,s in enumerate(o['sahneler']): s['sira']=SAHNE-n
    ornek=json.dumps(o,ensure_ascii=False,indent=1)
    istem=f"""Türkçe, merak uyandıran, 40 saniyelik dikey bilgi videosu senaryosu yaz. Konu: {konu}
Tam olarak {SAHNE} madde ("sahneler" dizisinde {SAHNE} eleman) olsun; "sira" {SAHNE}'dan 1'e düşsün; "baslik" alanında sayı {SAHNE} olsun (örn. "... {SAHNE} ...").
Yalnızca JSON döndür; yapı örnekle aynı olsun, ek olarak üst düzeyde "etiket" (bilgi rozetinin başlığı) ve "olcek" (10 üzerinden puanın adı) ver.
"latin" kısa alt başlık, "toksin" rozetin değeri, "tehlike" 1-10 puan. İlk cümle ("kanca") listeyi anons etmesin; en şaşırtıcı bilgiyle ya da tek bir soruyla açsın, hemen merak uyandırsın. {SAHNE}'dan 1'e say. Kapanış cümlesi kısa bir yorum sorusu içersin ("Hangisi şaşırttı?" gibi); abone çağrısı videonun ortasına ayrıca eklenecek, kapanışa yazma.
UZUNLUK SINIRI (çok önemli): kanca en çok 60, her sahne "metin"i en çok 75, kapanış en çok 60 karakter; tüm metinlerin toplamı en çok 640 karakter.
Yalnızca güvenilir kaynaklarla doğrulanabilen bilgiler kullan; abartma, zarar vermeye yarayacak doz veya hazırlama bilgisi verme.
Şimdilik 3D model üretme; "model" alanlarını örnekteki gibi bırak.
Örnek:\n{ornek}"""
    k=gemini(istem)
    for x in [k['kanca'],*k['sahneler'],k['kapanis']]:   # modeller sonraki adımda gelir
        x['model']='kristal'; x.pop('parcalar',None)
    kisalt(k)
    dogrula(json.loads(json.dumps(k)))      # önce metni denetle
    ort=k['sahneler'][2]; ort['metin']=ort['metin'].rstrip()+' '+random.choice(ABONE_CAGRILARI)   # ~15-20. saniyede sözlü abone çağrısı
    return dogrula(k)
DUSUNME_YOK=set()   # düşünme ayarını reddeden modeller: bir daha denenmez
def gemini(istem,hafif=False,resimler=(),en_cok=None,azalt=False):
    """Zaman aşımı, yoğunluk (429/5xx) ve bozuk yanıtta bekleyip yeniden dener; yedek modele geçer.
    azalt=True: modelin "düşünme" harcamasını kısar (maliyet). Model ayarı reddederse ayarsız, eski haliyle devam eder."""
    ana=os.getenv('GEMINI_MODEL') or 'gemini-flash-latest'
    # Tek model yoğun/kotası dolu olursa diğerlerine geçilir (aynı aileden değil, farklı modeller)
    buyuk=[ana,'gemini-3.5-flash','gemini-2.5-flash','gemini-flash-lite-latest','gemini-3.5-flash-lite']
    kucuk=['gemini-flash-lite-latest','gemini-3.5-flash-lite','gemini-3.1-flash-lite','gemini-2.5-flash-lite',ana,'gemini-2.5-flash']
    sira=list(dict.fromkeys(kucuk if hafif else buyuk))*2
    if en_cok: sira=sira[:en_cok]   # görsel kontrolü gibi küçük işlerde uzun beklemeden vazgeç
    yok=set()
    son=''
    for i,m in enumerate(sira):
        if m in yok: continue
        try:
            cfg={'responseMimeType':'application/json'}
            if azalt and m not in DUSUNME_YOK and 'lite' not in m:   # lite modeller zaten az düşünür
                cfg['thinkingConfig']={'thinkingBudget':0} if '2.5' in m else {'thinkingLevel':'low'}
            def gonder(cfg=cfg,m=m):
                return requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',timeout=(30,120),
                    headers={'x-goog-api-key':os.environ['GEMINI_API_KEY']},
                    json={'contents':[{'parts':[{'text':istem}]+[{'inline_data':{'mime_type':t,'data':base64.b64encode(b).decode()}} for t,b in resimler]}],'generationConfig':cfg})
            r=gonder()
            if r.status_code==400 and 'thinkingConfig' in cfg:   # ayar bu modelde yok: ayarsız, eski haliyle dene
                print(f'düşünme ayarı {m} için reddedildi, ayarsız deneniyor',flush=True)
                DUSUNME_YOK.add(m); cfg.pop('thinkingConfig'); r=gonder()
            if r.status_code in (400,401,403): sys.exit(f'Gemini isteği reddedildi ({r.status_code}): {r.text[:400]}')
            if r.status_code==404: yok.add(m)   # bu model yok/kaldırılmış: bir daha deneme
            if not r.ok: raise ValueError(f'HTTP {r.status_code}: {r.text[:200]}')
            return json.loads(''.join(p.get('text','') for p in r.json()['candidates'][0]['content']['parts'] if not p.get('thought')))
        except (requests.RequestException,ValueError,KeyError,IndexError) as e:
            son=f'{type(e).__name__}: {str(e)[:200]}'; print(f'Gemini denemesi {i+1}/{len(sira)} ({m}) başarısız: {son}',flush=True)
            if i+1<len(sira): time.sleep(min(10*(i+1),45) if not en_cok else 5)
    sys.exit('Gemini yanıt vermedi. Son hata: '+son)
ALANLAR=['uzay','derin deniz','hayvanlar','tarihin gizemleri','insan vücudu','icatlar ve teknoloji','coğrafya','mimari','arkeoloji','doğa olayları','bitkiler','bilim']
def kokler(b):
    atla={'dünyanın','dünyadaki','tarihin','tarihteki'}
    return {w[:5] for w in re.findall(r'\w+',b.lower()) if len(w)>3 and w not in atla}
def benzer(a,b):
    x,y=kokler(a),kokler(b); return bool(x and y) and len(x&y)/min(len(x),len(y))>=.6
def konu_ekle(satirlar):
    """Kuyruk bitince farklı alanlardan yeni başlıklar üretir; benzerlerini eler."""
    eski=[s.replace('# yapıldı: ','').strip() for s in satirlar if s.strip()]
    ekle=[]
    for deneme in range(3):
        alan=random.sample(ALANLAR,6)
        yeni=gemini(f'Türkçe, kısa videoda çok merak uyandıracak, birbirinden tamamen farklı 12 "6 ..." liste başlığı üret (sayı her zaman 6). Alanlar: {", ".join(alan)}; her alandan en çok 2 tane. '
            'Somut, şaşırtıcı ve doğrulanabilir olsun; siyaset, din, şiddet ayrıntısı ve tehlikeli tarif olmasın. Şunlara benzeyen konu verme: '
            +json.dumps((eski+ekle)[-300:],ensure_ascii=False)+' Yalnızca JSON metin dizisi döndür.',hafif=True)
        for y in yeni:
            y=' '.join(str(y).split())
            if y and not any(benzer(y,e) for e in eski+ekle): ekle.append(y)
        if len(ekle)>=6: break
    if not ekle: sys.exit('Yeni konu üretilemedi')
    return satirlar+ekle
def main():
    kuyruk=KOK/'kuyruk.txt'; satirlar=kuyruk.read_text(encoding='utf-8').splitlines()
    if not any(s.strip() and not s.startswith('#') for s in satirlar):
        satirlar=konu_ekle(satirlar); kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8')
    atlanan=0
    for i,konu in enumerate(satirlar):
        if not konu.strip() or konu.startswith('#'): continue
        ad=re.sub(r'[^a-z0-9]+','_',konu.lower().translate(str.maketrans('çğıöşü','cgiosu'))).strip('_')[:50]
        yol=KOK/'konular'/f'{ad}.json'
        if not yol.exists():
            for deneme in range(3):
                try: k=yaz(konu); break
                except (AssertionError,KeyError,ValueError,TypeError) as e: print('senaryo reddedildi:',e,flush=True)
            else: sys.exit('3 denemede geçerli senaryo üretilemedi')
            yol.write_text(json.dumps(k,ensure_ascii=False,indent=1),encoding='utf-8')
        import medya  # sahnelere gerçek, serbest lisanslı görsel bul
        k=json.loads(yol.read_text(encoding='utf-8'))
        if medya.hazirla(k,ad)<max(3,round(len(k['sahneler'])*.5)):
            print('::warning::Yeterli gerçek görsel yok, konu atlandı: '+konu,flush=True)
            satirlar[i]='# atlandı (görsel yok): '+konu; kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8')
            atlanan+=1
            if atlanan>=3: sys.exit('Art arda 3 konu için görsel bulunamadı')
            continue
        yol.write_text(json.dumps(k,ensure_ascii=False,indent=1),encoding='utf-8')
        subprocess.run([sys.executable,str(KOK/'uret.py'),str(yol)],check=True)
        (KOK/'cikti').mkdir(exist_ok=True); (KOK/'cikti'/'son.txt').write_text(ad,encoding='utf-8')
        import yukle  # her video için başlık, açıklama ve küçük resim zorunlu
        yukle.paketle(json.loads(yol.read_text(encoding='utf-8')),ad)
        satirlar[i]='# yapıldı: '+konu
        kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8'); return
if __name__=='__main__': main()
