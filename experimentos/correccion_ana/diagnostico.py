"""Corrección ANA (16/12/2026): reproduce las emisiones diarias del 10 al 15/12 y la publicada del 8/12 en cuatro variantes.
  publicado   la ANA cortada donde estaba al emitir (último día completo), variables SIN atraso: en la fecha de emisión las
              9 estaciones quedan en NaN (lo que hizo emitir_v2.py).
  vacias      igual pero forzando las 9 estaciones a NaN en la fecha de emisión (debe coincidir con 'publicado').
  atrasada    variables de la ANA atrasadas el mismo número de días que tenía cada estación al emitir, al entrenar y al
              predecir (en t se usa el dato de t − atraso).
  sincronica  la ANA del mismo día que Asunción (el supuesto del backtest bt_v2; hoy solo posible a posteriori).
Solo plazos 1, 3, 7, 15 y 30 días. No toca ninguna proyección guardada.
Uso: PYTHONPATH=scripts python experimentos/correccion_ana/diagnostico.py
"""
import json, sys
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.proy_corto_v2 import HV, PARAMS, UP, construir, feats_up, serie_up

def emitir_var(t0, ana_hasta, var):
    D = construir(hasta=t0); XB, fill, Y, ok = D['XB'], D['fill'], D['Y'], D['ok']
    idx = fill.index
    if var == 'sincronica': XU = feats_up(idx, t0)
    else: XU = feats_up(idx, ana_hasta)
    if var == 'atrasada':
        lag = {nm: max(0, (t0 - serie_up(c, ana_hasta).dropna().index.max()).days) for c, nm in UP.items()}   # ANA adelantada: atraso 0
        XU = pd.concat([XU[[c for c in XU.columns if c == nm or c.startswith(nm + '_')]].shift(lag[nm]) for nm in UP.values()], axis=1)
    X = pd.concat([XB, XU], axis=1); x0 = X.loc[[t0]].copy()
    if var == 'vacias': x0[XU.columns] = np.nan
    n_vacias = int(x0[list(UP.values())].isna().sum(axis=1).iloc[0])
    out = {}
    for h in HV:
        tr = ok & Y[h].notna()
        out[h] = round(float(fill.loc[t0] + lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]).predict(x0)[0]), 2)
    return out, n_vacias

filas = []
F = sorted((ROOT / 'data/forecasts').glob('2026-12-1*.json'))
for f in F:
    d = json.load(open(f)); t0 = pd.Timestamp(d['datos_hasta'])
    ana_hasta = max(pd.Timestamp(e['ultimo_dato']) for e in d['estaciones_aguas_arriba'])
    pub = {int(r['horizonte_dias']): r['nivel_proyectado_m'] for r in d['indicadores']}
    for var in ['publicado', 'vacias', 'atrasada', 'sincronica']:
        p, nv = emitir_var(t0, ana_hasta, var)
        filas.append(dict(emision=t0.date(), ana_hasta=ana_hasta.date(), variante=var, estaciones_vacias=nv, **{f'h{h}': p[h] for h in HV},
                          **({f'guardada_h{h}': pub.get(h) for h in [3, 7, 15, 30]} if var == 'publicado' else {})))
        print(filas[-1], flush=True)
# la publicada del 8/12 (congelada, web/data/corto_proyeccion.json): DMH hasta el 8/12, ANA hasta el 9/12 (según su meta)
C = json.load(open(ROOT / 'web/data/corto_proyeccion.json'))
pub8 = {int(r['dia']): r['prediccion'] for r in C['rows'] if int(r['dia']) in HV}
for var in ['publicado', 'atrasada']:
    p, nv = emitir_var(pd.Timestamp('2026-12-08'), pd.Timestamp('2026-12-09'), var)
    filas.append(dict(emision=pd.Timestamp('2026-12-08').date(), ana_hasta=pd.Timestamp('2026-12-09').date(), variante=var, estaciones_vacias=nv,
                      **{f'h{h}': p[h] for h in HV}, **({f'guardada_h{h}': pub8.get(h) for h in [3, 7, 15, 30]} if var == 'publicado' else {})))
    print(filas[-1], flush=True)
T = pd.DataFrame(filas); T.to_csv(Path(__file__).parent / 'diagnostico_emisiones.csv', index=False)
