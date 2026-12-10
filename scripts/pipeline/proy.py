# proy.py — análogos: temporadas con El Niño cuya trayectoria de 60 días (forma y nivel), en la misma época, se parece a la actual
import pandas as pd, numpy as np, json
from pipeline.enso import is_nino
from pipeline.rutas import ASU
d=pd.read_csv(ASU,parse_dates=['fecha']).set_index('fecha')['nivel_m'].asfreq('D').interpolate(limit=30)
v=d.values; idx=d.index; doy=idx.dayofyear.values; yr=idx.year.values
L=60; lags=np.arange(-L,1,5); HMAX=240; K=15
def feats(t): return v[t+lags]
def analogs(t0, k=K, nino_only=True, exclude_year=None, last_ok=None):
    x0=feats(t0); a0=x0-x0[-1]
    cands=[]
    last_ok = last_ok if last_ok is not None else len(v)-HMAX-1
    for t in range(L, last_ok):
        dd=abs(doy[t]-doy[t0]); dd=min(dd,366-dd)
        if dd>30: continue
        if exclude_year is not None and abs(yr[t]-exclude_year)<=1: continue
        if nino_only and not is_nino(idx[t]): continue
        x=feats(t)
        if np.isnan(x).any() or np.isnan(v[t:t+HMAX+1]).any(): continue
        dist=np.sqrt(((x-x[-1]-a0)**2).mean())+0.5*abs(x[-1]-x0[-1])
        cands.append((dist,t))
    cands.sort(); seen=set(); pick=[]
    for dist,t in cands:
        y=(yr[t] if idx[t].month>=8 else yr[t]-1)
        if y in seen: continue
        seen.add(y); pick.append((dist,t))
        if len(pick)==k: break
    return pick
def fan(t0,pick):
    P=np.stack([v[t:t+HMAX+1]-v[t]+v[t0] for _,t in pick])
    return P
if __name__=='__main__':
    t0=len(v)-1; print(idx[t0].date(), v[t0])
    pick=analogs(t0)
    P=fan(t0,pick)
    print([ (idx[t].date().isoformat(), round(dist,2), round(v[t],2)) for dist,t in pick])
    q=np.percentile(P,[10,25,50,75,90],axis=0)
    for h in [7,15,30,60,90,120,180]: print(h, q[:,h].round(2))
    mx=P.max(1); print('P(max>5.5,7,8)', (mx>5.5).mean(), (mx>7).mean(), (mx>8).mean())
    pick2=analogs(t0,nino_only=False); P2=fan(t0,pick2); mx2=P2.max(1)
    print('all years', (mx2>5.5).mean(), (mx2>7).mean(), (mx2>8).mean(), np.percentile(P2,50,axis=0)[[30,90,180]].round(2))
    print([idx[t].date().isoformat() for _,t in pick2])
