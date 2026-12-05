#!/usr/bin/env python3
"""Kuyruktaki sıradaki konuyu alır, senaryoyu Gemini ile yazdırır, videoyu üretir.
Ortam: GOOGLE_TTS_API_KEY, GEMINI_API_KEY   (isteğe bağlı: GEMINI_MODEL)"""
import os, re, sys, json, pathlib, subprocess, requests
KOK=pathlib.Path(__file__).resolve().parent
MODELLER='zakkum yuksuk belladonna kurtbogan porsuk baldiran subaldirani mansinel hintyagi boncuk mantar kristal gezegen'.split()
def dogrula(k):
    assert len(k['sahneler'])==10,'10 sahne olmalı'
    for s in [k['kanca'],*k['sahneler'],k['kapanis']]:
        assert s['metin'].strip() and re.fullmatch('#[0-9a-fA-F]{6}',s['renk']),'metin/renk hatalı'
        if s['model'] not in MODELLER: s['model']='kristal'
    for s in k['sahneler']:
        for a in ('sira','ad','latin','toksin','tehlike'): assert a in s,a
        s['tehlike']=max(1,min(10,int(s['tehlike']))); s['sira']=int(s['sira'])
    n=sum(len(s['metin']) for s in [k['kanca'],*k['sahneler'],k['kapanis']])
    assert 650<=n<=1100,f'metin uzunluğu {n}; 60 sn için 650-1100 karakter olmalı'
    return k
def yaz(konu):
    ornek=(KOK/'konular'/'zehirli_bitkiler.json').read_text(encoding='utf-8')
    istem=f"""Türkçe, merak uyandıran, 60 saniyelik dikey bilgi videosu senaryosu yaz. Konu: {konu}
Yalnızca JSON döndür; yapı örnekle aynı olsun, ek olarak üst düzeyde "etiket" (bilgi rozetinin başlığı) ve "olcek" (10 üzerinden puanın adı) ver.
"latin" kısa alt başlık, "toksin" rozetin değeri, "tehlike" 1-10 puan. İlk cümle güçlü bir kanca olsun, 10'dan 1'e say, sonda yorum sorusu sor.
Yalnızca güvenilir kaynaklarla doğrulanabilen bilgiler kullan; abartma, zarar vermeye yarayacak doz veya hazırlama bilgisi verme.
"model" şunlardan konuya en uygunu: {', '.join(MODELLER)}.
Örnek:\n{ornek}"""
    return dogrula(gemini(istem))
def gemini(istem):
    m=os.getenv('GEMINI_MODEL','gemini-flash-latest')
    r=requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',timeout=180,
        headers={'x-goog-api-key':os.environ['GEMINI_API_KEY']},
        json={'contents':[{'parts':[{'text':istem}]}],'generationConfig':{'responseMimeType':'application/json'}})
    r.raise_for_status()
    return json.loads(r.json()['candidates'][0]['content']['parts'][0]['text'])
def konu_ekle(satirlar):
    """Kuyruk bitince yeni başlıklar üretir; eskileri tekrar etmez."""
    eski=[s.replace('# yapıldı: ','').strip() for s in satirlar if s.strip()]
    yeni=gemini('Türkçe, merak uyandıran "10 ..." listesi biçiminde 15 yeni video başlığı üret. Konular yalnızca bitkiler, mantarlar, kristaller/mineraller ve gezegenler olsun. '
        'Şunları tekrar etme: '+json.dumps(eski,ensure_ascii=False)+' Yalnızca JSON metin dizisi döndür.')
    gorulen={e.lower() for e in eski}
    ekle=[' '.join(str(y).split()) for y in yeni if str(y).strip() and str(y).strip().lower() not in gorulen]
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
                except (AssertionError,KeyError,ValueError) as e: print('senaryo reddedildi:',e)
            else: sys.exit('3 denemede geçerli senaryo üretilemedi')
            yol.write_text(json.dumps(k,ensure_ascii=False,indent=1),encoding='utf-8')
        subprocess.run([sys.executable,str(KOK/'uret.py'),str(yol)],check=True)
        satirlar[i]='# yapıldı: '+konu
        kuyruk.write_text('\n'.join(satirlar)+'\n',encoding='utf-8'); return
if __name__=='__main__': main()
