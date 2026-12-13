"""Calibración de los rangos en subidas, con una regla fijada ANTES de correrla (13/12/2026).

Línea central: mediana de LightGBM (q50) del backtest de la Fase 1 (resultados_bt_fase1.csv). Error e = real − q50.
Situación al emitir: subida d10 > 0,5 m; bajada d10 < −0,5 m; estable, el resto (las mismas de emitir_v2).
Rangos nominales: amplio 5–95 (90%) y central 20–80 (60%), como los de la página.

Regla para un bloque de prueba k y un plazo h:
  - estable y bajada: cuantiles nominales (5/20/80/95%) de los errores de la misma situación en los bloques anteriores a k.
  - subida: se elige el nivel de cola τ entre {5; 4; 3; 2,5; 2; 1,5; 1; 0,5}% (rango amplio, meta 90%) y entre
    {20; 18; 16; 14; 12; 10; 8}% (rango central, meta 60%). Para cada τ se mide, solo con bloques anteriores a k, la cobertura
    que habría tenido "en su momento": cada bloque j < k (desde el segundo) evaluado con cuantiles τ de los bloques < j. Se elige
    el τ más grande (el rango más angosto) cuya cobertura conjunta en esos bloques llegue a la meta; si ninguno llega, el más chico.
    Después se aplica ese τ con los errores de subida de todos los bloques < k. El bloque k no interviene en la elección.
Primer bloque evaluado: 1990–94 (necesita dos bloques previos). Se informa cobertura y ancho por bloque, contra los cuantiles
nominales sin calibrar.
Uso: python experimentos/fase1/calibrar_subidas.py resultados_bt_fase1.csv SALIDA_DIR [COLUMNA_CENTRAL]
(COLUMNA_CENTRAL = q50 por defecto; con v2 se calibra alrededor de la línea del modelo publicado, misma regla)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

TAU_AMPLIO = [.05, .04, .03, .025, .02, .015, .01, .005]
TAU_CENTRAL = [.20, .18, .16, .14, .12, .10, .08]


def bloque(f):
    y = f.year; return 2020 if y >= 2020 else 1980 + 5 * ((y - 1980) // 5)


def cob(e, prev, tau):
    lo, hi = prev.quantile(tau), prev.quantile(1 - tau); return ((e >= lo) & (e <= hi)), hi - lo


def elegir(S, k, taus, meta):
    """S: errores de subida de un plazo, con columna bl. Elige τ con bloques < k."""
    bls = sorted(b for b in S.bl.unique() if b < k)
    for tau in taus:
        dentro = []
        for j in bls[1:]:
            c, _ = cob(S[S.bl == j].e, S[S.bl < j].e, tau); dentro.append(c)
        if dentro and pd.concat(dentro).mean() >= meta: return tau
    return taus[-1]


def main(f, out, col='q50'):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    B = pd.read_csv(f, parse_dates=['fecha'], usecols=['fecha', 'h', 'd10', 'real', col])
    B['bl'] = B.fecha.map(bloque); B['e'] = B.real - B[col]
    B['reg'] = np.where(B.d10 > 0.5, 'subida', np.where(B.d10 < -0.5, 'bajada', 'estable'))
    R = []
    for h, Bh in B.groupby('h'):
        for reg, S in Bh.groupby('reg'):
            for k in sorted(b for b in S.bl.unique() if b >= 1990):
                te, prev = S[S.bl == k].e, S[S.bl < k].e
                r = dict(h=h, situacion=reg, bloque=f'{k}–{k + 4 if k < 2020 else 2026}', n=len(te))
                for nm, taus, nom, meta in [('amplio', TAU_AMPLIO, .05, .90), ('central', TAU_CENTRAL, .20, .60)]:
                    c0, w0 = cob(te, prev, nom)
                    tau = elegir(S, k, taus, meta) if reg == 'subida' else nom
                    c1, w1 = cob(te, prev, tau)
                    r.update({f'{nm}_nominal_cob': round(100 * c0.mean()), f'{nm}_nominal_ancho_cm': round(100 * w0),
                              f'{nm}_tau_pct': round(100 * tau, 1), f'{nm}_calibrado_cob': round(100 * c1.mean()), f'{nm}_calibrado_ancho_cm': round(100 * w1)})
                R.append(r)
    R = pd.DataFrame(R); R.to_csv(out / ('calibracion_subidas.csv' if col == 'q50' else f'calibracion_subidas_{col}.csv'), index=False)
    S = R[R.situacion == 'subida']
    print('SUBIDAS: cobertura por bloque (rango amplio, meta 90%; central, meta 60%)')
    print(S[['h', 'bloque', 'n', 'amplio_tau_pct', 'amplio_nominal_cob', 'amplio_calibrado_cob', 'amplio_nominal_ancho_cm', 'amplio_calibrado_ancho_cm',
             'central_tau_pct', 'central_nominal_cob', 'central_calibrado_cob']].to_string(index=False))
    T = []
    for (h, reg), g in R.groupby(['h', 'situacion']):
        w = g.n / g.n.sum()
        T.append(dict(h=h, situacion=reg, n=g.n.sum(), amplio_nominal=round((g.amplio_nominal_cob * w).sum()), amplio_calibrado=round((g.amplio_calibrado_cob * w).sum()),
                      ancho_amplio_cal_cm=round((g.amplio_calibrado_ancho_cm * w).sum()), central_nominal=round((g.central_nominal_cob * w).sum()), central_calibrado=round((g.central_calibrado_cob * w).sum())))
    T = pd.DataFrame(T); T.to_csv(out / ('calibracion_resumen.csv' if col == 'q50' else f'calibracion_resumen_{col}.csv'), index=False)
    print('\nTotal 1990–2026 (ponderado por fechas)'); print(T.to_string(index=False))


if __name__ == '__main__':
    main(*sys.argv[1:])
