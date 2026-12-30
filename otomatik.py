#!/usr/bin/env python3
"""Kuyruktaki sıradaki konuyu alır, senaryoyu Gemini ile yazdırır, videoyu üretir.
Ortam: GOOGLE_TTS_API_KEY, GEMINI_API_KEY   (isteğe bağlı: GEMINI_MODEL)"""
import os, re, sys, json, base64, time, random, pathlib, subprocess, requests
KOK=pathlib.Path(__file__).resolve().parent
SAHNE=5   # videodaki sahne sayısı (35-45 sn hedefi)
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
        s['tehlike']=max(1,min(10,int(s['tehlike']))); s['sira']=int(s['sira'] or 0)
    n=sum(len(s['metin']) for s in [k['kanca'],*k['sahneler'],k['kapanis']])
    assert 330<=n<=820,f'metin uzunluğu {n}; 330-820 karakter olmalı'
    if k.get('yt'): anlatim_dogrula(k); karusel_dogrula(k)   # ekibin yazdığı senaryolar (üretim sırasında çağrılmaz, videoyu durdurmaz)
    return k
ANLATIM="""ANLATIM KURALI (Cenk, 31 Aralık 2026: "donuk, kopuk kopuk cümleler oluyor; birine anlatır gibi olsun"):
1. Kanca: konuyu başlık gibi söyleyen TEK kısa cümle, en çok 60 karakter. Örnek: "Yıldızlar aslında hiç göz kırpmıyor."
2. Sonra bir arkadaşına anlatır gibi devam et. Beş sahne tek bir akan hikâye olsun: her sahne öncekinin bıraktığı yerden "peki, çünkü, ama, o yüzden, yani, üstelik, işte" gibi doğal bağlarla sürsün. Aynı bağı üst üste kullanma, her cümleye zorla bağ takma.
3. Ansiklopedi dili yok ("-mektedir", "gerçekleşir", "bulunur"); günlük konuşma dili, -yor'lu anlatım, izleyiciye "sen". Bilgiyi insanın hayatından bir an ya da benzetmeyle canlandır. Telgraf gibi yarım cümle ve art arda üç kısa cümle yazma.
4. Sahne başına 1-3 cümle, 50-150 karakter; toplam 500-720 karakter.
5. Sahnelerde abone çağrısı YOK (kapanışa üretim ekler). Kapanış: konuya bağlı, kolay yanıtlanan samimi tek soru, en çok 75 karakter; ekrandaki kapanis.ust/buyuk ve yt.yorum ile aynı soruyu sorsun.
6. Yazdıktan sonra baştan sona sesli okur gibi oku; bir insanın ağzından çıkmayacak cümleyi değiştir. Akıcılık için bilgi uydurma: kesin olmayanı kesinmiş gibi söyleme.
Örnek dosyalar: konular/kayitta_kendi_sesini_neden_tuhaf_buluyorsun.json, konular/pluton_neden_artik_gezegen_sayilmiyor.json"""
def anlatim_dogrula(k):
    m=[s['metin'] for s in metinler(k)]; n=sum(map(len,m)); h=[]
    if len(m[0])>60: h.append(f'kanca {len(m[0])} karakter')
    for i,x in enumerate(m[1:-1],1):
        if not 45<=len(x)<=150: h.append(f'{i}. sahne {len(x)} karakter')
        if 'abone' in x.lower(): h.append(f'{i}. sahnede abone çağrısı')
        if re.search(r'm[ae]kte(dir)?\b',x): h.append(f'{i}. sahnede ansiklopedi dili')
    if len(m[-1])>75: h.append('kapanış uzun')
    if not 500<=n<=720: h.append(f'toplam {n} karakter')
    assert not h,ANLATIM+'\nSORUN: '+', '.join(h)
