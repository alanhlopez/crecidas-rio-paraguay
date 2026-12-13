"""Seguimiento de la crecida 2026 (caso aparte, no regla): cada proyección del v2 emitida desde el 3/12/2026 contra lo observado.
- 'registrada': la que guardó la cadena ese día (data/forecasts/) o la publicada del 8/12 (corto_proyeccion.json).
- 'reemitida': fechas sin proyección guardada (3–7 y 9/12), recalculadas hoy con emitir_v2.emitir(hasta=fecha). Usa los datos
  como están hoy: si la DMH corrigió algún día o la ANA completó datos que en ese momento no estaban, la reemisión los ve.
Uso: PYTHONPATH=scripts python experimentos/fase1/seguimiento_2026.py SALIDA.csv
"""
import json
import sys

import pandas as pd

from modelo.emitir_v2 import emitir, errores_backtest
from pipeline.rutas import ASU, FORECASTS, PROC

obs = pd.read_csv(ASU, parse_dates=['fecha']).drop_duplicates('fecha', keep='last').set_index('fecha').nivel_m
fechas = pd.date_range('2026-12-03', obs.index.max())
eb = errores_backtest(); filas = []
for f in fechas:
    g = FORECASTS / f'{f:%Y-%m-%d}.json'
    if g.exists():
        d = json.load(open(g)); rows, origen, n0 = d['proyeccion'], 'registrada', d['nivel_al_emitir_m']
    elif f == pd.Timestamp('2026-12-08'):
        C = json.load(open(PROC / 'corto_proyeccion.json')); rows = [r for r in C['rows'] if r['dia'] > 0]; origen = 'publicada 8/12'
        n0 = next(r['observado'] for r in C['rows'] if r['dia'] == 0)
    else:
        r = emitir(f, eb); rows, origen, n0 = [x for x in r['rows'] if x['dia'] > 0], 'reemitida', round(r['nivel0'], 2)
    for x in rows:
        t = pd.Timestamp(x['fecha']); o = obs.get(t)
        filas.append(dict(emision=f.date(), origen=origen, nivel_al_emitir_m=n0, horizonte_dias=x['dia'], fecha=t.date(), prediccion_m=x['prediccion'],
                          p05_m=x['p05'], p95_m=x['p95'], observado_m=None if o is None or pd.isna(o) else o))
S = pd.DataFrame(filas); S['error_m'] = (S.prediccion_m - S.observado_m).round(2); S['dentro_5_95'] = (S.observado_m >= S.p05_m) & (S.observado_m <= S.p95_m)
S.to_csv(sys.argv[1], index=False)
V = S.dropna(subset=['observado_m'])
print(V.pivot_table(index=['emision', 'origen', 'nivel_al_emitir_m'], columns='horizonte_dias', values='error_m').iloc[:, :10].to_string())
print('\nError medio (predicción − observado), por horizonte:'); print(V.groupby('horizonte_dias').agg(n=('error_m', 'size'), sesgo_m=('error_m', 'mean'), dentro_5_95=('dentro_5_95', 'mean')).round(2).head(10).to_string())
