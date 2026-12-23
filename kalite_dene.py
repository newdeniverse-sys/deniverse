import json,pathlib,shutil,os
import otomatik,medya,kalite
K=pathlib.Path('.').resolve(); C=K/'cikti'; O=C/'tara'; O.mkdir(parents=True,exist_ok=True)
y=K/'konular'/'parmaklar_suda_neden_burusur.json'; ad=y.stem
k=json.loads(y.read_text(encoding='utf-8')); medya.hazirla(k,ad); y.write_text(json.dumps(k,ensure_ascii=False),encoding='utf-8')
print('=== 1 NORMAL'); print(kalite.uret_kontrollu(y,ad)); shutil.copy(C/f'{ad}.mp4',O/'normal.mp4')
print('=== 2 SABOTAJ: 2. sahneye alakasiz fotograf')
k=json.loads(y.read_text(encoding='utf-8')); s=k['sahneler'][1]
v=json.loads((K/'konular'/'marsta_gun_batimi_neden_mavi.json').read_text(encoding='utf-8'))['sahneler'][0]['secili']
(K/s['gorsel']).write_bytes(medya.al(v['url']).content); s['kaynak']={x:v[x] for x in ('ad','yazar','lisans','lisans_url','sayfa')}
y.write_text(json.dumps(k,ensure_ascii=False),encoding='utf-8')
print(kalite.uret_kontrollu(y,ad)); shutil.copy(C/f'{ad}.mp4',O/'sabotaj.mp4')
