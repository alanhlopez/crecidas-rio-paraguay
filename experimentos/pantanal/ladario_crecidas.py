# ladario_crecidas.py — nivel del Pantanal (Ladário, ANA 66825000) al empezar cada crecida de Asunción (crecidas.csv).
# pct_14d: percentil del promedio de Ladário en los 14 días que terminan en el cruce de 4,5 m, contra las mismas fechas de
# cada otro año 1900–2026 (mismo criterio que la página Cuenca). pct_max120: lo mismo con el máximo de los 120 días previos.
# Pantanal 'bajo' = pct_14d < 50 (debajo de la mediana). Uso: python experimentos/pantanal/ladario_crecidas.py (desde la raíz)

import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
LA=pd.read_csv('data/raw/estaciones/66825000_Ladario.csv',parse_dates=['fecha']).groupby('fecha').nivel_cm.mean().asfreq('D')/100
E=pd.read_csv('data/processed/crecidas.csv',parse_dates=['fecha_cruce_4_5m','fecha_pico'])
def win(t,days,agg):
    vals={}
    for y in range(1900,2027):
        b=t-pd.DateOffset(years=t.year-y); a=b-pd.Timedelta(days=days)
        s=LA[a:b]
        if s.count()>=days*0.7: vals[y]=getattr(s,agg)()
    v=pd.Series(vals); now=v.get(t.year,np.nan); h=v.drop(t.year,errors='ignore')
    return round(now,2), (None if np.isnan(now) else int(round((h<now).mean()*100))), len(h)
rows=[]
for _,e in E.iterrows():
    t=e.fecha_cruce_4_5m; n,p,ny=win(t,13,'mean'); m,pm,_=win(t,120,'max')
    rows.append(dict(cruce=t.date(),pico=e.pico_m,el_nino=e.el_nino,estado=e.estado,ladario_14d=n,pct_14d=p,ladario_max120=m,pct_max120=pm,anios=ny))
R=pd.DataFrame(rows); R.to_csv('experimentos/pantanal/ladario_crecidas.csv',index=False)
N=R[R.el_nino=='sí']; print(N.to_string(index=False))
T=N[N.estado=='terminada']
for thr in [50,75,90]: print(f'Con El Niño terminadas n={len(T)}: pct_14d ≥{thr}: {(T.pct_14d>=thr).sum()}  | pct_max120 ≥{thr}: {(T.pct_max120>=thr).sum()}')
G=R[R.estado=='terminada']
print('Sin El Niño terminadas', (G.el_nino=='no').sum())
