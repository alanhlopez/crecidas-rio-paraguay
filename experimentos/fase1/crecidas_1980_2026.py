"""(16/12/2026) RMSE (m) del v2 con la ANA atrasada como llega ("base") contra la persistencia, SOLO en crecidas
(al emitir: nivel > 5 m y subida de 10 días > 0,5 m), con TODO el backtest por bloques de la Fase 1
(experimentos/fase1/resultados_bt_fase1.csv, emisiones 1980–2026). Plazos 7, 15 y 30 días. Métricas: raíz del error cuadrático medio (RMSE) y error medio absoluto (MAE, la de la página).
Intervalos del 90% y del 95% de la diferencia v2 − persistencia por bootstrap de AÑOS (las fechas de una misma crecida no son
independientes): se remuestrean años con reposición, 10.000 veces, semilla fija.
Diferencia negativa = el v2 se equivoca menos. Si el intervalo cruza el 0, no es claramente mejor ni peor.
"""
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[2]
d = pd.read_csv(R / 'experimentos/fase1/resultados_bt_fase1.csv', parse_dates=['fecha'])
d = d[d.h.isin([7, 15, 30]) & (d.nivel0 > 5) & (d.d10 > 0.5)].dropna(subset=['real', 'base', 'persistencia'])
d['anio'] = d.fecha.dt.year
rng = np.random.default_rng(20261216); B = 10_000
filas = []
for h, g in d.groupby('h'):
    e2 = g.groupby('anio').apply(lambda x: pd.Series(dict(sv=((x.base - x.real) ** 2).sum(), sp=((x.persistencia - x.real) ** 2).sum(), n=len(x),
                                                          av=(x.base - x.real).abs().sum(), ap=(x.persistencia - x.real).abs().sum())))
    A = e2.to_numpy(); k = len(A)
    idx = rng.integers(0, k, size=(B, k)); S = A[idx].sum(axis=1)
    dif = np.sqrt(S[:, 0] / S[:, 2]) - np.sqrt(S[:, 1] / S[:, 2])
    v, p = np.sqrt(A[:, 0].sum() / A[:, 2].sum()), np.sqrt(A[:, 1].sum() / A[:, 2].sum())
    # error medio absoluto (la métrica de la tarjeta de la página), con el mismo bootstrap de años
    dm_ = S[:, 3] / S[:, 2] - S[:, 4] / S[:, 2]
    mv, mp = A[:, 3].sum() / A[:, 2].sum(), A[:, 4].sum() / A[:, 2].sum()
    filas.append(dict(h=h, fechas=len(g), anios=k, desde=g.fecha.min().date(), hasta=g.fecha.max().date(),
                      mae_v2=mv, mae_persistencia=mp, mae_dif=mv - mp, mae_dif_ic95_inf=np.percentile(dm_, 2.5), mae_dif_ic95_sup=np.percentile(dm_, 97.5),
                      mae_v2_mejor_en_pct_de_remuestreos=100 * (dm_ < 0).mean(), v2_ana_atrasada=v,
                      persistencia=p, dif=v - p, dif_ic90_inf=np.percentile(dif, 5), dif_ic90_sup=np.percentile(dif, 95), dif_ic95_inf=np.percentile(dif, 2.5), dif_ic95_sup=np.percentile(dif, 97.5),
                      v2_mejor_en_pct_de_remuestreos=100 * (dif < 0).mean()))
T = pd.DataFrame(filas).round(3); T.to_csv(Path(__file__).parent / 'crecidas_1980_2026.csv', index=False)
print(T.T.to_string()); print('años:', sorted(d[d.h == 30].anio.unique()))
