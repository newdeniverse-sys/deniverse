import os,json,re,time,pathlib,subprocess,wave,difflib,traceback,numpy as np
import otomatik as o, kalite
from motor import tts
K=pathlib.Path('.'); O=K/'cikti'/'tara'; O.mkdir(parents=True,exist_ok=True); rapor={}
def oku(ad): return [s['metin'] for s in o.metinler(json.loads((K/'konular'/f'{ad}.json').read_text()))]
def mp3(x,p):
    w=p.with_suffix('.wav')
    with wave.open(str(w),'wb') as f: f.setnchannels(1);f.setsampwidth(2);f.setframerate(tts.SR);f.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(w),'-af','loudnorm=I=-16:TP=-1.5','-b:a','128k',str(p)],check=True); w.unlink()
def oran(m,d):
    d=set(kalite.sozcukler(d)); w=[z for z in kalite.sozcukler(m) if len(z)>2]
    return round(sum(z in d or bool(difflib.get_close_matches(z,d,1,.75)) for z in w)/max(len(w),1),2)
isler=[('kayitta_kendi_sesini_neden_tuhaf_buluyorsun',v) for v in ('Achird','Sulafat','Sadaltager','Zubenelgenubi','Laomedeia')]+[(a,'Achird') for a in ('pluton_neden_artik_gezegen_sayilmiyor','romalilar_suyu_50_km_boyunca_pompasiz_nasil_tasidi','gunesi_neden_8_dakika_gecmisten_goruyoruz')]
for ad,v in isler:
    os.environ['ANLATICI']=v; m=oku(ad); n=f'{v}_{ad[:8]}'
    try:
        L=tts.anlat(m,K/'cikti'/'_tts'); mp3(np.concatenate([np.concatenate([y,np.zeros(int(tts.SR*.4))]) for y in L]),O/f'{n}.mp3')
        z=[]
        for i,y in enumerate(L):
            p=O/'x.mp3'; mp3(y,p); d=o.gemini('Bu Türkçe sesi duyduğun gibi yazıya dök. Yalnızca {"metin":"..."} JSON döndür.',resimler=[('audio/mp3',p.read_bytes())],en_cok=3,azalt=True); d=d.get('metin','') if isinstance(d,dict) else str(d)
            z.append({'sn':round(len(y)/tts.SR,1),'uyum':oran(m[i],d),'fazla':oran(d,m[i]),'duyulan':d}); p.unlink()
        rapor[n]={'toplam':sum(q['sn'] for q in z),'zaman':tts.sozcuk_zamanlari(m[1],L[1]),'sahne':z}
    except Exception as e: rapor[n]={'hata':traceback.format_exc()[-600:]}
    print(n,json.dumps(rapor[n],ensure_ascii=False)[:1500],flush=True)
(O/'rapor.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=1))
