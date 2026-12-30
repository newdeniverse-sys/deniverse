import json,pathlib,shutil
import otomatik as o,medya,kalite
K=pathlib.Path('.').resolve(); C=K/'cikti'; O=C/'tara'; O.mkdir(parents=True,exist_ok=True)
y=K/'konular'/'yildizlar_neden_goz_kirpar.json'; ad=y.stem; k=json.loads(y.read_text())
o.sonraki_soru(k,['x','Bebekler neden yetişkinlerden fazla kemikle doğar'],0); medya.hazirla(k,ad); y.write_text(json.dumps(k,ensure_ascii=False))
print(kalite.uret_kontrollu(y,ad)); shutil.copy(C/f'{ad}.mp4',O/'v.mp4'); print(k['kapanis']['metin'])