def karusel_dogrula(k):
    """Instagram karuseli OKUNUR, dinlenmez: her slaytın kendi başına anlaşılan ayrı metni olmalı (Cenk, 28 Aralık 2026: "düşük cümle gibi olmuş")."""
    kural=('KARUSEL METNİ EKSİK/HATALI: kanca.karusel = tek tam cümle (30-120 karakter); her sahnede karusel = {"baslik": 8-42 karakter, anlamlı kısa cümle ya da soru, "metin": 1-3 TAM cümle, 60-200 karakter}. '
        'Seslendirme metnini kopyalama. Her slayt önceki slaytı ve başlığı bilmeyen birine de anlaşılır olsun: özne ve yüklem açık yazılsın, "bu, o, orada" neyi gösterdiği belli değilse kullanılmasın, sebep-sonuç bağlansın. Senaryoda olmayan bilgi ekleme. Örnek: konular/ay_bize_neden_hep_ayni_yuzunu_gosteriyor.json. Sorun: ')
    m=k['kanca'].get('karusel'); assert isinstance(m,str) and 30<=len(m)<=120 and m[-1] in '.!?',kural+'kanca'
    for i,s in enumerate(k['sahneler'],1):
        c=s.get('karusel') or {}; b,m=c.get('baslik',''),c.get('metin','')
        assert 8<=len(b)<=42 and 60<=len(m)<=200 and m[-1] in '.!?',kural+f'{i}. sahne ({len(b)}/{len(m)} karakter)'
        assert 'abone' not in m.lower(),kural+f'{i}. sahnede abone çağrısı'
def metinler(k): return [k['kanca'],*k['sahneler'],k['kapanis']]
def uzunluk(k): return sum(len(s['metin']) for s in metinler(k))
def kisalt(k):
    """Uzun senaryoyu reddetmek yerine metinleri kısalttırır (hedef yaklaşık 40 sn)."""
    for deneme in range(3):
        n=uzunluk(k)
        if n<=780: return
        print(f'metin {n} karakter, kısaltılıyor',flush=True)
        eski=[s['metin'] for s in metinler(k)]
        try:
            y=gemini(f'Aşağıdaki Türkçe video seslendirme cümlelerini kısalt. Toplam şu an {n} karakter; toplam en çok 700 olmalı. Anlatım bir arkadaşa anlatır gibi akıcı kalsın, cümleler arası bağlar kopmasın. '
                'Sayı sırası, anlam ve bilgiler korunsun, yeni bilgi ekleme. Yalnızca {"metinler":[...]} JSON döndür; aynı sayıda ve sırada.\n'+json.dumps(eski,ensure_ascii=False),hafif=True)['metinler']
            assert len(y)==len(eski) and all(isinstance(m,str) and m.strip() for m in y),'kısaltma yanıtı hatalı'
            if 330<=sum(map(len,y))<n:
                for s,m in zip(metinler(k),y): s['metin']=m.strip()
        except (AssertionError,KeyError,ValueError,TypeError) as e: print('kısaltma reddedildi:',e,flush=True)
SERILER={'Nasıl Yapmışlar?':'mühendislik, icat, mimari, antik yapı','Vücudun Sırları':'insan vücudu, beyin, duyular','Uzayın Tuhaflıkları':'uzay, gezegen, uzay aracı'}
def seri_no(seri):
    """Serinin sıradaki numarası (konular/ klasöründeki en büyük numara + 1)."""
    en=0
    for f in (KOK/'konular').glob('*.json'):
        try: k=json.loads(f.read_text(encoding='utf-8'))
        except ValueError: continue
        if isinstance(k,dict) and k.get('seri')==seri: en=max(en,int(k.get('no') or 0))
    return en+1
def denetle(k):
    """Bağımsız ikinci okuma: yanlış, uydurma ya da kanıtsız cümle varsa senaryo reddedilir."""
    satir='\n'.join(f'{i}: {s["metin"]}' for i,s in enumerate(metinler(k)))
    c=gemini(f'''Sen titiz bir bilgi denetçisisin. Aşağıdaki kısa video metnini cümle cümle sına. Başlık: {k["baslik"]}\n{satir}
Yalnızca şunları sorun say: yanlış bilgi, uydurma örnek ya da deney, yanlış sayı/tarih, kanıtlanmamış bir şeyi kesinmiş gibi söylemek, başlıktaki soruyu yanıtlamamak. Üslup ve sadeleştirme sorun değildir.
Yalnızca {{"sorunlar":[{{"satir":0,"neden":"..."}}]}} JSON döndür; sorun yoksa boş liste.''')
    s=c.get('sorunlar') if isinstance(c,dict) else c
    assert isinstance(s,list),'denetim yanıtı hatalı'
    for x in s: print('bilgi denetimi:',x,flush=True)
    assert not s,f'{len(s)} şüpheli bilgi bulundu'
    print('bilgi denetimi: tamam',flush=True)
