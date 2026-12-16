"""Corrección ANA (16/12/2026): backtest por bloques de 5 años, 1980–2026 (mismo esquema que proy_corto_v2.backtest),
plazos 1, 3, 7, 15 y 30 días. Variantes:
  publicado    entrenado con la ANA del mismo día y prediciendo con las 9 estaciones vacías (NaN): lo que hizo emitir_v2.py
               cada vez que la ANA llegó con atraso (todas las emisiones diarias del 10 al 15/12/2026).
  sincronico   entrenado y predicho con la ANA del mismo día (supuesto de bt_v2.csv; no se puede emitir así).
  atraso1/2/3  ANA atrasada 1, 2 o 3 días en todas las estaciones, igual al entrenar y al predecir (la corrección).
  persistencia el nivel de hoy.
Salida: backtest_predicciones.csv (una fila por fecha y plazo).
Uso: PYTHONPATH=scripts python experimentos/correccion_ana/backtest.py   (~20–30 min)
"""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.proy_corto_v2 import HV, PARAMS, UP, construir

def atrasar(XU, l):
    return XU.shift(l)   # todas las columnas de la ANA (nivel y cambios) con el dato de t − l

D = construir(); XB, XU, fill, Y, ok = D['XB'], D['XU'], D['fill'], D['Y'], D['ok']
SETS = {'sincronico': pd.concat([XB, XU], axis=1)}
for l in (1, 2, 3): SETS[f'atraso{l}'] = pd.concat([XB, atrasar(XU, l)], axis=1)
blocks = [(y, y + 4) for y in range(1980, 2020, 5)] + [(2020, 2026)]
recs = []; t = time.time()
for a, b in blocks:
    start, end = pd.Timestamp(f'{a}-01-01'), pd.Timestamp(f'{b}-12-31')
    te = ok & (XB.index >= start) & (XB.index <= end)
    for h in HV:
        tr = ok & Y[h].notna() & (XB.index + pd.Timedelta(days=h) < start); ts = te & Y[h].notna()
        df = pd.DataFrame({'fecha': XB.index[ts], 'h': h, 'nivel0': fill[ts].values, 'd10': XB.loc[ts, 'd10'].values,
                           'real': (fill[ts] + Y.loc[ts, h]).values, 'persistencia': fill[ts].values})
        for nm, X in SETS.items():
            m = lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]); df[nm] = fill[ts].values + m.predict(X[ts])
            if nm == 'sincronico':   # mismo modelo, prediciendo con las 9 estaciones vacías
                Xn = X[ts].copy(); Xn[XU.columns] = np.nan; df['publicado'] = fill[ts].values + m.predict(Xn)
        recs.append(df)
    print(f'bloque {a}-{b} listo ({time.time() - t:.0f} s)', flush=True)
pd.concat(recs, ignore_index=True).round(4).to_csv(Path(__file__).parent / 'backtest_predicciones.csv', index=False)
print('escrito backtest_predicciones.csv')
