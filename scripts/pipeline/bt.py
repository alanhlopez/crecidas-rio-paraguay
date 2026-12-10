# ESTÁTICO: no forma parte de la cadena diaria (resultado de método, ver README).
from pipeline.rutas import ASU, PROC
import pandas as pd, numpy as np
d=pd.read_csv(ASU,parse_dates=['fecha']).set_index('fecha')['nivel_m'].asfreq('D').interpolate(limit=30)
v=d.values; idx=d.index; doy=idx.dayofyear.values; yr=idx.year.values
H=[7,15,30,60,90,180]; L=60
lags=np.arange(-L,1,5)
valid=[t for t in range(L,len(v)-max(H)) if not np.isnan(v[t+lags]).any() and not np.isnan(v[[t+h for h in H]]).any()]
valid=np.array(valid)
X=np.stack([v[t+lags] for t in valid]); Xa=X-X[:,[-1]]  # shape relative to today
Y=np.stack([v[t+np.array(H)] for t in valid])
clim=pd.Series(v,index=idx).groupby(doy).mean()
def seas_change(t,h): return clim.reindex([((doy[t]+h-1)%366)+1]).values[0]-clim.loc[doy[t]]
origins=valid[(valid>=np.searchsorted(idx,pd.Timestamp('1930-01-01')))][::10]
res={m:{h:[] for h in H} for m in ['persist','clim','analog','analog_lvl']}
fast=[]
pos={t:i for i,t in enumerate(valid)}
for t in origins:
    i=pos[t]
    dd=np.abs(doy[valid]-doy[t]); dd=np.minimum(dd,366-dd)
    ok=(dd<=30)&(np.abs(yr[valid]-yr[t])>1)
    cand=np.where(ok)[0]
    # analog on shape + level
    dist=np.sqrt(((Xa[cand]-Xa[i])**2).mean(1)) + 0.5*np.abs(X[cand,-1]-X[i,-1])
    # one analog per year
    order=cand[np.argsort(dist)]; seen=set(); pick=[]
    for j in order:
        y=yr[valid[j]]
        if y in seen: continue
        seen.add(y); pick.append(j)
        if len(pick)==12: break
    pick=np.array(pick)
    fast.append(v[t]-v[t-10]>1.0)
    for k,h in enumerate(H):
        obs=Y[i,k]
        res['persist'][h].append(abs(v[t]-obs))
        res['clim'][h].append(abs(v[t]+seas_change(t,h)-obs))
        delta=Y[pick,k]-X[pick,-1]
        res['analog'][h].append(abs(v[t]+np.median(delta)-obs))
        res['analog_lvl'][h].append(abs(np.median(Y[pick,k])-obs))
fast=np.array(fast)
print('n origins',len(origins),'fast',fast.sum())
for sub,mask in [('todos',np.ones_like(fast,bool)),('subida rapida >1m/10d',fast)]:
    print('\nMAE (m) -',sub)
    print('h(d) '+' '.join(f'{h:>6}' for h in H))
    for m in res:
        print(f'{m:11s}'+' '.join(f'{np.mean(np.array(res[m][h])[mask]):6.2f}' for h in H))
out=[]
for sub,mask in [('todas las fechas',np.ones_like(fast,bool)),('subida rápida (>1 m en 10 días)',fast)]:
    for m,name in [('persist','Persistencia (queda igual)'),('clim','Persistencia + cambio estacional medio'),('analog','Análogos (12 años más parecidos)')]:
        for h in H:
            out.append(dict(situacion=sub,metodo=name,horizonte_dias=h,error_medio_m=round(float(np.mean(np.array(res[m][h])[mask])),2),n=int(mask.sum())))
pd.DataFrame(out).to_csv(PROC/'backtest.csv',index=False)
