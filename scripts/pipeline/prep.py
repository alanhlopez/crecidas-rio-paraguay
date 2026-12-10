import pandas as pd, numpy as np, json
d=pd.read_csv('nivel_rio_asuncion_1904_2026.csv',parse_dates=['fecha']).set_index('fecha')['nivel_m'].asfreq('D').interpolate(limit=10)
E=pd.read_csv('eventos.csv',parse_dates=['cruce','fecha_pico'])
lab={'1904-10-24':'1905','1911-11-21':'1911-12','1919-05-15':'1919','1931-04-17':'1931','1971-01-15':'1971','1979-04-22':'1979','1982-03-28':'1982-83','1988-05-04':'1988','1992-03-31':'1992','1997-06-05':'1997-98','2014-05-06':'2014','2015-11-28':'2015-16','2019-03-24':'2019','2023-03-14':'2023','2026-12-03':'2026 (actual)'}
rows=[]
for c,l in lab.items():
    t=pd.Timestamp(c)
    seg=d[t-pd.Timedelta(days=30):t+pd.Timedelta(days=460)]
    for ts,v in seg.items():
        if np.isnan(v): continue
        rows.append(dict(crecida=l,dia=(ts-t).days,fecha=ts.strftime('%Y-%m-%d'),nivel_m=round(v,2)))
T=pd.DataFrame(rows); T.to_csv('trayectorias.csv',index=False); print(len(T))
E2=E.copy()
E2.insert(0,'crecida',E2.cruce.dt.strftime('%Y-%m-%d'))
E2['cruce']=E2.cruce.dt.strftime('%Y-%m-%d'); E2['fecha_pico']=E2.fecha_pico.dt.strftime('%Y-%m-%d')
E2=E2.drop(columns=['crecida','mes'])
E2.columns=['fecha_cruce_4_5m','pico_m','fecha_pico','dias_hasta_pico','dias_sobre_4_5m','subida_10_dias_m','nivel_60_dias_antes_m']
E2.to_csv('crecidas.csv',index=False)
raw=pd.read_csv('nivel_rio_asuncion_1904_2026.csv',parse_dates=['fecha']).set_index('fecha')['nivel_m']
A=raw.groupby(raw.index.year).agg(maximo_m='max',minimo_m='min',dias='count').reset_index().rename(columns={'fecha':'anio'})
A.to_csv('anual.csv',index=False)
