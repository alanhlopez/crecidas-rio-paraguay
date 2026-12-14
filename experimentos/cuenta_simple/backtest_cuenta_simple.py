"""Cuenta simple (interno, 14/12/2026): "nivel de hoy + subida media de los últimos N días × h", N = 7 y N = 3.
Se compara en las MISMAS fechas y plazos del backtest por bloques de la Fase 1 (experimentos/fase1/resultados_bt_fase1.csv,
1980–2026) contra el v2 publicado y el candidato (mediana q50). La cuenta simple no se entrena: no necesita bloques.
- Situación al emitir: subida d10 > 0,5 m, bajada d10 < −0,5 m, estable el resto (como en la Fase 1).
- IC 95% de la diferencia de error medio (MAE) con bootstrap POR CRECIDA: cada fecha pertenece a la crecida en curso
  (de 30 días antes del cruce de 4,5 m al final de la crecida, eventos.csv); las fechas fuera de crecida se agrupan por año.
- Aparte: fechas de emisión en los 10 días previos a cada pico de crecida (donde la cuenta simple debería pasarse).
- Seguimiento de esta crecida: emisiones originales (registro_eval.csv) y, si hay, del candidato (data/forecasts_candidato/).
Uso: PYTHONPATH=scripts python experimentos/cuenta_simple/backtest_cuenta_simple.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import construir

OUT = Path('experimentos/cuenta_simple'); HZ = [1, 3, 7, 15]
D = construir(); fill, obs = D['fill'], D['obs']
B = pd.read_csv('experimentos/fase1/resultados_bt_fase1.csv', parse_dates=['fecha'], usecols=['fecha', 'h', 'nivel0', 'd10', 'real', 'v2', 'q50'])
B = B[B.h.isin(HZ)].copy()
for n in (7, 3):
    tasa = ((fill - fill.shift(n)) / n).reindex(B.fecha).values
    B[f'simple{n}'] = B.nivel0 + tasa * B.h
B = B.dropna(subset=['simple7', 'simple3'])
B['sit'] = np.where(B.d10 > 0.5, 'subida', np.where(B.d10 < -0.5, 'bajada', 'estable'))
E = pd.read_csv('data/processed/eventos.csv', parse_dates=['cruce', 'fecha_pico'])
grupo = pd.Series(B.fecha.dt.year.map(lambda y: f'año {y}').values, index=B.index)
for _, e in E.iterrows():
    m = (B.fecha >= e.cruce - pd.Timedelta(days=30)) & (B.fecha <= e.cruce + pd.Timedelta(days=int(e.dur)))
    grupo[m] = f'crecida {e.cruce.date()}'
B['grupo'] = grupo
MOD = ['v2', 'q50', 'simple7', 'simple3']; NOM = {'v2': 'v2 publicado', 'q50': 'candidato (q50)', 'simple7': 'cuenta simple 7 d', 'simple3': 'cuenta simple 3 d'}


def boot(s, a, b, n=2000):
    d = pd.DataFrame({'g': s.grupo, 'x': (s[a] - s.real).abs() - (s[b] - s.real).abs()}).groupby('g').x.agg(['sum', 'count'])
    k = np.random.default_rng(0).integers(0, len(d), size=(n, len(d)))
    return np.percentile(d['sum'].values[k].sum(1) / d['count'].values[k].sum(1), [2.5, 97.5]) * 100


R = []
for (sit, h), s in list(B.groupby(['sit', 'h'])) + [(('todas', h), s) for h, s in B.groupby('h')]:
    r = dict(situacion=sit, h=h, fechas=len(s), grupos=s.grupo.nunique())
    for k in MOD: r[f'mae_{k}_cm'] = round((s[k] - s.real).abs().mean() * 100, 1); r[f'sesgo_{k}_cm'] = round((s[k] - s.real).mean() * 100, 1)
    for k in ('simple7', 'simple3'):
        lo, hi = boot(s, k, 'v2'); r[f'{k}_menos_v2_cm'] = round(r[f'mae_{k}_cm'] - r['mae_v2_cm'], 1); r[f'{k}_ic95'] = f'[{lo:+.1f}; {hi:+.1f}]'
    R.append(r)
R = pd.DataFrame(R).sort_values(['situacion', 'h']); R.to_csv(OUT / 'resultados_bloques.csv', index=False)
print('MAE (cm) por situación al emitir; diferencia contra v2 con IC por bootstrap de crecidas')
print(R[['situacion', 'h', 'fechas', 'grupos'] + [f'mae_{k}_cm' for k in MOD] + ['simple7_menos_v2_cm', 'simple7_ic95', 'simple3_menos_v2_cm', 'simple3_ic95']].to_string(index=False))

# 10 días antes de cada pico (crecidas terminadas con pico dentro del backtest)
P = []
for _, e in E.iterrows():
    m = (B.fecha >= e.fecha_pico - pd.Timedelta(days=10)) & (B.fecha < e.fecha_pico)
    P.append(B[m].assign(pico=e.fecha_pico.date()))
P = pd.concat(P)
Q = P.groupby('h').apply(lambda s: pd.Series({'fechas': len(s), 'picos': s.pico.nunique(), **{f'mae_{k}_cm': round((s[k] - s.real).abs().mean() * 100, 1) for k in MOD},
                                               **{f'sesgo_{k}_cm': round((s[k] - s.real).mean() * 100, 1) for k in MOD}})).reset_index()
Q.to_csv(OUT / 'resultados_antes_del_pico.csv', index=False)
print('\nÚltimos 10 días antes de cada pico (sesgo positivo = se pasó)'); print(Q.to_string(index=False))

# Seguimiento de esta crecida: emisiones originales
G = pd.read_csv('data/processed/registro_eval.csv', parse_dates=['emision', 'fecha_objetivo'])
G = G[(G.emision >= '2026-12-03') & G.horizonte_dias.isin(HZ)].copy()
for n in (7, 3):
    G[f'simple{n}'] = G.nivel_al_emitir_m + ((fill - fill.shift(n)) / n).reindex(G.emision).values * G.horizonte_dias
cand = {}
for f in sorted(Path('data/forecasts_candidato').glob('*.json')):
    d = json.load(open(f)); cand.update({(d['datos_hasta'], x['dia']): x['prediccion'] for x in d['proyeccion']})
G['candidato'] = [cand.get((e.strftime('%Y-%m-%d'), h)) for e, h in zip(G.emision, G.horizonte_dias)]
S = G[['emision', 'tipo', 'horizonte_dias', 'fecha_objetivo', 'nivel_al_emitir_m', 'prediccion_m', 'candidato', 'simple7', 'simple3', 'observado_m']].round(2)
S.to_csv(OUT / 'seguimiento_2026.csv', index=False)
V = S.dropna(subset=['observado_m'])
print('\nEsta crecida, emisiones originales con dato observado (error = proyectado − observado, m)')
for k in ['prediccion_m', 'candidato', 'simple7', 'simple3']: V[f'err_{k}'] = V[k] - V.observado_m
print(V.groupby('horizonte_dias')[[c for c in V.columns if c.startswith('err_')]].agg(['mean', 'count']).round(2).to_string())
