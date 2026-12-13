"""Evaluación de la Fase 1 a partir de resultados_bt_fase1.csv.
1. Error medio absoluto (MAE) por horizonte y situación, y diferencia contra la línea base con IC 95% por bootstrap de AÑOS
   (se remuestrean años de emisión completos, 2000 veces; los días de un mismo año no son independientes).
2. Sesgo (predicción − real) de la línea base en dos casos: 'ya venía subiendo' (d10 > 1 m al emitir) y 'la subida empieza
   después' (d10 ≤ 1 m al emitir y el río sube > 1 m en los 10 días previos a la fecha proyectada).
3. Rangos: cobertura y ancho de 5–95 (debería cubrir 90%) y 10–90 (80%), en fechas de prueba desde 1990, con tres métodos:
   actual      cuantiles de los errores de la línea base en subida rápida (d10 > 1 m), aplicados en cualquier situación
   regimen     cuantiles de los errores en la misma situación al emitir (subida d10 > 0,5 m, bajada d10 < −0,5 m, resto)
   lgbm        cuantiles de LightGBM (q05/q95 y q10/q90; si se cruzan, se ordenan)
   Los dos primeros se calibran SOLO con errores de bloques anteriores al de prueba (como si se hubiera hecho en su momento).
Situaciones (las mismas de la página y de emitir_v2): subida rápida d10 > 1 m; crecida o subida (nivel ≥ 4,5 m o d10 > 0,5 m);
bajada d10 < −0,5 m; subida sostenida = subió todos los 7 días previos.
Uso: python experimentos/fase1/evaluar_fase1.py resultados_bt_fase1.csv SALIDA_DIR
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

MOD = ['persistencia', 'v2', 'base', 'acel', 'corrientes', 'q50']


def bloque(f):
    y = f.year; return 2020 if y >= 2020 else 1980 + 5 * ((y - 1980) // 5)


def boot_dif(s, a, b, n=2000):
    e = pd.DataFrame({'y': s.fecha.dt.year, 'd': (s[a] - s.real).abs() - (s[b] - s.real).abs()})
    g = e.groupby('y').d.agg(['sum', 'count']); ys = g.index.values; rng = np.random.default_rng(0)
    k = rng.integers(0, len(ys), size=(n, len(ys))); S, C = g['sum'].values[k].sum(1), g['count'].values[k].sum(1)
    return np.percentile(S / C, [2.5, 97.5]) * 100


def main(f, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    B = pd.read_csv(f, parse_dates=['fecha']); B['bloque'] = B.fecha.map(bloque)
    SIT = {'todas': B.h > 0, 'subida rápida (d10>1)': B.d10 > 1, 'subida sostenida (7 días)': B.sube7,
           'crecida o subida': (B.nivel0 >= 4.5) | (B.d10 > 0.5), 'bajada (d10<-0,5)': B.d10 < -0.5}
    # 1. MAE
    R = []
    for sn, m in SIT.items():
        for h, s in B[m].groupby('h'):
            r = dict(situacion=sn, h=h, n=len(s), anios=s.fecha.dt.year.nunique())
            for k in MOD: r[k] = round((s[k] - s.real).abs().mean() * 100, 1)
            for k in ['v2', 'acel', 'corrientes']:
                lo, hi = boot_dif(s, k, 'base'); r[f'{k}_menos_base'] = round(r[k] - r['base'], 1); r[f'{k}_ic95'] = f'[{lo:+.1f}; {hi:+.1f}]'
            R.append(r)
    R = pd.DataFrame(R); R.to_csv(out / 'mae.csv', index=False)
    print('MAE (cm) — línea base = ANA atrasada; IC por bootstrap de años'); print(R.to_string(index=False))
    # 2. Sesgo
    casoA = B.d10 > 1; casoB = (B.d10 <= 1) & B.sube_despues
    S = []
    for cn, m in [('ya venía subiendo (d10>1 al emitir)', casoA), ('la subida empieza después', casoB)]:
        for h, s in B[m].groupby('h'):
            e = s.base - s.real; S.append(dict(caso=cn, h=h, n=len(s), anios=s.fecha.dt.year.nunique(), sesgo_cm=round(e.mean() * 100, 1), mae_cm=round(e.abs().mean() * 100, 1),
                                                sesgo_v2_cm=round((s.v2 - s.real).mean() * 100, 1), sesgo_q50_cm=round((s.q50 - s.real).mean() * 100, 1)))
    S = pd.DataFrame(S); S.to_csv(out / 'sesgo.csv', index=False); print('\nSesgo de la línea base (predicción − real, cm)'); print(S.to_string(index=False))
    # 3. Rangos
    B['err'] = B.real - B.base
    B['reg'] = np.where(B.d10 > 0.5, 'subida', np.where(B.d10 < -0.5, 'bajada', 'estable'))
    Q = []
    for (bl, h), s in B[B.fecha >= '1990-01-01'].groupby(['bloque', 'h']):
        prev = B[(B.bloque < bl) & (B.h == h)]
        ql = {p: prev[prev.d10 > 1].err.quantile(p) for p in [.05, .1, .9, .95]}
        qr = {g: {p: prev[prev.reg == g].err.quantile(p) for p in [.05, .1, .9, .95]} for g in ['subida', 'bajada', 'estable']}
        lg = np.sort(s[['q05', 'q10', 'q90', 'q95']].values, axis=1)
        for i, (_, r) in enumerate(s.iterrows()):
            Q.append(dict(h=h, reg=r.reg, real=r.real,
                          actual_05=r.base + ql[.05], actual_95=r.base + ql[.95], actual_10=r.base + ql[.1], actual_90=r.base + ql[.9],
                          regimen_05=r.base + qr[r.reg][.05], regimen_95=r.base + qr[r.reg][.95], regimen_10=r.base + qr[r.reg][.1], regimen_90=r.base + qr[r.reg][.9],
                          lgbm_05=lg[i, 0], lgbm_10=lg[i, 1], lgbm_90=lg[i, 2], lgbm_95=lg[i, 3]))
    Q = pd.DataFrame(Q); C = []
    for (h, g), s in list(Q.groupby(['h', 'reg'])) + [((h, 'todas'), s) for h, s in Q.groupby('h')]:
        r = dict(h=h, situacion=g, n=len(s))
        for mt in ['actual', 'regimen', 'lgbm']:
            for lo, hi, nm in [('05', '95', '90'), ('10', '90', '80')]:
                r[f'{mt}_cob{nm}'] = round(100 * ((s.real >= s[f'{mt}_{lo}']) & (s.real <= s[f'{mt}_{hi}'])).mean())
                r[f'{mt}_ancho{nm}_cm'] = round((s[f'{mt}_{hi}'] - s[f'{mt}_{lo}']).mean() * 100)
        C.append(r)
    C = pd.DataFrame(C).sort_values(['situacion', 'h']); C.to_csv(out / 'cobertura.csv', index=False)
    print('\nCobertura (% de fechas dentro del rango) y ancho medio (cm), pruebas desde 1990'); print(C.to_string(index=False))


if __name__ == '__main__':
    main(*sys.argv[1:])
