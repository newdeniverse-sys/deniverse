"""Seslendirme. Asıl yol: Gemini TTS bütün metni TEK SEFERDE, anlatıcı tonuyla okur (vurgu cümleden cümleye akar), sonra ses sahnelere bölünür.
Olmazsa yedek: Google Cloud TTS (Chirp3-HD) sahne sahne okur. Ortam: GEMINI_API_KEY, GOOGLE_TTS_API_KEY; isteğe bağlı ANLATICI, ANLATIM_MODEL, TTS_SES, TTS_HIZ"""
import os, re, time, base64, hashlib, subprocess, pathlib, requests, numpy as np
SR=48000
MODEL=lambda: os.getenv('ANLATIM_MODEL') or 'gemini-3.8-flash-tts'
ANLATICI=lambda: os.getenv('ANLATICI') or 'Achird'
TON='warm, lively Turkish storyteller chatting with a curious friend; natural pace, playful curiosity, clear emphasis on surprising words'
def ayar(): return os.getenv('TTS_SES') or f'tr-TR-Chirp3-HD-{ANLATICI()}',float(os.getenv('TTS_HIZ','1.0'))
def yol(metin,onbellek):
    ses,hiz=ayar(); return pathlib.Path(onbellek)/(hashlib.sha1(f'{ses}{hiz}{metin}'.encode()).hexdigest()+'.wav')
def anlatim_yolu(metinler,onbellek):
    return pathlib.Path(onbellek)/('a'+hashlib.sha1('|'.join([MODEL(),ANLATICI(),TON,*metinler]).encode()).hexdigest()+'.wav')
