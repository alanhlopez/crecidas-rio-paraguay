"""Evalúa backtest_predicciones.csv: error medio absoluto (MAE) y sesgo (predicción − real) por variante, plazo y corte, con
intervalo del 95% por bootstrap de años (10.000 remuestreos, semilla fija). Cortes: todas las fechas; subida rápida (subida de
10 días > 1 m, el corte de la tarjeta); crecidas (nivel > 5 m y subida de 10 días > 0,5 m). También la diferencia de MAE de
cada variante contra 'publicado' y la cobertura de los rangos publicados desde el 14/12 (data/processed/rangos_v2.csv,
calibrados alrededor del v2 con la ANA del mismo día) puestos alrededor de cada línea, 1990–2026, por situación al emitir.
Uso: python experimentos/correccion_ana/evaluar.py
"""
from pathlib import Path
import numpy as np, pandas as pd
AQ = Path(__file__).parent; ROOT = AQ.parents[1]
B = pd.read_csv(AQ / 'backtest_predicciones.csv', parse_dates=['fecha']); B['anio'] = B.fecha.dt.year
VAR = ['publicado', 'atraso1', 'atraso2', 'atraso3', 'sincronico', 'persistencia']
CORTES = {'todas': B.h > 0, 'subida rápida (>1 m en 10 d)': B.d10 > 1.0, 'crecidas (>5 m y subiendo)': (B.nivel0 > 5) & (B.d10 > 0.5)}
rng = np.random.default_rng(20261216); NB = 10_000
filas = []
for cn, msk in CORTES.items():
    for h, g in B[msk].groupby('h'):
        anios = g.anio.unique(); idx = rng.integers(0, len(anios), size=(NB, len(anios)))
        A = {v: g.assign(ae=(g[v] - g.real).abs(), e=g[v] - g.real).groupby('anio')[['ae', 'e']].sum().reindex(anios) for v in VAR}
        n = g.groupby('anio').size().reindex(anios).to_numpy()
        N = n[idx].sum(axis=1)
        mae_b = {v: A[v].ae.to_numpy()[idx].sum(axis=1) / N for v in VAR}
        for v in VAR:
            mae, ses = A[v].ae.sum() / n.sum(), A[v].e.sum() / n.sum()
            ses_b = A[v].e.to_numpy()[idx].sum(axis=1) / N; d = mae_b[v] - mae_b['publicado']
            filas.append(dict(corte=cn, h=h, variante=v, fechas=int(n.sum()), anios=len(anios), mae_m=mae,
                              mae_ic95=f'{np.percentile(mae_b[v], 2.5):.3f} a {np.percentile(mae_b[v], 97.5):.3f}', sesgo_m=ses,
                              sesgo_ic95=f'{np.percentile(ses_b, 2.5):.3f} a {np.percentile(ses_b, 97.5):.3f}',
                              dif_mae_vs_publicado=mae - A['publicado'].ae.sum() / n.sum(),
                              dif_ic95=f'{np.percentile(d, 2.5):.3f} a {np.percentile(d, 97.5):.3f}'))
T = pd.DataFrame(filas).round(3); T.to_csv(AQ / 'metricas.csv', index=False)
# cobertura de los rangos publicados (rangos_v2.csv) alrededor de cada línea, 1990–2026
R = pd.read_csv(ROOT / 'data/processed/rangos_v2.csv')
C = B[B.fecha >= '1990-01-01'].copy(); C['situacion'] = np.where(C.d10 > 0.5, 'subida', np.where(C.d10 < -0.5, 'bajada', 'estable'))
C = C.merge(R, left_on=['situacion', 'h'], right_on=['situacion', 'horizonte_dias'])
cob = []
for v in ['sincronico', 'publicado', 'atraso1']:
    e = C.real - C[v]
    C[f'a_{v}'] = (e >= C.e_p05) & (e <= C.e_p95); C[f'c_{v}'] = (e >= C.e_p20) & (e <= C.e_p80)
for (s, h), g in C.groupby(['situacion', 'h']):
    cob.append(dict(situacion=s, h=h, n=len(g), declarada_amplio_pct=g.cobertura_amplio_pct.iloc[0], declarada_central_pct=g.cobertura_central_pct.iloc[0],
                    **{f'amplio_{v}_pct': round(100 * g[f'a_{v}'].mean()) for v in ['sincronico', 'publicado', 'atraso1']},
                    **{f'central_{v}_pct': round(100 * g[f'c_{v}'].mean()) for v in ['sincronico', 'publicado', 'atraso1']}))
pd.DataFrame(cob).to_csv(AQ / 'cobertura_rangos_publicados.csv', index=False)
print(T[T.variante.isin(['publicado', 'atraso1', 'persistencia'])].to_string(index=False))
print(pd.DataFrame(cob).to_string(index=False))
