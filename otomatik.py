#!/usr/bin/env python3
"""Kuyruktaki sıradaki konuyu alır, senaryoyu Gemini ile yazdırır, videoyu üretir.
Ortam: GOOGLE_TTS_API_KEY, GEMINI_API_KEY   (isteğe bağlı: GEMINI_MODEL)"""
import os, re, sys, json, time, random, pathlib, subprocess, requests
KOK=pathlib.Path(__file__).resolve().parent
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
    assert len(k['sahneler'])==10,'10 sahne olmalı'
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
    assert 600<=n<=1600,f'metin uzunluğu {n}; 60 sn için 650-1100 karakter olmalı'
    return k
def yaz(konu):
    ornek=(KOK/'konular'/'zehirli_bitkiler.json').read_text(encoding='utf-8')
    istem=f"""Türkçe, merak uyandıran, 60 saniyelik dikey bilgi videosu senaryosu yaz. Konu: {konu}
Yalnızca JSON döndür; yapı örnekle aynı olsun, ek olarak üst düzeyde "etiket" (bilgi rozetinin başlığı) ve "olcek" (10 üzerinden puanın adı) ver.
"latin" kısa alt başlık, "toksin" rozetin değeri, "tehlike" 1-10 puan. İlk cümle güçlü bir kanca olsun, 10'dan 1'e say, sonda yorum sorusu sor.
Yalnızca güvenilir kaynaklarla doğrulanabilen bilgiler kullan; abartma, zarar vermeye yarayacak doz veya hazırlama bilgisi verme.
Şimdilik 3D model üretme; "model" alanlarını örnekteki gibi bırak.
Örnek:\n{ornek}"""
    k=gemini(istem)
    for x in [k['kanca'],*k['sahneler'],k['kapanis']]:   # modeller sonraki adımda gelir
        x['model']='kristal'; x.pop('parcalar',None)
    dogrula(json.loads(json.dumps(k)))      # önce metni denetle
    modelle(k)
    return dogrula(k)
TARIF='''3D MODEL: her sahne için sahnede anlatılan nesneyi tanınır biçimde canlandıran 15-40 parçalık bir dizi ver.
Koordinatlar: x ve z -1.2..1.2, y yukarı; zemin y=-1.5, tepe y=1.8; model zemine otursun ve alanı doldursun. Her parçada "renk" (#rrggbb).
Parça tipleri: {{"tip":"kure","p":[x,y,z],"r":0.3,"olcek":[1,1,1]}}, {{"tip":"tup","noktalar":[[x,y,z],[x,y,z],[x,y,z]],"r0":0.1,"r1":0.05}} (r1 küçükse koni/sivri uç),
{{"tip":"kutu","p":[x,y,z],"boyut":[g,y,d]}}, {{"tip":"halka","p":[x,y,z],"r":0.8,"kalinlik":0.03,"egim":0.3}}, {{"tip":"yaprak","p":[x,y,z],"yon":[1,0.3,0],"boy":0.6,"en":0.15}} (yaprak, kanat, yüzgeç).
'''.replace('{{','{').replace('}}','}')
def modelle(k):
    """Modeller üçerli gruplar hâlinde istenir; bir grup olmazsa o sahneler hazır modelle kalır."""
    liste=[k['kanca'],*k['sahneler'],k['kapanis']]
    for i in range(0,len(liste),3):
        grup=liste[i:i+3]
        anlat=json.dumps([{'sahne':s.get('ad',k['baslik']),'metin':s['metin']} for s in grup],ensure_ascii=False)
        for deneme in range(2):
            try:
                c=gemini(f'{TARIF}\nKonu: {k["baslik"]}\nSahneler: {anlat}\nYalnızca {{"modeller":[[parça,...],...]}} biçiminde JSON döndür; sahne sayısı kadar dizi, aynı sırada.')['modeller']
                assert len(c)==len(grup),'model sayısı uyuşmuyor'
                hazir=[[parca(q) for q in m[:60]] for m in c]
                assert all(len(m)>=6 for m in hazir),'model çok az parçalı'
                for s,m in zip(grup,hazir): s['parcalar']=m
                print(f'3D modeller hazır: {i+len(grup)}/{len(liste)}',flush=True); break
            except (AssertionError,KeyError,ValueError,TypeError) as e: print('model grubu reddedildi:',e,flush=True)
        else:
            for s in grup: s['model']='kristal'; s.pop('parcalar',None)
def gemini(istem,hafif=False):
    """Zaman aşımı, yoğunluk (429/5xx) ve bozuk yanıtta bekleyip yeniden dener; yedek modele geçer."""
    ana=os.getenv('GEMINI_MODEL') or 'gemini-flash-latest'; yedek='gemini-flash-lite-latest'
    sira=([yedek,ana] if hafif else [ana,yedek])*4
    son=''
    for i,m in enumerate(sira):
        try:
            r=requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',timeout=(30,300),
                headers={'x-goog-api-key':os.environ['GEMINI_API_KEY']},
                json={'contents':[{'parts':[{'text':istem}]}],'generationConfig':{'responseMimeType':'application/json'}})
            if r.status_code in (400,401,403): sys.exit(f'Gemini isteği reddedildi ({r.status_code}): {r.text[:400]}')
            if not r.ok: raise ValueError(f'HTTP {r.status_code}: {r.text[:200]}')
            return json.loads(''.join(p.get('text','') for p in r.json()['candidates'][0]['content']['parts'] if not p.get('thought')))
        except (requests.RequestException,ValueError,KeyError,IndexError) as e:
            son=f'{type(e).__name__}: {str(e)[:200]}'; print(f'Gemini denemesi {i+1}/{len(sira)} ({m}) başarısız: {son}',flush=True)
            if i+1<len(sira): time.sleep(min(15*(i+1),90))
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
        yeni=gemini(f'Türkçe, kısa videoda çok merak uyandıracak, birbirinden tamamen farklı 12 "10 ..." liste başlığı üret. Alanlar: {", ".join(alan)}; her alandan en çok 2 tane. '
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
        subprocess.run([sys.executable,str(KOK/'uret.py'),str(yol)],check=True)
        (KOK/'cikti').mkdir(exist_ok=True); (KOK/'cikti'/'son.txt').write_text(ad,encoding='utf-8')
        import yukle  # her video için başlık, açıklama ve küçük resim zorunlu
        yukle.paketle(json.loads(yol.read_text(encoding='utf-8')),ad)
        satirlar[i]='# yapıldı: '+konu
        kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8'); return
if __name__=='__main__': main()
