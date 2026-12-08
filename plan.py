"""Bugün kaç video yapılmış, kaç tane yapılmış olmalı? GitHub zamanlayıcısı geç/atlayarak çalışsa bile eksik videoyu tamamlar.
Sayılan: başarıyla YÜKLENEN videolar ("video yuklendi" işareti). Eski düzende (GECIS'ten önce) "video uretildi" kaydı sayılırdı."""
import os, subprocess, datetime
TR=datetime.timezone(datetime.timedelta(hours=3))
SAATLER=(9,14,19)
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
manuel=os.environ.get('EVENT')=='workflow_dispatch' and os.environ.get('ZAMANLAYICI')!='evet'   # dış zamanlayıcı da plana uyar
calis=manuel or yapilan<gerekli
print(f'TR {simdi:%H:%M} | bugün yüklenen {yapilan} / şimdiye kadar gereken {gerekli} | manuel={manuel} -> {"ÇALIŞ" if calis else "atla"}')
open(os.environ['GITHUB_OUTPUT'],'a').write(f'calis={"true" if calis else "false"}\n')
