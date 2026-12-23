"""Google Cloud Text-to-Speech (REST). GOOGLE_TTS_API_KEY ortam değişkeni gerekir."""
import os, base64, hashlib, subprocess, pathlib, requests, numpy as np
SR=48000
def ayar(): return os.getenv('TTS_SES','tr-TR-Chirp3-HD-Charon'),float(os.getenv('TTS_HIZ','1.12'))
def yol(metin,onbellek):
    ses,hiz=ayar(); return pathlib.Path(onbellek)/(hashlib.sha1(f'{ses}{hiz}{metin}'.encode()).hexdigest()+'.wav')
def seslendir(metin,onbellek):
    ses,hiz=ayar(); p=yol(metin,onbellek)
    if not p.exists():
        r=requests.post('https://texttospeech.googleapis.com/v1/text:synthesize',
            headers={'X-Goog-Api-Key':os.environ['GOOGLE_TTS_API_KEY']},timeout=60,
            json={'input':{'text':metin},'voice':{'languageCode':'tr-TR','name':ses},
                  'audioConfig':{'audioEncoding':'LINEAR16','speakingRate':hiz}})
        if not r.ok: raise SystemExit(f'Google TTS hatası {r.status_code}: {r.text[:400]}')
        p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(base64.b64decode(r.json()['audioContent']))
    raw=subprocess.run(['ffmpeg','-v','error','-i',str(p),'-af',
        'silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse',
        '-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout
    return np.frombuffer(raw,'<f4').astype(float)
