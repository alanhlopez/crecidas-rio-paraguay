"""Pico de temporada (dic–jul): ¿la lluvia de oct–nov mejora la probabilidad de superar 6 y 7 m en Asunción?

El modelo original (logística El Niño + nivel de Asunción al 9/12, que le ganó ~9% de Brier a la frecuencia histórica con
El Niño) NO está en el repo: esto es una reimplementación según su descripción. Decisiones tomadas acá:
- Temporada AAAA-(AAAA+1): pico = máximo diario de Asunción del 1/12 al 31/7. El Niño: pipeline.enso (año que empieza en ago).
- Nivel al 9/12: último dato del 5/12 al 9/12.
- Logística: sklearn LogisticRegression (C=1, L2) con variables estandarizadas dentro de cada entrenamiento.
- Referencia "frecuencia histórica con El Niño": proporción de temporadas que superaron el umbral entre las de entrenamiento
  con la misma condición de El Niño.
- Validación: se deja afuera una temporada a la vez. Bootstrap: remuestreo de temporadas (2000 veces) de la diferencia de Brier.
- Lluvia: anomalía oct–nov (mm, contra la media 1991–2020) al 9/12. Ese día octubre ya tiene versión final (sale ~21/11) y
  noviembre solo preliminar: desde 2015 se usa la preliminar archivada para noviembre; antes, la final (optimista).
  (a) cabecera norte; (b) aguas arriba de Porto Murtinho = norte + sur + pantanal, ponderado por área.

Uso: python experimentos/lluvia/pico_temporada.py PRELIM_VS_FINAL.csv SALIDA_DIR
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from pipeline.enso import is_nino
from pipeline.rutas import ASU, RAW

ARRIBA = ['norte', 'sur', 'pantanal']


def temporadas():
    s = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
    filas = []
    for y in range(1904, 2026):
        pico = s[f'{y}-12-01':f'{y + 1}-07-31']
        n9 = s[f'{y}-12-05':f'{y}-12-09']
        if len(pico) < 200 or n9.empty:
            continue
        filas.append(dict(anio=y, temporada=f'{y}-{str(y + 1)[2:]}', nino=int(is_nino(pd.Timestamp(f'{y}-12-01'))),
                          nivel_9dic=n9.iloc[-1], pico=pico.max()))
    return pd.DataFrame(filas).set_index('anio')


def lluvia_octnov(prelim_vs_final):
    pvf = pd.read_csv(prelim_vs_final, header=[0, 1], index_col=0, parse_dates=True)
    zonas = json.load(open(RAW / 'lluvia' / 'zonas.geojson'))
    area = {f['properties']['zona']: f['properties']['area_km2'] for f in zonas['features']}
    fin = pd.DataFrame({z: pd.read_csv(RAW / 'lluvia' / f'{z}.csv', parse_dates=['fecha'], index_col='fecha').mm for z in ARRIBA})
    pre = pvf['prelim'][ARRIBA]
    w = np.array([area[z] for z in ARRIBA]); w = w / w.sum()
    fin['arriba'] = fin[ARRIBA].values @ w
    pre = pre.assign(arriba=pre[ARRIBA].values @ w)
    filas = {}
    for y in range(1981, 2026):
        oc = fin.loc[f'{y}-10-01':f'{y}-10-31']
        nv = pre.loc[f'{y}-11-01':f'{y}-11-30'] if y >= 2015 else fin.loc[f'{y}-11-01':f'{y}-11-30']
        nf = fin.loc[f'{y}-11-01':f'{y}-11-30']
        filas[y] = {'norte': oc.norte.sum() + nv.norte.sum(), 'arriba': oc.arriba.sum() + nv.arriba.sum(),
                    'norte_final': oc.norte.sum() + nf.norte.sum(), 'arriba_final': oc.arriba.sum() + nf.arriba.sum()}
    L = pd.DataFrame(filas).T
    clim = L.loc[1991:2020, ['norte_final', 'arriba_final']].mean()
    return pd.DataFrame({'anom_norte': L.norte - clim.norte_final, 'anom_arriba': L.arriba - clim.arriba_final})


def loo(T, umbral, cols):
    """Probabilidades dejando afuera una temporada a la vez."""
    y = (T.pico > umbral).astype(int).values
    p_log, p_frec = np.zeros(len(T)), np.zeros(len(T))
    for i in range(len(T)):
        tr = np.arange(len(T)) != i
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0)).fit(T[cols].values[tr], y[tr])
        p_log[i] = m.predict_proba(T[cols].values[i:i + 1])[0, 1]
        mismo = tr & (T.nino.values == T.nino.values[i])
        p_frec[i] = y[mismo].mean()
    return y, p_log, p_frec


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def boot(y, pa, pb, n=2000, semilla=0):
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(y), size=(n, len(y)))
    d = ((pa[idx] - y[idx]) ** 2).mean(1) - ((pb[idx] - y[idx]) ** 2).mean(1)
    return np.percentile(d, [2.5, 97.5])


def main(prelim_vs_final, salida):
    salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    T = temporadas()
    L = lluvia_octnov(prelim_vs_final)
    filas = []
    base = ['nino', 'nivel_9dic']
    for desde, alcance in [(1904, '1904–2025 (todas)'), (1981, '1981–2025')]:
        t = T.loc[desde:]
        if desde == 1981:
            t = t.join(L)
        for u in [6.0, 7.0]:
            y, pb, pf = loo(t, u, base)
            r = dict(alcance=alcance, umbral_m=u, temporadas=len(t), superaron=int(y.sum()),
                     brier_frec_nino=round(brier(pf, y), 4), brier_base=round(brier(pb, y), 4),
                     mejora_base_vs_frec_pct=round(100 * (1 - brier(pb, y) / brier(pf, y)), 1))
            lo, hi = boot(y, pb, pf); r['ic95_dif_base_menos_frec'] = f'[{lo:+.4f}; {hi:+.4f}]'
            if desde == 1981:
                for nm, c in [('a_norte', 'anom_norte'), ('b_arriba', 'anom_arriba')]:
                    _, pl, _ = loo(t, u, base + [c])
                    r[f'brier_{nm}'] = round(brier(pl, y), 4)
                    r[f'mejora_{nm}_vs_base_pct'] = round(100 * (1 - brier(pl, y) / brier(pb, y)), 1)
                    lo, hi = boot(y, pl, pb); r[f'ic95_dif_{nm}_menos_base'] = f'[{lo:+.4f}; {hi:+.4f}]'
            filas.append(r)
    R = pd.DataFrame(filas)
    R.to_csv(salida / 'pico_temporada.csv', index=False)
    T.loc[1981:].join(L).round(2).to_csv(salida / 'pico_temporada_datos.csv')
    print(R.T.to_string())


if __name__ == '__main__':
    main(*sys.argv[1:])
