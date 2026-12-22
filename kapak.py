#!/usr/bin/env python3
"""Her video için 1080x1920 küçük resim üretir."""
import base64, pathlib, subprocess
from playwright.sync_api import sync_playwright
KOK=pathlib.Path(__file__).resolve().parent
JS=r'''async(o)=>{let im=null;if(o.foto){im=new Image();im.src=o.foto;await im.decode()}const col=hex(o.renk),m=mesh(o.model,o.renk,o.parcalar||undefined);
gl.viewport(0,0,GW,GH);gl.disable(gl.DEPTH_TEST);gl.useProgram(bg);gl.uniform3fv(gl.getUniformLocation(bg,'col'),col);gl.uniform1f(gl.getUniformLocation(bg,'t'),3);gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
gl.enable(gl.DEPTH_TEST);gl.clear(gl.DEPTH_BUFFER_BIT);gl.useProgram(pr);const u=n=>gl.getUniformLocation(pr,n);
gl.uniform3fv(u('col'),col);gl.uniform1f(u('t'),6);gl.uniform1f(u('rot'),o.rot);gl.uniform1f(u('scale'),o.olcek);gl.uniform1f(u('camz'),o.camz);gl.bindVertexArray(m.vao);if(!im)gl.drawArrays(gl.TRIANGLES,0,m.n);
out.clearRect(0,0,W,H);out.drawImage(gc,0,o.dy,W,H);
if(o.dy>0){out.drawImage(gc,0,0,GW,4,0,0,W,o.dy+2)}
if(im){out.save();out.filter='contrast(1.12) saturate(1.3)';kapla(im,0,0,W,H,1.02);out.restore()}
// patlama ışınları
if(!im){out.save();out.globalCompositeOperation='screen';out.translate(540,1010+o.dy/2);for(let i=0;i<28;i++){const a=i/28*6.2832;const gr=out.createRadialGradient(0,0,150,0,0,1100);gr.addColorStop(0,o.renk+'00');gr.addColorStop(.35,o.renk+'30');gr.addColorStop(1,o.renk+'00');out.fillStyle=gr;out.beginPath();out.moveTo(0,0);out.arc(0,0,1100,a,a+.085);out.fill()}out.restore()}
let g=out.createLinearGradient(0,0,0,800);g.addColorStop(0,'rgba(3,4,10,.9)');g.addColorStop(.6,'rgba(3,4,10,.55)');g.addColorStop(1,'rgba(3,4,10,0)');out.fillStyle=g;out.fillRect(0,0,W,800);
g=out.createLinearGradient(0,1300,0,H);g.addColorStop(0,'rgba(3,4,10,0)');g.addColorStop(.55,'rgba(3,4,10,.85)');g.addColorStop(1,'rgba(3,4,10,.95)');out.fillStyle=g;out.fillRect(0,1300,W,620);
const yazi=(s,y,size,c,rot=0,kutu)=>{out.save();out.translate(540,y);out.rotate(rot);out.font=`900 ${size}px MontY`;let w=out.measureText(s).width;const k=Math.min(1,(kutu?900:960)/w);out.scale(k,k);out.textAlign='center';out.textBaseline='middle';out.lineJoin='round';
 if(kutu){out.shadowColor=kutu;out.shadowBlur=50;pill(-w/2-45,-size*.66,w+90,size*1.32,30,kutu);out.shadowBlur=0}
 else{out.lineWidth=size*.17;out.strokeStyle='#05060d';for(let d=14;d>0;d-=2){out.strokeText(s,d*.6,d)}out.strokeText(s,0,0)}
 out.fillStyle=c;out.fillText(s,0,size*.04);out.restore()};
for(const t of o.yazilar)yazi(...t);
return document.getElementById('c').toDataURL('image/jpeg',.93)}'''
def buyut(s): return ' '.join(str(s).split()).replace('i','İ').replace('ı','I').upper()
def ciz(k,y,hedef):
    sahneler=sorted(k['sahneler'],key=lambda s:s.get('sira',99))
    s=next((s for s in sahneler if s['model']!='kristal'),sahneler[0])
    varsayilan={'rozet':'DİKKAT!','ust':k['kanca']['ust'],'vurgu':k['kanca']['buyuk'],'alt':k.get('seri') or 'İLGİNÇ GERÇEKLER','serit':'SONUNA KADAR İZLE'}
    t={a:buyut((y or {}).get(a) or v) for a,v in varsayilan.items()}
    foto=next((KOK/x['gorsel'] for x in sorted(sahneler,key=lambda x:bool(x.get('cizim'))) if x.get('gorsel') and (KOK/x['gorsel']).exists()),None)
    o=dict(foto=('data:image/'+('svg+xml' if foto and foto.suffix=='.svg' else 'jpeg')+';base64,'+base64.b64encode(foto.read_bytes()).decode()) if foto else None,model=s['model'],parcalar=s.get('parcalar'),renk=s['renk'],rot=-.35,olcek=1.1,camz=7.1,dy=110,yazilar=[
        [t['rozet'],215,100,'#fff',-.04,'#e5142a'],[t['ust'],440,150,'#ffffff'],[t['vurgu'],620,170,'#ffe21f',-.025],
        [t['alt'],1520,78,'#fff'],[t['serit'],1655,56,'#05060d',.02,'#ffe21f']])
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'])
        pg=b.new_page();pg.goto((KOK/'motor'/'sahne.html').as_uri())
        pg.evaluate("document.fonts.load('900 40px MontY')")
        pathlib.Path(hedef).write_bytes(base64.b64decode(pg.evaluate(JS,o).split(',')[1]));b.close()
def uret(k,y,video,hedef):
    try: ciz(k,y,hedef)
    except Exception as e:
        print('küçük resim çizilemedi, videodan kare alınıyor:',type(e).__name__,e)
        subprocess.run(['ffmpeg','-v','error','-y','-ss','2','-i',str(video),'-frames:v','1','-q:v','3',str(hedef)],check=True)
