# ESTÁTICO: no forma parte de la cadena diaria (resultado de método, ver README).
# calib.py — prueba de los escenarios por análogos (proy.py) en fechas pasadas con El Niño. Escribe calibracion.csv.
# 13/12/2026: corregida una fuga. Antes, los años parecidos de cada fecha de prueba podían ser POSTERIORES a ella (solo se
# excluía ±1 año). Ahora solo cuentan análogos cuya trayectoria completa (240 días) terminó antes de la fecha de prueba.
# Uso: python -m pipeline.calib [--con-fuga]   (--con-fuga reproduce el cálculo anterior, para comparar)
import sys
from pipeline.rutas import ASU, PROC
import numpy as np, pandas as pd
from pipeline.proy import *
from pipeline.enso import is_nino
# origins: Nov 1 - Jan 15 each Niño season, every 15 days, 1905-2024
orig=[t for t in range(L,len(v)-HMAX-1,15) if is_nino(idx[t]) and (idx[t].month in (11,12) or (idx[t].month==1 and idx[t].day<=15)) and not np.isnan(v[t:t+HMAX+1]).any() and not np.isnan(feats(t)).any()]
cov={h:[] for h in [7,30,90,180,240]}; br=[]; err={h:[] for h in cov}; errp={h:[] for h in cov}
for t0 in orig:
    pick=analogs(t0,exclude_year=yr[t0]) if '--con-fuga' in sys.argv else analogs(t0,exclude_year=yr[t0],last_ok=t0-HMAX)
    if len(pick)<8: continue
    P=fan(t0,pick)
    for h in cov:
        lo,me,hi=np.percentile(P[:,h],[10,50,90]); o=v[t0+h]
        cov[h].append(lo<=o<=hi); err[h].append(abs(me-o)); errp[h].append(abs(v[t0]-o))
    p=(P.max(1)>5.5).mean(); o=(v[t0:t0+HMAX+1].max()>5.5); br.append((p,o))
n_ok=len(cov[7]); print('n',len(orig),'con al menos 8 análogos',n_ok)
for h in cov: print(h,'cobertura80',round(np.mean(cov[h]),2),'MAE analog',round(np.mean(err[h]),2),'MAE persist',round(np.mean(errp[h]),2))
b=np.array(br,float); print('Brier',round(((b[:,0]-b[:,1])**2).mean(),3),'clim Brier',round(((b[:,1].mean()-b[:,1])**2).mean(),3))
out=pd.DataFrame([dict(horizonte_dias=h,dentro_franja_pct=int(round(100*np.mean(cov[h]))),error_mediana_m=round(float(np.mean(err[h])),2),error_quedarse_igual_m=round(float(np.mean(errp[h])),2)) for h in [7,30,90,180]])
dest=PROC/('calibracion_con_fuga.csv' if '--con-fuga' in sys.argv else 'calibracion.csv'); out.to_csv(dest,index=False); print(out.to_string(index=False)); print('escrito',dest)
