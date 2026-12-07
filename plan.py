"""Bugün kaç video yapılmış, kaç tane yapılmış olmalı? GitHub zamanlayıcısı geç/atlayarak çalışsa bile eksik videoyu tamamlar."""
import os, subprocess, datetime
TR=datetime.timezone(datetime.timedelta(hours=3))
SAATLER=(9,14,19)
simdi=datetime.datetime.now(TR)
gerekli=sum(1 for s in SAATLER if simdi.hour>=s)
bas=simdi.replace(hour=0,minute=0,second=0,microsecond=0).isoformat()
cikti=subprocess.run(['git','log',f'--since={bas}','--grep=video uretildi','--format=%h'],capture_output=True,text=True).stdout.split()
yapilan=len(cikti)
manuel=os.environ.get('EVENT')=='workflow_dispatch' and os.environ.get('ZAMANLAYICI')!='evet'   # dış zamanlayıcı da plana uyar
calis=manuel or yapilan<gerekli
print(f'TR {simdi:%H:%M} | bugün yapılan {yapilan} / şimdiye kadar gereken {gerekli} | manuel={manuel} -> {"ÇALIŞ" if calis else "atla"}')
open(os.environ['GITHUB_OUTPUT'],'a').write(f'calis={"true" if calis else "false"}\n')