def yaz(konu):
    istem=f"""Türkçe, 40 saniyelik dikey bilgi videosu senaryosu yaz. Video TEK bir soruyu yanıtlar: {konu}
Liste ya da geri sayım yapma. Her sahne bir öncekinden doğsun: ipucu, sebep, kanıt, sonuç. İzleyici cevabı parça parça öğrensin.
Yalnızca JSON döndür: {{"baslik":"en çok 60 karakter, soru, ana arama kelimesi başta","seri":"{' | '.join(SERILER)} seçeneklerinden en uygunu","kanca":{{"ust":"en çok 16 karakter","buyuk":"en çok 16 karakter","metin":"...","renk":"#rrggbb"}},
"sahneler":[tam {SAHNE} öğe: {{"ad":"fotoğrafı aranacak somut şey","ust":"en çok 16 karakter","buyuk":"en çok 16 karakter","metin":"...","renk":"#rrggbb (canlı)","ara":["Wikimedia Commons için İngilizce arama","ikinci arama"]}}],"kapanis":{{"ust":"...","buyuk":"...","metin":"...","renk":"#rrggbb"}}}}
{ANLATIM}
"Biliyor muydun", "gördün mü", "hazır mısın", "şaşırttı" ve "zifiri karanlık" kullanma.
Doğruluk her şeyden önemli: yalnızca ders kitabı, NASA ya da müze düzeyinde yerleşik bilgi kullan. Emin olmadığın sayı ve örneği yazma, uydurma. Tartışmalı bilgiyi "olabilir" diye ver. "Asla, tek, yalnızca, en" sözcüklerini ancak kesinse kullan. Zarar vermeye yarayacak bilgi verme."""
    k=gemini(istem)
    assert isinstance(k,dict) and k.get('seri') in SERILER,'seri hatalı'
    k['no']=seri_no(k['seri']); k['bicim']='soru'; k['etiket']=k['seri']; k['olcek']=''
    for s in k['sahneler']: s.update(sira=0,latin='',toksin='',tehlike=1)
    for s in metinler(k):
        s['model']='kristal'; s.pop('parcalar',None)
        assert s.get('ust') and s.get('buyuk'),'ekran başlığı eksik'
    kisalt(k); dogrula(json.loads(json.dumps(k))); denetle(k)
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
ALANLAR=['uzay ve gezegenler','uzay araçları','insan vücudu','beyin ve duyular','icatlar ve makineler','mimari ve köprüler','antik mühendislik','Türkiye\'deki tarihi yapılar']
def kokler(b):
    atla={'dünyanın','dünyadaki','tarihin','tarihteki'}
    return {w[:5] for w in re.findall(r'\w+',b.lower()) if len(w)>3 and w not in atla}
def benzer(a,b):
    x,y=kokler(a),kokler(b); return bool(x and y) and len(x&y)/min(len(x),len(y))>=.6
def konu_ekle(satirlar):
    """Kuyruk bitince farklı alanlardan yeni başlıklar üretir; benzerlerini eler."""
    eski=[re.sub(r'^# [^:]*: ','',s).strip() for s in satirlar if s.strip()]
    ekle=[]
    for deneme in range(3):
        alan=random.sample(ALANLAR,6)
        yeni=gemini(f'Türkçe, kısa videoda çok merak uyandıracak, birbirinden tamamen farklı 12 SORU üret ("nasıl" ya da "neden" sorusu; örnek: "Dev ağaçlar suyu zirveye nasıl taşır", "Mars\'ta gün batımı neden mavi"). Liste ya da sayı içeren başlık verme. Alanlar: {", ".join(alan)}. '
            'Cevabı bilimce yerleşik, 5 adımda anlatılabilir ve serbest lisanslı fotoğrafları bol olsun; var olmayan ya da zorlama bir olguyu sorma; siyaset, din, şiddet ayrıntısı ve tehlikeli tarif olmasın. Şunlara benzeyen konu verme: '
            +json.dumps((eski+ekle)[-300:],ensure_ascii=False)+' Yalnızca JSON metin dizisi döndür.',hafif=True)
        for y in yeni:
            y=' '.join(str(y).split())
            if y and not any(benzer(y,e) for e in eski+ekle): ekle.append(y)
        if len(ekle)>=6: break
    if not ekle: sys.exit('Yeni konu üretilemedi')
    return satirlar+ekle
