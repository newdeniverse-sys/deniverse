#!/usr/bin/env python3
"""Benzer Instagram hesaplarının herkese açık gönderilerini (business_discovery) inceler: biçime göre (karusel / reels / tek fotoğraf)
etkileşim oranı = (beğeni + yorum) / takipçi. Yalnızca İşletme/İçerik üreticisi hesapları okunabilir; okunamayanlar raporda belirtilir.
Ortam: IG_ACCESS_TOKEN, IG_USER_ID ; HESAPLAR (virgülle, isteğe bağlı) ; çıktı: cikti/ig_analiz.json + özet"""
import os, json, pathlib, statistics as st, requests
KOK=pathlib.Path(__file__).resolve().parent
G='https://graph.facebook.com/'+(os.getenv('IG_API_VERSION') or 'v24.0')
VARSAYILAN='evrimagaci,bilimvegelecek,bilimfili,arkeofili,tubitakbilimgenc,popularsciencetr,natgeoturkiye,webtekno,kozmikanafor,bilim.teknik,sciencealert,kurzgesagt,nasa,natgeo,scienceinsider,interestingengineering,amazingscience,physicsfun'
def main():
    t=os.environ['IG_ACCESS_TOKEN']; me=os.environ['IG_USER_ID']
    hesaplar=[h.strip() for h in (os.getenv('HESAPLAR') or VARSAYILAN).split(',') if h.strip()]
    alan='followers_count,media_count,media.limit(60){media_type,media_product_type,like_count,comments_count,timestamp,caption}'
    sonuc={}
    for h in hesaplar:
        r=requests.get(f'{G}/{me}',timeout=60,params={'fields':f'business_discovery.username({h}){{{alan}}}','access_token':t})
        j=r.json()
        if not r.ok or 'business_discovery' not in j: sonuc[h]={'hata':str(j.get('error',{}).get('message',''))[:120]}; continue
        b=j['business_discovery']; f=b.get('followers_count') or 1; L=[]
        for m in b.get('media',{}).get('data',[]):
            tur='REELS' if m.get('media_product_type')=='REELS' else m.get('media_type')
            L.append({'tur':tur,'begeni':m.get('like_count'),'yorum':m.get('comments_count',0),'zaman':m.get('timestamp'),
                      'oran':((m.get('like_count') or 0)+(m.get('comments_count') or 0))/f*100,'yazi':(m.get('caption') or '')[:160].replace('\n',' ')})
        sonuc[h]={'takipci':b.get('followers_count'),'gonderi':b.get('media_count'),'medya':L}
    (KOK/'cikti').mkdir(exist_ok=True); (KOK/'cikti'/'ig_analiz.json').write_text(json.dumps(sonuc,ensure_ascii=False,indent=1),encoding='utf-8')
    for h,v in sonuc.items():
        if 'hata' in v: print(f'{h}: okunamadı ({v["hata"]})'); continue
        print(f"\n== {h}: {v['takipci']} takipçi, {v['gonderi']} gönderi")
        for tur in ('CAROUSEL_ALBUM','REELS','IMAGE','VIDEO'):
            x=[m['oran'] for m in v['medya'] if m['tur']==tur and m['begeni'] is not None]
            if x: print(f'  {tur:15} n={len(x):2}  medyan etkileşim %{st.median(x):.2f}')
        for m in sorted(v['medya'],key=lambda m:-m['oran'])[:5]: print(f"  EN İYİ %{m['oran']:.2f} {m['tur']}: {m['yazi'][:110]}")
if __name__=='__main__': main()
