"""Tablas y regla de aprobación (fijada antes de ver resultados, 10/12/2026).

Regla: plazo principal 15 días. Pasa si el MAE de v2+lluvia < MAE de v2 en subidas rápidas Y en crecidas (≥4,5 m),
en al menos 2 de los 3 últimos bloques (2010–14, 2015–19, 2020–26), y en el total del backtest ninguna otra combinación
de plazo (1, 3, 7, 15, 30) y situación (todas, crecida, subida rápida, bajada) empeora más de 2 cm.
Situaciones medidas en la fecha de EMISIÓN (como las métricas publicadas): subida rápida d10 > 1 m, bajada d10 < −0,5 m,
crecida nivel ≥ 4,5 m. Aparte, como información extra, medidas en la fecha proyectada.
Se evalúa con la variante 'lluvia_real' (lo que habría estado disponible); 'lluvia_final' se reporta al lado.

Uso: python experimentos/lluvia/evaluar.py BT_LLUVIA.csv SALIDA_DIR
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ULTIMOS = ['2010–2014', '2015–2019', '2020–2026']
MODELOS = ['v2', 'lluvia_final', 'lluvia_real']


def situaciones(bt, en='emision'):
    if en == 'emision':
        return {'todas': bt.h > 0, 'crecida ≥4,5 m': bt.nivel0 >= 4.5, 'subida rápida': bt.d10 > 1.0, 'bajada': bt.d10 < -0.5}
    return {'todas': bt.h > 0, 'crecida ≥4,5 m': bt.real >= 4.5, 'subida rápida': bt.d10_obj > 1.0, 'bajada': bt.d10_obj < -0.5}


def metricas(bt, sit):
    filas = []
    for sn, m in sit.items():
        for h, g in bt[m].groupby('h'):
            r = dict(situacion=sn, h=h, n=len(g))
            for k in MODELOS:
                e = g[k] - g.real
                r[f'mae_{k}'] = e.abs().mean(); r[f'rmse_{k}'] = np.sqrt((e ** 2).mean()); r[f'sesgo_{k}'] = e.mean()
            filas.append(r)
    t = pd.DataFrame(filas)
    for k in MODELOS[1:]:
        t[f'dif_mae_{k}_cm'] = 100 * (t[f'mae_{k}'] - t.mae_v2)
    return t


def bootstrap(bt, mask, modelo, n=2000, trozo=90, semilla=0):
    """IC 95% de MAE(modelo) − MAE(v2) remuestreando trozos de 90 días de fechas de emisión (errores autocorrelacionados)."""
    g = bt[mask].copy()
    g['trozo'] = (g.fecha - pd.Timestamp('1980-01-01')).dt.days // trozo
    ag = g.assign(a=(g[modelo] - g.real).abs(), b=(g.v2 - g.real).abs()).groupby('trozo')[['a', 'b']].agg(['sum', 'count'])
    sa, sb, c = ag[('a', 'sum')].values, ag[('b', 'sum')].values, ag[('a', 'count')].values
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(c), size=(n, len(c)))
    d = (sa[idx].sum(1) - sb[idx].sum(1)) / c[idx].sum(1)
    return 100 * (sa.sum() - sb.sum()) / c.sum(), 100 * np.percentile(d, 2.5), 100 * np.percentile(d, 97.5), len(c)


def main(bt_path, salida):
    salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    bt = pd.read_csv(bt_path, parse_dates=['fecha'])
    sit = situaciones(bt)
    total = metricas(bt, sit)
    total.round(4).to_csv(salida / 'metricas_total.csv', index=False)
    metricas(bt, situaciones(bt, 'objetivo')).round(4).to_csv(salida / 'metricas_total_fecha_proyectada.csv', index=False)
    porbloque = pd.concat([metricas(g, situaciones(g)).assign(bloque=b) for b, g in bt.groupby('bloque')])
    porbloque.round(4).to_csv(salida / 'metricas_por_bloque.csv', index=False)

    res = {}
    for k in ['lluvia_real', 'lluvia_final']:
        p = porbloque[(porbloque.h == 15) & porbloque.bloque.isin(ULTIMOS)]
        gana = {s: int((p[p.situacion == s][f'mae_{k}'] < p[p.situacion == s].mae_v2).sum()) for s in ['subida rápida', 'crecida ≥4,5 m']}
        ambas = 0
        for b in ULTIMOS:
            q = p[p.bloque == b].set_index('situacion')
            ambas += int((q.loc['subida rápida', f'mae_{k}'] < q.loc['subida rápida', 'mae_v2']) and
                         (q.loc['crecida ≥4,5 m', f'mae_{k}'] < q.loc['crecida ≥4,5 m', 'mae_v2']))
        otras = total[~((total.h == 15) & total.situacion.isin(['subida rápida', 'crecida ≥4,5 m']))]
        peor = otras[f'dif_mae_{k}_cm'].max()
        res[k] = dict(bloques_que_mejoran_ambas=ambas, peor_otra_cm=round(float(peor), 2),
                      pasa=bool(ambas >= 2 and peor <= 2.0), gana_por_situacion=gana)
    bs = []
    for alcance, m0 in [('todo el backtest', bt.h == 15), ('últimos 3 bloques', (bt.h == 15) & bt.bloque.isin(ULTIMOS))]:
        for sn in ['subida rápida', 'crecida ≥4,5 m', 'todas']:
            for k in ['lluvia_real', 'lluvia_final']:
                d, lo, hi, nt = bootstrap(bt, m0 & sit[sn], k)
                bs.append(dict(alcance=alcance, situacion=sn, modelo=k, dif_mae_cm=round(d, 2), ic95_inf=round(lo, 2), ic95_sup=round(hi, 2), trozos_90d=nt))
    bs = pd.DataFrame(bs); bs.to_csv(salida / 'bootstrap_h15.csv', index=False)
    pd.DataFrame(res).T.to_csv(salida / 'regla.csv')
    print(pd.DataFrame(res).T.to_string())


if __name__ == '__main__':
    main(*sys.argv[1:])
