"""Experimento 2 (fijado el 10/12/2026, ANTES de correrlo).

Hipótesis: la lluvia ayuda a anticipar subidas que todavía no empezaron.
Variables (solo estas 3, sobre el v2):
  - anomalía de lluvia de 15 días en Paraguay oriental aguas arriba de Asunción   (lla_oriental_arriba_15)
  - anomalía de 30 días en los afluentes del sur del Pantanal                     (lla_sur_30)
  - anomalía de 30 días aguas arriba de Porto Murtinho (norte+sur+pantanal, área)  (lla_murtinho_30)
  Mismo atraso simulado que el experimento 1 (backtest_lluvia.py); se evalúa la variante 'real'.
Evaluación: subida rápida medida en la FECHA PROYECTADA (el río sube > 1 m en los 10 días previos a esa fecha).
Plazo principal: 15 días.
Regla: pasa si
  (1) en el bloque 2020–26, el MAE a 15 días en esas subidas baja, y el IC 95% bootstrap (trozos de 90 días de fechas
      de emisión, dentro del bloque) de la diferencia no incluye el cero; y
  (2) en el total del backtest (todas las fechas), en ningún plazo (1, 3, 7, 15, 30) el MAE empeora más de 1 cm.
Interpretación de "en el total" (fijada antes de correr): situación 'todas', backtest completo 1980–2026, cada plazo.

Uso: python experimentos/lluvia/experimento2.py PRELIM_VS_FINAL.csv SALIDA_DIR
"""
import sys
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import HV, PARAMS, construir
from backtest_lluvia import leer_lluvia, variables
from evaluar import bootstrap

COLS = ['lla_oriental_arriba_15', 'lla_sur_30', 'lla_murtinho_30']


def main(prelim_vs_final, salida):
    salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    fin, pre = leer_lluvia(prelim_vs_final, ['oriental_arriba', 'sur', 'murtinho'])
    D = construir()
    XB, XU, fill, Y, ok = D['XB'], D['XU'], D['fill'], D['Y'], D['ok']
    X0 = pd.concat([XB, XU], axis=1)
    LF = variables(XB.index, fin, pre, 'final')[COLS]
    LR = variables(XB.index, fin, pre, 'real')[COLS]
    XF, XR = pd.concat([X0, LF], axis=1), pd.concat([X0, LR], axis=1)
    blocks = [(y, y + 4) for y in range(1980, 2020, 5)] + [(2020, 2026)]
    recs = []
    for a, b in blocks:
        start, end = pd.Timestamp(f'{a}-01-01'), pd.Timestamp(f'{b}-12-31')
        te = ok & (XB.index >= start) & (XB.index <= end)
        for h in HV:
            tr = ok & Y[h].notna() & (XB.index + pd.Timedelta(days=h) < start)
            ts = te & Y[h].notna()
            df = pd.DataFrame({'fecha': XB.index[ts], 'bloque': f'{a}–{b}', 'h': h, 'nivel0': fill[ts].values,
                               'd10': XB.loc[ts, 'd10'].values, 'real': (fill[ts] + Y.loc[ts, h]).values})
            df['v2'] = fill[ts].values + lgb.LGBMRegressor(**PARAMS).fit(X0[tr], Y.loc[tr, h]).predict(X0[ts])
            m1 = lgb.LGBMRegressor(**PARAMS).fit(XF[tr], Y.loc[tr, h])
            df['lluvia_final'] = fill[ts].values + m1.predict(XF[ts])
            df['lluvia_real'] = fill[ts].values + m1.predict(XR[ts])
            recs.append(df)
    bt = pd.concat(recs, ignore_index=True)
    bt['d10_obj'] = bt.real.values - fill.reindex(bt.fecha + pd.to_timedelta(bt.h - 10, unit='D')).values
    bt.to_csv(salida / 'bt_experimento2.csv', index=False)

    sub = bt.d10_obj > 1.0
    filas = []
    for alcance, m in [('2020–2026', bt.bloque == '2020–2026'), ('últimos 3 bloques', bt.bloque.isin(['2010–2014', '2015–2019', '2020–2026'])),
                       ('todo el backtest', bt.h > 0)]:
        for sn, ms in [('subida rápida (fecha proyectada)', sub), ('todas', bt.h > 0)]:
            for h in HV:
                g = bt[m & ms & (bt.h == h)]
                r = dict(alcance=alcance, situacion=sn, h=h, n=len(g))
                for k in ['v2', 'lluvia_final', 'lluvia_real']:
                    e = g[k] - g.real
                    r[f'mae_{k}_cm'] = round(100 * e.abs().mean(), 1); r[f'rmse_{k}_cm'] = round(100 * np.sqrt((e ** 2).mean()), 1)
                    r[f'sesgo_{k}_cm'] = round(100 * e.mean(), 1)
                r['dif_real_cm'] = round(r['mae_lluvia_real_cm'] - r['mae_v2_cm'], 1)
                filas.append(r)
    T = pd.DataFrame(filas); T.to_csv(salida / 'metricas_experimento2.csv', index=False)
    bs = []
    for alcance, m in [('2020–2026', bt.bloque == '2020–2026'), ('todo el backtest', bt.h > 0)]:
        for k in ['lluvia_real', 'lluvia_final']:
            d, lo, hi, nt = bootstrap(bt, m & sub & (bt.h == 15), k)
            bs.append(dict(alcance=alcance, modelo=k, dif_mae_cm=round(d, 2), ic95_inf=round(lo, 2), ic95_sup=round(hi, 2), trozos_90d=nt))
    bs = pd.DataFrame(bs); bs.to_csv(salida / 'bootstrap_experimento2.csv', index=False)
    b = bs[(bs.alcance == '2020–2026') & (bs.modelo == 'lluvia_real')].iloc[0]
    tot = T[(T.alcance == 'todo el backtest') & (T.situacion == 'todas')]
    c1 = bool(b.dif_mae_cm < 0 and b.ic95_sup < 0)
    c2 = bool((tot.dif_real_cm <= 1.0).all())
    pd.DataFrame([dict(cond1_baja_2020_26_con_IC_sin_cero=c1, cond2_total_no_empeora_mas_1cm=c2, pasa=c1 and c2,
                       peor_total_cm=float(tot.dif_real_cm.max()))]).to_csv(salida / 'regla_experimento2.csv', index=False)
    print('condición 1:', c1, '| condición 2:', c2, '| PASA:', c1 and c2)


if __name__ == '__main__':
    main(*sys.argv[1:])