def coz(p,kirp=True):
    f='silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse'
    raw=subprocess.run(['ffmpeg','-v','error','-i',str(p),*(['-af',f] if kirp else []),'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout
    return np.frombuffer(raw,'<f4').astype(float)
def seslendir(metin,onbellek):
    ses,hiz=ayar(); p=yol(metin,onbellek)
    if not p.exists():
        r=requests.post('https://texttospeech.googleapis.com/v1/text:synthesize',
            headers={'X-Goog-Api-Key':os.environ['GOOGLE_TTS_API_KEY']},timeout=60,
            json={'input':{'text':metin},'voice':{'languageCode':'tr-TR','name':ses},
                  'audioConfig':{'audioEncoding':'LINEAR16','speakingRate':hiz}})
        if not r.ok: raise SystemExit(f'Google TTS hatası {r.status_code}: {r.text[:400]}')
        p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(base64.b64decode(r.json()['audioContent']))
    return coz(p)
def gemini_ses(metin):
    r=requests.post('https://generativelanguage.googleapis.com/v1beta/interactions',timeout=(30,240),headers={'x-goog-api-key':os.environ['GEMINI_API_KEY']},
        json={'model':MODEL(),'input':[{'type':'user_input','content':[{'type':'text','text':metin,'annotations':[{'type':'speech_metadata','style':TON}]}]}],
              'response_format':{'type':'audio'},'generation_config':{'speech_config':[{'voice':ANLATICI()}]}})
    if not r.ok: raise ValueError(f'HTTP {r.status_code}: {r.text[:300]}')
    s=[c['data'] for a in r.json().get('steps',[]) if a.get('type')=='model_output' for c in a.get('content',[]) if c.get('type')=='audio']
    if not s: raise ValueError('yanıtta ses yok')
    return base64.b64decode(s[-1])
def agirlik(m): return len(re.sub(r'\W','',m))+3*len(re.findall(r'\d',m))+3
def bosluklar(x,en_az=.09):
    """Konuşmadaki sessiz aralıklar: (orta an, süre)"""
    a=int(SR*.01); n=len(x)//a; g=np.sqrt((x[:n*a].reshape(n,a)**2).mean(1)); g=np.convolve(g,np.ones(3)/3,'same')
    sessiz=g<max(np.percentile(g,95)*.045,1e-4); L=[]; b=None
    for i,s in enumerate([*sessiz,False]):
        if s and b is None: b=i
        elif not s and b is not None:
            if (i-b)*.01>=en_az and b>0 and i<n: L.append(((b+i)/2*.01,(i-b)*.01))
            b=None
    return L
def bol(x,parcalar):
    """Sesi parça sınırlarına denk gelen sessizliklerden böler: beklenen ana yakın ve uzun sessizlikler seçilir (dinamik programlama)."""
    top=len(x)/SR; B=bosluklar(x); K=len(parcalar)-1
    if not K: return []
    if len(B)<K: raise ValueError('sahne araları bulunamadı')
    sus=np.array([d for _,d in B]); an=np.array([t for t,_ in B]); konus=an-(np.cumsum(sus)-sus/2); kt=top-sus.sum()
    w=np.cumsum([agirlik(p) for p in parcalar]); hedef=w[:-1]/w[-1]*kt
    mal=np.abs(konus[None]-hedef[:,None])/kt*30-np.minimum(sus,1.0)[None]*2.2
    D=np.full(mal.shape,np.inf); G=np.zeros(mal.shape,int); D[0]=mal[0]
    for k in range(1,K):
        en=np.inf; ei=0
        for j in range(1,len(B)):
            if D[k-1,j-1]<en: en=D[k-1,j-1]; ei=j-1
            D[k,j]=en+mal[k,j]; G[k,j]=ei
    j=int(np.argmin(D[-1])); s=[j]
    for k in range(K-1,0,-1): j=G[k,j]; s.append(j)
    return [B[j] for j in reversed(s)]
def anlat(metinler,onbellek):
    """Bütün metni tek nefeste okutur; sahne başına (ses, cümle zamanları) döndürür. Bölünemezse hata verir."""
    p=anlatim_yolu(metinler,onbellek); son=''
    for deneme in range(3):
        try:
            if not p.exists():
                v=gemini_ses('\n\n'.join(metinler)); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(v)
            x=coz(p); kes=bol(x,metinler); sinir=[0]+[t for t,_ in kes]+[len(x)/SR]
            hiz=np.array([(b-a)/agirlik(m) for a,b,m in zip(sinir,sinir[1:],metinler)]); o=np.median(hiz)
            if not .035<=o<=.13 or (hiz/o).max()>1.9 or (hiz/o).min()<.5: raise ValueError(f'sahne süreleri tutarsız: {[round(float(h/o),2) for h in hiz]}, ortanca {o:.3f}')
            cik=[]
            for i,m in enumerate(metinler):
                a=sinir[i]+(kes[i-1][1]/2 if i else 0); b=sinir[i+1]-(kes[i][1]/2 if i<len(kes) else 0)
                y=x[int(max(a-.03,0)*SR):int((b+.05)*SR)].copy(); f=int(SR*.012); y[:f]*=np.linspace(0,1,f); y[-f:]*=np.linspace(1,0,f)
                cik.append(y)
            print(f'anlatım: {MODEL()} / {ANLATICI()}, {len(x)/SR:.1f} sn',flush=True); return cik
        except (requests.RequestException,ValueError,KeyError,subprocess.CalledProcessError) as e:
            son=f'{type(e).__name__}: {str(e)[:250]}'; print(f'::warning::anlatım denemesi {deneme+1}/3 olmadı: {son}',flush=True); p.unlink(missing_ok=True); time.sleep(6*(deneme+1))
    raise RuntimeError(son)
def sozcuk_zamanlari(metin,v):
    """Altyazı: sözcükleri cümle sonlarındaki gerçek duraklara oturtur; cümle içinde uzunlukla orantılı dağıtır."""
    c=re.findall(r'[^.!?]+[.!?]+["\')]*|[^.!?]+$',metin); c=[z.strip() for z in c if z.strip()]; T=len(v)/SR
    try: k=bol(v,c) if len(c)>1 else []
    except ValueError: k=None
    if k is None: c=[metin]; k=[]
    L=[]
    for i,z in enumerate(c):
        a=k[i-1][0]+k[i-1][1]/2 if i else 0; b=k[i][0]-k[i][1]/2 if i<len(k) else T
        ws=z.split(); w=[len(q)+2+3*len(re.findall(r'\d',q))+(3 if q[-1] in ',;:' else 0) for q in ws]; t=a
        for q,g in zip(ws,w): d=(b-a)*g/sum(w); L.append((q,t,t+d)); t+=d
    return L if [q for q,_,_ in L]==metin.split() else None
