"""Pico de temporada (dic–jul) con estaciones de aguas arriba: ¿mejora la probabilidad de superar 6 y 7 m en Asunción?

Repetición documentada de una prueba que se había corrido fuera del repo (13/12/2026). Mismo modelo base que
experimentos/lluvia/pico_temporada.py (logística El Niño + nivel de Asunción al 9/12; temporada = 1/12 a 31/7; se deja afuera
una temporada a la vez; bootstrap de temporadas para el IC de la diferencia de Brier).
Agregado, de a una por vez: nivel de la estación al 9/12 = último dato entre el 5/12 y el 8/12 (la ANA llega con 1 día de
atraso). Estaciones con historia larga y sin cambio de escala detectado (experimentos/cuenca_escalas): Ladário (Pantanal),
Cáceres (cabecera norte), Miranda (afluentes del sur), Porto Murtinho. Bahía Negra y Fuerte Olimpo quedan afuera (cambio de
escala); Concepción no tiene 1982–2009.
Cada comparación usa solo las temporadas con dato de esa estación, y la base se recalcula sobre esas mismas temporadas.
No se fija una regla de "pasa / no pasa": con 6–20 temporadas sobre el umbral, se informa la diferencia y su IC.
Uso: python experimentos/pico_estaciones/pico_estaciones.py SALIDA_DIR   (desde la raíz, con PYTHONPATH=scripts)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from pipeline.enso import is_nino
from pipeline.rutas import ASU, estacion

EST = {'ladario': '66825000', 'caceres': '66070004', 'miranda': '66910000', 'pmurtinho': '67100000'}


def temporadas():
    s = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
    filas = []
    for y in range(1904, 2026):
        pico = s[f'{y}-12-01':f'{y + 1}-07-31']; n9 = s[f'{y}-12-05':f'{y}-12-09']
        if len(pico) < 200 or n9.empty: continue
        filas.append(dict(anio=y, nino=int(is_nino(pd.Timestamp(f'{y}-12-01'))), nivel_9dic=n9.iloc[-1], pico=pico.max()))
    T = pd.DataFrame(filas).set_index('anio')
    for nm, c in EST.items():
        e = pd.read_csv(estacion(c), parse_dates=['fecha']).groupby('fecha').nivel_cm.mean() / 100
        T[nm] = [e[f'{y}-12-05':f'{y}-12-08'].iloc[-1] if not e[f'{y}-12-05':f'{y}-12-08'].empty else np.nan for y in T.index]
    return T


def loo(T, umbral, cols):
    y = (T.pico > umbral).astype(int).values; p = np.zeros(len(T))
    for i in range(len(T)):
        tr = np.arange(len(T)) != i
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0)).fit(T[cols].values[tr], y[tr])
        p[i] = m.predict_proba(T[cols].values[i:i + 1])[0, 1]
    return y, p


def boot(y, pa, pb, n=2000):
    idx = np.random.default_rng(0).integers(0, len(y), size=(n, len(y)))
    d = ((pa[idx] - y[idx]) ** 2).mean(1) - ((pb[idx] - y[idx]) ** 2).mean(1)
    return np.percentile(d, [2.5, 97.5])


def main(salida):
    salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    T = temporadas(); filas = []
    base = ['nino', 'nivel_9dic']
    for nm in EST:
        t = T.dropna(subset=[nm])
        for u in [6.0, 7.0]:
            y, pb = loo(t, u, base); _, pe = loo(t, u, base + [nm])
            bb, be = np.mean((pb - y) ** 2), np.mean((pe - y) ** 2); lo, hi = boot(y, pe, pb)
            filas.append(dict(estacion=nm, temporadas=len(t), desde=int(t.index.min()), umbral_m=u, superaron=int(y.sum()),
                              brier_base=round(bb, 4), brier_con_estacion=round(be, 4), mejora_pct=round(100 * (1 - be / bb), 1),
                              ic95_dif_estacion_menos_base=f'[{lo:+.4f}; {hi:+.4f}]'))
    R = pd.DataFrame(filas); R.to_csv(salida / 'pico_estaciones.csv', index=False); T.round(2).to_csv(salida / 'pico_estaciones_datos.csv')
    print(R.to_string(index=False))


if __name__ == '__main__':
    main(sys.argv[1])