ISARET=' Sıradaki soru: '
def sonraki_soru(k,satirlar,i):
    """Kapanışın sonuna sıradaki videonun sorusunu ekler (izleyiciye abone olmak için sebep). Yalnızca senaryosu hazır konu
    duyurulur; yoksa bir şey eklenmez. Yeniden üretimde iki kez eklenmesin diye önceki duyuru silinir."""
    s=k['kapanis']; s['metin']=s['metin'].split(ISARET)[0].rstrip()
    for konu in satirlar[i+1:]:
        if not konu.strip() or konu.startswith('#'): continue
        ad=re.sub(r'[^a-z0-9]+','_',konu.lower().translate(str.maketrans('çğıöşü','cgiosu'))).strip('_')[:50]
        y=KOK/'konular'/f'{ad}.json'
        try: b=json.loads(y.read_text(encoding='utf-8'))['baslik'].strip()
        except (OSError,ValueError,KeyError): return
        if b and len(b)<=70: s['metin']+=f"{ISARET}{b.rstrip('?')}? Merak ediyorsan abone ol, kaçırma."
        return
def main():
    kuyruk=KOK/'kuyruk.txt'; satirlar=kuyruk.read_text(encoding='utf-8').splitlines()
    if not any(s.strip() and not s.startswith('#') for s in satirlar):
        satirlar=konu_ekle(satirlar); kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8')
    atlanan=0; notlar=[]
    for i,konu in enumerate(satirlar):
        if not konu.strip() or konu.startswith('#'): continue
        ad=re.sub(r'[^a-z0-9]+','_',konu.lower().translate(str.maketrans('çğıöşü','cgiosu'))).strip('_')[:50]
        yol=KOK/'konular'/f'{ad}.json'
        if not yol.exists():
            for deneme in range(3):
                try: k=yaz(konu); break
                except (AssertionError,KeyError,ValueError,TypeError) as e: print('senaryo reddedildi:',e,flush=True)
            else:
                print('::warning::Doğru bir senaryo yazılamadı, konu atlandı: '+konu,flush=True)
                satirlar[i]='# atlandı (bilgi denetimi): '+konu; kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8')
                atlanan+=1
                if atlanan>=3: sys.exit('Art arda 3 konu üretilemedi')
                continue
            yol.write_text(json.dumps(k,ensure_ascii=False,indent=1),encoding='utf-8')
        import medya  # sahnelere gerçek, serbest lisanslı görsel bul
        k=json.loads(yol.read_text(encoding='utf-8'))
        if medya.hazirla(k,ad)<max(3,round(len(k['sahneler'])*.5)):
            print('::warning::Yeterli gerçek görsel yok, konu atlandı: '+konu,flush=True)
            satirlar[i]='# atlandı (görsel yok): '+konu; kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8')
            atlanan+=1
            if atlanan>=3: sys.exit('Art arda 3 konu üretilemedi (görsel ya da bilgi)')
            continue
        sonraki_soru(k,satirlar,i)
        yol.write_text(json.dumps(k,ensure_ascii=False,indent=1),encoding='utf-8')
        import kalite  # yayından önce izle ve dinle; sorunluysa düzeltip yeniden üret
        gecti,n=kalite.uret_kontrollu(yol,ad); notlar.append(n)
        (KOK/'cikti'/'kalite.txt').write_text('\n'.join(notlar),encoding='utf-8')
        if not gecti:
            print('::warning::Kalite kontrolden geçemedi, sıradaki konuya geçiliyor: '+konu,flush=True)
            satirlar[i]='# atlandı (kalite): '+konu; kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8')
            for f in (KOK/'cikti').glob(ad+'.*'): f.unlink()
            atlanan+=1
            if atlanan>=3: sys.exit('Art arda 3 konu üretilemedi (kalite)')
            continue
        (KOK/'cikti').mkdir(exist_ok=True); (KOK/'cikti'/'son.txt').write_text(ad,encoding='utf-8')
        import yukle  # her video için başlık, açıklama ve küçük resim zorunlu
        yukle.paketle(json.loads(yol.read_text(encoding='utf-8')),ad)
        satirlar[i]='# yapıldı: '+konu
        kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8'); return
if __name__=='__main__': main()
