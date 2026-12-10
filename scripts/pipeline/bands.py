# ESTÁTICO: no forma parte de la cadena diaria (resultado de método, ver README).
from pipeline.rutas import ASU, PROC
import pandas as pd, numpy as np, json
from pipeline.enso import is_nino
d=pd.read_csv(ASU,parse_dates=['fecha']).set_index('fecha')['nivel_m'].asfreq('D').interpolate(limit=10)
E=pd.read_csv(PROC/'crecidas.csv',parse_dates=['fecha_cruce_4_5m','fecha_pico'])
E['el_nino']=[('sí' if (is_nino(c) or is_nino(p)) else 'no') for c,p in zip(E.fecha_cruce_4_5m,E.fecha_pico)]
E['fecha_cruce_4_5m']=E.fecha_cruce_4_5m.dt.strftime('%Y-%m-%d'); E['fecha_pico']=E.fecha_pico.dt.strftime('%Y-%m-%d')
E.to_csv(PROC/'crecidas.csv',index=False)
done=E[E.estado=='terminada']
print(done.el_nino.value_counts())
rows=[]
for _,e in done.iterrows():
    t=pd.Timestamp(e.fecha_cruce_4_5m)
    s=d[t-pd.Timedelta(days=30):t+pd.Timedelta(days=460)]
    for ts,v in s.items():
        if np.isnan(v): continue
        rows.append((e.el_nino,(ts-t).days,v))
R=pd.DataFrame(rows,columns=['g','dia','v'])
B=R.groupby(['g','dia']).v.agg(p10=lambda x:np.percentile(x,10),p25=lambda x:np.percentile(x,25),mediana='median',p75=lambda x:np.percentile(x,75),p90=lambda x:np.percentile(x,90),n='count').reset_index()
B=B.round(2); B['grupo']=B.g.map({'sí':'Con El Niño','no':'Sin El Niño'}); B=B.drop(columns='g')
B=B[['grupo','dia','p10','p25','mediana','p75','p90','n']]
B.to_csv(PROC/'bandas_todas.csv',index=False)
for g,s in B.groupby('grupo'):
    r=s.loc[s.mediana.idxmax()]; print(g,dict(r)); print(s[s.dia.isin([0,30,60,90,180,365])].to_string())
# also update temporadas with same list
d0=pd.read_csv(ASU,parse_dates=['fecha']).set_index('fecha')['nivel_m']
from pipeline.enso import NINO_START_YEARS
T=pd.read_csv(PROC/'temporadas.csv'); T['el_nino']=['sí' if int(s[:4]) in NINO_START_YEARS else 'no' for s in T.temporada]
T=T.drop(columns='el_nino_fuerte',errors='ignore')[['temporada','el_nino','nivel_1_dic_m','pico_dic_jul_m','fecha_pico']]
T.to_csv(PROC/'temporadas.csv',index=False)
for g,s in T.groupby('el_nino'): print(g,len(s),round(s.pico_dic_jul_m.mean(),2),round((s.pico_dic_jul_m>5.5).mean()*100),round((s.pico_dic_jul_m>7).mean()*100))
