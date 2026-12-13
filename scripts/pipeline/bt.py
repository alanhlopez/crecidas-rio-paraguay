# ESTÁTICO: no forma parte de la cadena diaria (resultado de método, ver README).
# bt.py — "¿Alcanza con mirar cómo viene el río?": persistencia, persistencia + cambio estacional y análogos. Escribe backtest.csv.
# 13/12/2026: corregidas dos fugas. Antes (1) los años parecidos podían ser posteriores a la fecha de prueba (solo se excluía
# ±1 año) y (2) el cambio estacional medio se calculaba con toda la serie, incluidos años futuros. Ahora solo cuentan análogos
# cuyo dato a 180 días ya existía en la fecha de prueba, y la curva estacional usa solo años anteriores.
# Uso: python -m pipeline.bt [--con-fuga]   (--con-fuga reproduce el cálculo anterior en backtest_con_fuga.csv)
import sys
FUGA = '--con-fuga' in sys.argv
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
# curva estacional solo con años anteriores: media por día del año de los años < Y
_df=pd.DataFrame({'y':yr,'d':doy,'v':v}).dropna()
_sum=_df.pivot_table(index='y',columns='d',values='v',aggfunc='sum').fillna(0).cumsum().shift(1)
_cnt=_df.pivot_table(index='y',columns='d',values='v',aggfunc='count').fillna(0).cumsum().shift(1)
clim_prev=(_sum/_cnt)
def seas_change(t,h):
    d1=((doy[t]+h-1)%366)+1
    if FUGA: return clim.reindex([d1]).values[0]-clim.loc[doy[t]]
    c=clim_prev.loc[yr[t]]; return c.get(d1,np.nan)-c.get(doy[t],np.nan)
origins=valid[(valid>=np.searchsorted(idx,pd.Timestamp('1930-01-01')))][::10]
res={m:{h:[] for h in H} for m in ['persist','clim','analog','analog_lvl']}
fast=[]
pos={t:i for i,t in enumerate(valid)}
for t in origins:
    i=pos[t]
    dd=np.abs(doy[valid]-doy[t]); dd=np.minimum(dd,366-dd)
    ok=(dd<=30)&(np.abs(yr[valid]-yr[t])>1) if FUGA else (dd<=30)&(valid+max(H)<=t)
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
pd.DataFrame(out).to_csv(PROC/('backtest_con_fuga.csv' if FUGA else 'backtest.csv'),index=False)
