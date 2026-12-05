"""Tüm ses efektleri ve atmosfer burada sıfırdan sentezlenir (hazır ses dosyası yok)."""
import numpy as np, wave
from scipy.signal import butter, sosfilt, fftconvolve
SR=48000
rng=np.random.default_rng(7)
def tt(d): return np.arange(int(d*SR))/SR
def filt(x,f,kind='lowpass',o=2): return sosfilt(butter(o,f,kind,fs=SR,output='sos'),x)
def whoosh(d=.6):
    t=tt(d); n=rng.standard_normal(len(t)); y=np.zeros_like(t); p=t/d
    for c in (300,700,1500,3200,6000):
        w=np.exp(-((np.log2(c/300)-4.3*p)**2)/1.1); y+=filt(n,[c*.7,c*1.35],'bandpass')*w
    return y*np.sin(np.pi*p)**2*.55
def impact(d=1.4):
    t=tt(d); f=42+85*np.exp(-t*16); y=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*3.6)
    y+=filt(rng.standard_normal(len(t)),900)*np.exp(-t*22)*1.4
    return np.tanh(y*1.6)*.6
def ping(f,d=.7):
    t=tt(d); return sum(np.sin(2*np.pi*f*m*t)*a*np.exp(-t*k) for m,a,k in ((1,1,7),(2.76,.4,11),(5.4,.15,18)))*np.minimum(t*500,1)*.16
def tick():
    t=tt(.06); return np.sin(2*np.pi*1900*t)*np.exp(-t*95)*.12
def riser(d=2.2):
    t=tt(d); p=t/d; f=110*2**(3*p**1.6)
    y=np.sin(2*np.pi*np.cumsum(f)/SR)*.35+filt(rng.standard_normal(len(t)),2500,'highpass')*.45
    return y*p**2.5*.45*np.minimum((d-t)*60,1)
def ambience(d):
    t=tt(d); L=np.zeros_like(t); R=L.copy()
    chords=[(55,82.41,130.81,164.81),(43.65,87.31,130.81,174.61),(49,73.42,116.54,146.83),(41.2,82.41,123.47,164.81)]
    step=8.0
    for i in range(int(d/step)+1):
        s=int(i*step*SR); n=min(int((step+2)*SR),len(t)-s)
        if n<=0: break
        u=np.arange(n)/SR; env=np.minimum(u/2,1)*np.clip((step+2-u)/2,0,1)
        for f in chords[i%4]:
            L[s:s+n]+=(np.sin(2*np.pi*f*u)+.25*np.sin(2*np.pi*f*2.003*u))*env
            R[s:s+n]+=(np.sin(2*np.pi*f*1.004*u)+.25*np.sin(2*np.pi*f*1.997*u))*env
    wind=filt(rng.standard_normal(len(t)),[180,650],'bandpass')*(.6+.4*np.sin(2*np.pi*.11*t))
    st=np.stack([L*.022+wind*.05,R*.022+np.roll(wind,SR//3)*.05],1)
    # nabız (gerilim) ve saat tıkırtısı
    for k,s in enumerate(np.arange(0,d-.5,.625)):
        u=tt(.28); b=np.sin(2*np.pi*(48+30*np.exp(-u*30))*u)*np.exp(-u*17)*(.2 if k%2==0 else .11)
        i=int(s*SR); st[i:i+len(b)]+=b[:,None]
        h=filt(rng.standard_normal(2400),7000,'highpass')*np.exp(-np.arange(2400)/380)*.018
        j=int((s+.3125)*SR)
        if j+2400<len(st): st[j:j+2400,k%2]+=h
    return st
def put(buf,x,at,gain=1.0,pan=0.0):
    i=max(0,int(at*SR)); n=min(len(x),len(buf)-i)
    if n>0: buf[i:i+n]+=x[:n,None]*gain*np.array([1-max(pan,0),1+min(pan,0)])
def mix(scenes,path,voices):
    total=sum(s['dur'] for s in scenes); n=int(total*SR)
    amb=ambience(total)[:n]; fx=np.zeros((n,2)); vo=np.zeros((n,2)); start=0
    for i,s in enumerate(scenes):
        if i: put(fx,whoosh(),start-.3,.9,(-1)**i*.35)
        put(fx,impact(),start+.02,.8 if s.get('sira')!=1 else 1.15)
        put(fx,ping(523.25*2**((i%5)/6)),start+.22)
        if s.get('sira'):
            put(fx,ping(1046.5),start+.77,.6,.3)
            for k in range(s['tehlike']): put(fx,tick(),start+1.1+.8*(1-(1-(k+1)/s['tehlike'])**(1/3)),.5+k*.05)
        if s.get('sira')==2: put(fx,riser(),start+s['dur']-2.2)
        if voices[i] is not None: put(vo,voices[i],start+s['lead'])
        start+=s['dur']
    ir=rng.standard_normal((int(1.1*SR),2))*np.exp(-tt(1.1)*5)[:,None]; ir/=np.sqrt((ir**2).sum(0))
    wet=np.stack([fftconvolve(fx[:,c],ir[:,c])[:n] for c in range(2)],1); fx+=wet*.3
    env=filt(np.abs(vo[:,0]),4); duck=1-.6*np.clip(env/.04,0,1)   # konuşurken arka planı kıs
    y=amb*duck[:,None]+fx*(.35+.65*duck)[:,None]*.75+vo*1.15
    y*=np.minimum(1,np.minimum(np.arange(n)/(SR*.05),(n-np.arange(n))/(SR*.8)))[:,None]
    y=np.tanh(y*1.1); y*=.93/max(np.abs(y).max(),1e-6)
    with wave.open(path,'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes())
