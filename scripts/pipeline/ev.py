import pandas as pd, numpy as np
d=pd.read_csv('nivel_rio_asuncion_1904_2026.csv',parse_dates=['fecha']).set_index('fecha')['nivel_m']
d=d.asfreq('D').interpolate(limit=10)
TH=4.5
above=d>=TH
# episodes: crossing up after >=60 days below
ev=[]; i=0; idx=d.index; vals=d.values
below_run=999
start=None
for k,(t,v) in enumerate(zip(idx,vals)):
    if np.isnan(v): continue
    if v>=TH:
        if start is None and below_run>=60: start=k
        below_run=0
    else:
        below_run+=1
        if start is not None and below_run>=60:
            ev.append((start,k-60)); start=None
if start is not None: ev.append((start,len(vals)-1))
rows=[]
for s,e in ev:
    seg=d.iloc[s:e+1]; pk=seg.idxmax()
    r10=d.iloc[s]-d.iloc[s-10]
    rows.append(dict(cruce=idx[s].date(),mes=idx[s].month,pico=seg.max(),fecha_pico=pk.date(),dias_a_pico=(pk-idx[s]).days,dur=(e-s+1),sube10=round(r10,2),nivel_m60=round(d.iloc[s-60],2)))
E=pd.DataFrame(rows)
pd.set_option('display.width',200)
print(len(E)); print(E.to_string())
E.to_csv('eventos.csv',index=False)
