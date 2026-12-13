"""Fase 1 (13/12/2026): backtest por bloques de 5 años del modelo de proyección a 1–30 días, con la ANA atrasada como llega.

Mismo esquema que modelo/proy_corto_v2.backtest(): bloques 1980–84 … 2015–19 y 2020–26; cada bloque se entrena solo con
fechas cuyo objetivo cae antes del inicio del bloque; mismos parámetros de LightGBM. Modelos (columnas de salida):
  v2            el modelo publicado (estaciones ANA al día: optimista)
  base          LÍNEA BASE HONESTA: v2 con cada estación ANA atrasada 1 día y Porto Murtinho 2 (lo que mostraron las emisiones
                del 10, 11 y 12/12/2026: 1 día en todas; Porto Murtinho 1, 2 y 1)
  acel          base + cambio de la tasa diaria a 3 y 7 días: (subida de 3 días/3 − la de los 3 anteriores/3) y lo mismo a 7
  corrientes    base + Paraná en Corrientes (ANA hasta 17/5/2024, INA desde ahí; sin los 14 días reconstruidos), atrasada 1 día:
                nivel, cambio a 7/15/30 días, Asunción − Corrientes y su cambio a 15 días
  q05 … q95     base con objetivo de cuantil (LightGBM 'quantile'), alfa 0,05 0,10 0,25 0,50 0,75 0,90 0,95
Columnas de contexto: nivel0, d10 (subida de 10 días al emitir), sube7 (los 7 días previos subió cada día),
sube_despues (subió más de 1 m en los 10 días previos a la fecha proyectada).
Uso: PYTHONPATH=scripts python experimentos/fase1/backtest_fase1.py SALIDA.csv   (~30–40 min)
"""
import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import HV, PARAMS, UP, construir
from pipeline.rutas import PAR

ATRASO = {nm: 1 for nm in UP.values()}; ATRASO['pmurtinho'] = 2
ALFAS = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]


def atrasar(XU):
    out = XU.copy()
    for nm, l in ATRASO.items():
        cols = [c for c in XU.columns if c == nm or c.startswith(nm + '_')]
        out[cols] = XU[cols].shift(l)
    return out


def feats_acel(fill):
    t3, t7 = (fill - fill.shift(3)) / 3, (fill - fill.shift(7)) / 7
    return pd.DataFrame({'cambio_tasa3': t3 - t3.shift(3), 'cambio_tasa7': t7 - t7.shift(7)}, index=fill.index)


def feats_corrientes(fill):
    c = pd.read_csv(PAR / '68100000_Corrientes_extendida.csv', parse_dates=['fecha'])
    c = c[~c.fuente.str.startswith('reconstruido')].groupby('fecha').nivel_cm.mean() / 100
    s = c.asfreq('D').interpolate(limit=5).reindex(fill.index).shift(1)
    X = pd.DataFrame({'corrientes': s}, index=fill.index)
    for l in [7, 15, 30]: X[f'corrientes_d{l}'] = s - s.shift(l)
    X['asu_menos_cor'] = fill - s; X['asu_menos_cor_d15'] = X.asu_menos_cor - X.asu_menos_cor.shift(15)
    return X


def main(salida):
    D = construir()
    XB, XU, fill, obs, Y, ok = D['XB'], D['XU'], D['fill'], D['obs'], D['Y'], D['ok']
    XUa = atrasar(XU)
    SETS = {'v2': pd.concat([XB, XU], axis=1), 'base': pd.concat([XB, XUa], axis=1),
            'acel': pd.concat([XB, XUa, feats_acel(fill)], axis=1), 'corrientes': pd.concat([XB, XUa, feats_corrientes(fill)], axis=1)}
    dif = fill.diff(); sube7 = (dif > 0).astype(int).rolling(7).sum() == 7
    blocks = [(y, y + 4) for y in range(1980, 2020, 5)] + [(2020, 2026)]
    recs = []; t0 = time.time()
    for a, b in blocks:
        start, end = pd.Timestamp(f'{a}-01-01'), pd.Timestamp(f'{b}-12-31')
        te = ok & (XB.index >= start) & (XB.index <= end)
        for h in HV:
            tr = ok & Y[h].notna() & (XB.index + pd.Timedelta(days=h) < start); ts = te & Y[h].notna()
            idx = XB.index[ts]; tgt = idx + pd.Timedelta(days=h)
            df = pd.DataFrame({'fecha': idx, 'h': h, 'nivel0': fill[ts].values, 'd10': XB.loc[ts, 'd10'].values,
                               'sube7': sube7[ts].values, 'real': (fill[ts] + Y.loc[ts, h]).values,
                               'sube_despues': (obs.reindex(tgt).values - fill.reindex(tgt - pd.Timedelta(days=10)).values) > 1.0,
                               'persistencia': fill[ts].values})
            for nm, X in SETS.items():
                m = lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]); df[nm] = fill[ts].values + m.predict(X[ts])
            Xb = SETS['base']
            for al in ALFAS:
                m = lgb.LGBMRegressor(**PARAMS, objective='quantile', alpha=al).fit(Xb[tr], Y.loc[tr, h])
                df[f'q{int(round(al * 100)):02d}'] = fill[ts].values + m.predict(Xb[ts])
            recs.append(df); print(f'bloque {a}–{b} h={h}: {ts.sum()} fechas ({time.time() - t0:.0f} s)', flush=True)
    pd.concat(recs, ignore_index=True).to_csv(salida, index=False); print('escrito', salida)


if __name__ == '__main__':
    main(sys.argv[1])
