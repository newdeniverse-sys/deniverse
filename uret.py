#!/usr/bin/env python3
"""Kullanım:  python uret.py konular/x.json   |   --sessiz (TTS'siz)   |   --kare (önizleme kareleri)"""
import sys, os, json, base64, subprocess, argparse, pathlib, shutil
from playwright.sync_api import sync_playwright
from motor import ses, tts
KOK=pathlib.Path(__file__).resolve().parent; FPS=30
def hazirla(k,sessiz,onbellek):
    liste=[dict(k['kanca'])]+[dict(s) for s in k['sahneler']]+[dict(k['kapanis'])]
    sesler=[]; anlatim=None
    if not sessiz and os.getenv('GEMINI_API_KEY') and os.getenv('ANLATIM','1')!='0':
        try: anlatim=tts.anlat([s['metin'] for s in liste],onbellek)
        except RuntimeError as e: print('::warning::Anlatıcı sesi alınamadı, yedek sesle devam ediliyor:',e,flush=True); (pathlib.Path(onbellek).parent/'yedek_ses.txt').write_text(str(e),encoding='utf-8')
    for s in liste:
        s.setdefault('etiket',k.get('etiket','ZEHİR')); s.setdefault('olcek',k.get('olcek','TEHLİKE SEVİYESİ'))
    for i,s in enumerate(liste):
        ws=s['metin'].split(); agirlik=[len(w)+2+(5 if w[-1] in '.!?' else 2 if w[-1] in ',;' else 0) for w in ws]
        s['lead']=.15 if i==0 else .2 if not sessiz else .32
        if sessiz:
            v=None; konusma=sum(agirlik)*.045
        else:
            v=anlatim[i] if anlatim else tts.seslendir(s['metin'],onbellek); konusma=len(v)/ses.SR
        s['dur']=round(round((s['lead']+konusma+(.38 if sessiz or i==len(liste)-1 else .2))*FPS)/FPS,4)
        t=s['lead']; s['words']=[]
        z=tts.sozcuk_zamanlari(s['metin'],v) if v is not None else None
        if z: s['words']=[{'w':w,'s':t+a,'e':t+b} for w,a,b in z]; sesler.append(v); continue
        for w,a in zip(ws,agirlik):
            d=konusma*a/sum(agirlik); s['words'].append({'w':w,'s':t,'e':t+d}); t+=d
        sesler.append(v)
    return liste,sesler
def main():
    a=argparse.ArgumentParser(); a.add_argument('konu'); a.add_argument('--sessiz',action='store_true'); a.add_argument('--kare',action='store_true'); a=a.parse_args()
    k=json.loads(pathlib.Path(a.konu).read_text(encoding='utf-8')); ad=pathlib.Path(a.konu).stem
    is_=KOK/'cikti'/('_'+ad); is_.mkdir(parents=True,exist_ok=True)
    sessiz=a.sessiz or a.kare
    if not sessiz and not os.getenv('GOOGLE_TTS_API_KEY'): raise SystemExit('GOOGLE_TTS_API_KEY tanımlı değil. Seslendirmesiz deneme için --sessiz kullanın.')
    sahneler,sesler=hazirla(k,sessiz,KOK/'cikti'/'_tts')
    def veri_url(g):
        veri=(KOK/g).read_bytes(); tur='svg+xml' if g.endswith('.svg') else 'png' if veri[:4]==b'\x89PNG' else 'jpeg'
        return f'data:image/{tur};base64,'+base64.b64encode(veri).decode()
    for s in sahneler:
        if s.get('kolaj'): s['kolajfoto']=[veri_url(g) for g in s['kolaj']]
        if s.get('gorsel'):
            s['foto']=veri_url(s['gorsel'])
    bas=0; rapor=[]      # kalite kontrolün bakacağı ölçüler
    for s,v in zip(sahneler,sesler):
        rapor.append({'bas':bas,'dur':s['dur'],'metin':s['metin'],'konusma':len(v)/ses.SR if v is not None else 0,'guc':float((v**2).mean()**.5) if v is not None and len(v) else 0}); bas+=s['dur']
    (is_/'rapor.json').write_text(json.dumps(rapor,ensure_ascii=False),encoding='utf-8')
    toplam=sum(s['dur'] for s in sahneler); print(f'süre: {toplam:.1f} sn, sahne: {len(sahneler)}',flush=True)
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        pg=b.new_page(); hatalar=[]; pg.on('pageerror',lambda e:hatalar.append(str(e)))
        pg.goto((KOK/'motor'/'sahne.html').as_uri()); pg.evaluate('d=>{window.data={scenes:d}}',sahneler); pg.evaluate('()=>fotoYukle()')
        pg.evaluate("document.fonts.load('900 40px MontY').then(()=>document.fonts.ready)")
        if hatalar: raise SystemExit(hatalar)
        kare=lambda i,t,g: base64.b64decode(pg.evaluate('a=>draw(...a)',[i,t,toplam,g]).split(',')[1])
        if a.kare:
            for i,s in enumerate(sahneler): (is_/f'k{i:02}.jpg').write_bytes(kare(i,s['dur']*.8,i*5))
            return
        g=0; parcalar=[]
        for i,s in enumerate(sahneler):
            import hashlib
            imza=hashlib.sha1((json.dumps([s,i,len(sahneler),sahneler[i+1]['renk'] if i+1<len(sahneler) else '',g],sort_keys=True)+(KOK/'motor'/'sahne.html').read_text()).encode()).hexdigest()[:12]
            f=is_/f'{i:02}_{imza}.mp4'; parcalar.append(f)
            if not f.exists():
                tmp=is_/f'tmp_{i}.mp4'
                ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-framerate',str(FPS),'-c:v','mjpeg','-i','-','-vf','scale=in_range=pc:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','21',str(tmp)],stdin=subprocess.PIPE)
                for n in range(round(s['dur']*FPS)): ff.stdin.write(kare(i,n/FPS,g+n/FPS))
                ff.stdin.close()
                if ff.wait(): raise SystemExit('ffmpeg hatası')
                tmp.rename(f); print('sahne',i,'hazır',flush=True)
            g+=s['dur']
        b.close()
    ses.mix(sahneler,str(is_/'ses.wav'),sesler)
    (is_/'liste.txt').write_text(''.join(f"file '{f.name}'\n" for f in parcalar))
    son=KOK/'cikti'/(ad+('_seslendirmesiz' if sessiz else '')+'.mp4')
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',str(is_/'liste.txt'),'-i',str(is_/'ses.wav'),'-map','0:v','-map','1:a','-c:v','copy','-af','loudnorm=I=-14:TP=-1.5','-ar','48000','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(son)],check=True)
    son.with_suffix('.txt').write_text(k.get('aciklama',k['baslik']),encoding='utf-8')
    print('HAZIR:',son)
if __name__=='__main__': main()
