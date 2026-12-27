"""Bugün kaç video yapılmış, kaç tane yapılmış olmalı? GitHub zamanlayıcısı geç/atlayarak çalışsa bile eksik videoyu tamamlar.
Sayılan: başarıyla YÜKLENEN videolar ("video yuklendi" işareti). Eski düzende (GECIS'ten önce) "video uretildi" kaydı sayılırdı."""
import os, subprocess, datetime
TR=datetime.timezone(datetime.timedelta(hours=3))
SAATLER=(13,19,21)   # 21:07 civarı üçüncü video (27 Aralık 2026 kararı)
GECIS=datetime.datetime(2026,12,8,10,0,tzinfo=TR)   # bu andan önceki "uretildi" kayıtları yükleme sayılır
simdi=datetime.datetime.now(TR)
gerekli=sum(1 for s in SAATLER if simdi.hour>=s)
bas=simdi.replace(hour=0,minute=0,second=0,microsecond=0)
def say(grep,since,until=None):
    a=['git','log',f'--since={since.isoformat()}','--grep='+grep,'--format=%h']
    if until: a.append(f'--until={until.isoformat()}')
    return len(subprocess.run(a,capture_output=True,text=True).stdout.split())
yapilan=say('video yuklendi',bas)
if bas<GECIS: yapilan+=say('video uretildi',bas,GECIS)
def son_hatalar(saat=3):
    """Son birkaç saatteki BAŞARISIZ çalıştırma sayısı (art arda hatada Gemini parası yakmamak için). gh çalışmazsa 0 sayar."""
    try:
        r=subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/video.yml/runs?per_page=30&status=failure",
            '-q','.workflow_runs[]|.created_at'],capture_output=True,text=True,timeout=40)
        if r.returncode: return 0
        sinir=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(hours=saat)
        return sum(1 for z in r.stdout.split() if datetime.datetime.fromisoformat(z.replace('Z','+00:00'))>sinir)
    except Exception: return 0
manuel=os.environ.get('EVENT')=='workflow_dispatch' and os.environ.get('ZAMANLAYICI')!='evet'   # dış zamanlayıcı da plana uyar
hata=son_hatalar() if (yapilan<gerekli and not manuel) else 0
dinlen=hata>=3   # son 3 saatte 3+ hata: bir süre dur, yeniden deneyip para harcama
calis=manuel or (yapilan<gerekli and not dinlen)
print(f'TR {simdi:%H:%M} | bugün yüklenen {yapilan} / şimdiye kadar gereken {gerekli} | son 3 saatte hata {hata} | manuel={manuel} -> {"ÇALIŞ" if calis else ("atla (art arda hata, dinleniyor)" if dinlen and yapilan<gerekli else "atla")}')
open(os.environ['GITHUB_OUTPUT'],'a').write(f'calis={"true" if calis else "false"}\n')
