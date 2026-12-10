# ev.py — detecta las crecidas en Asunción: cruce hacia arriba de 4,5 m después de al menos 60 días por debajo.
# Una crecida termina cuando el río pasa 60 días seguidos debajo de 4,5 m; si no terminó, llega hasta el último dato.
# Salida: data/processed/eventos.csv
import numpy as np
import pandas as pd

from pipeline.rutas import ASU, PROC

TH = 4.5


def main():
    d = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha')['nivel_m']
    d = d.asfreq('D').interpolate(limit=10)
    ev = []; idx = d.index; vals = d.values
    below_run = 999
    start = None
    for k, (t, v) in enumerate(zip(idx, vals)):
        if np.isnan(v): continue
        if v >= TH:
            # k >= 60: hacen falta 60 días de historia antes del cruce. Sin esto, el 1/1/1904 (primer dato, 5,16 m)
            # contaba como crecida y d.iloc[s-60] con s < 60 leía el final de la serie (índice negativo).
            if start is None and below_run >= 60 and k >= 60: start = k
            below_run = 0
        else:
            below_run += 1
            if start is not None and below_run >= 60:
                ev.append((start, k - 60)); start = None
    if start is not None: ev.append((start, len(vals) - 1))
    rows = []
    for s, e in ev:
        seg = d.iloc[s:e + 1]; pk = seg.idxmax()
        r10 = d.iloc[s] - d.iloc[s - 10]
        rows.append(dict(cruce=idx[s].date(), mes=idx[s].month, pico=seg.max(), fecha_pico=pk.date(), dias_a_pico=(pk - idx[s]).days,
                         dur=(e - s + 1), sube10=round(r10, 2), nivel_m60=round(d.iloc[s - 60], 2)))
    E = pd.DataFrame(rows)
    E.to_csv(PROC / 'eventos.csv', index=False)
    print(f'ev: {len(E)} crecidas, la última cruzó el {E.cruce.iloc[-1]}')
    return E


if __name__ == '__main__':
    main()
