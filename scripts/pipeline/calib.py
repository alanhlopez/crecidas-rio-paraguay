# ESTÁTICO: no forma parte de la cadena diaria (resultado de método, ver README).
from pipeline.rutas import ASU, PROC
import numpy as np, pandas as pd
from pipeline.proy import *
from pipeline.enso import is_nino
# origins: Nov 1 - Jan 15 each Niño season, every 15 days, 1905-2024
orig=[t for t in range(L,len(v)-HMAX-1,15) if is_nino(idx[t]) and (idx[t].month in (11,12) or (idx[t].month==1 and idx[t].day<=15)) and not np.isnan(v[t:t+HMAX+1]).any() and not np.isnan(feats(t)).any()]
cov={h:[] for h in [7,30,90,180,240]}; br=[]; err={h:[] for h in cov}; errp={h:[] for h in cov}
for t0 in orig:
    pick=analogs(t0,exclude_year=yr[t0])
    if len(pick)<8: continue
    P=fan(t0,pick)
    for h in cov:
        lo,me,hi=np.percentile(P[:,h],[10,50,90]); o=v[t0+h]
        cov[h].append(lo<=o<=hi); err[h].append(abs(me-o)); errp[h].append(abs(v[t0]-o))
    p=(P.max(1)>5.5).mean(); o=(v[t0:t0+HMAX+1].max()>5.5); br.append((p,o))
print('n',len(orig))
for h in cov: print(h,'cobertura80',round(np.mean(cov[h]),2),'MAE analog',round(np.mean(err[h]),2),'MAE persist',round(np.mean(errp[h]),2))
b=np.array(br,float); print('Brier',round(((b[:,0]-b[:,1])**2).mean(),3),'clim Brier',round(((b[:,1].mean()-b[:,1])**2).mean(),3))
