"""¿Los rangos calibrados (alrededor de la línea del v2) habrían contenido lo observado en esta crecida, mejor que los actuales?
Solo emisiones ORIGINALES desde el 3/12/2026: la publicada del 8/12 y las guardadas el día de emisión (data/forecasts/).
Rango calibrado = predicción del v2 + cuantiles calibrados del error del v2 según la situación al emitir
(resultados/rangos_v2_calibrados.csv, regla de calibrar_subidas.py), interpolados entre 1, 3, 7, 15 y 30 días.
Uso: PYTHONPATH=scripts python experimentos/fase1/rangos_vs_crecida.py
"""
import numpy as np
import pandas as pd

from modelo.registrar import asuncion, proyecciones

obs = asuncion(); fill = obs.asfreq('D').interpolate(limit=10)
R = pd.read_csv('experimentos/fase1/resultados/rangos_v2_calibrados.csv')
filas = []
for p in proyecciones():
    if p['emision'] < '2026-12-03': continue
    t0 = pd.Timestamp(p['emision']); d10 = fill[t0] - fill[t0 - pd.Timedelta(days=10)]
    sit = 'subida' if d10 > 0.5 else ('bajada' if d10 < -0.5 else 'estable'); r = R[R.situacion == sit].sort_values('horizonte_dias')
    for x in p['filas']:
        o = obs.get(pd.Timestamp(x['fecha']))
        if o is None or pd.isna(o): continue
        q = {k: x['prediccion'] + float(np.interp(x['dia'], r.horizonte_dias, r[f'e_{k}'])) for k in ('p05', 'p20', 'p80', 'p95')}
        filas.append(dict(emision=p['emision'], tipo=p['tipo'], situacion=sit, h=x['dia'], observado=o, prediccion=x['prediccion'],
                          actual_p05=x['p05'], actual_p95=x['p95'], cal_p05=round(q['p05'], 2), cal_p95=round(q['p95'], 2),
                          actual_amplio=x['p05'] <= o <= x['p95'], cal_amplio=q['p05'] <= o <= q['p95'],
                          actual_central=x['p20'] <= o <= x['p80'], cal_central=q['p20'] <= o <= q['p80']))
F = pd.DataFrame(filas); F.to_csv('experimentos/fase1/resultados/rangos_vs_crecida.csv', index=False)
print(F[F.h.isin([1, 3, 5])][['emision', 'h', 'observado', 'prediccion', 'actual_p05', 'actual_p95', 'cal_p05', 'cal_p95', 'actual_amplio', 'cal_amplio']].to_string(index=False))
print(F.groupby('h')[['actual_amplio', 'cal_amplio', 'actual_central', 'cal_central']].agg(['sum', 'count']).head(6).to_string())
