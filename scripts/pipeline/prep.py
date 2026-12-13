# prep.py — a partir de eventos.csv arma las tablas de la página:
#   trayectorias.csv  nivel diario de 15 crecidas destacadas, de 30 días antes a 460 días después del cruce de 4,5 m (+ el_nino)
#   crecidas.csv      todas las crecidas (+ estado: 'terminada' / 'en curso', + el_nino)
#   anual.csv         máximo y mínimo de cada año calendario
#   delta_diario.csv  cambio diario del nivel (cm) de la crecida en curso y de las comparables (DELTA_COMP), de 30 días antes
#                     del cruce hasta hoy (la actual) o hasta el día DELTA_HASTA (las otras). SIN interpolar: delta_cm solo si hay
#                     dato real del día y del anterior; media7_cm solo si están los 7 deltas de la semana que termina ese día.
# el_nino: 'sí' si el cruce o el pico caen en una temporada (ago–jul) con El Niño según enso.py (mismo criterio que bands.py).
import numpy as np
import pandas as pd

from pipeline.enso import is_nino
from pipeline.rutas import ASU, PROC

# Crecidas destacadas: fecha de cruce -> etiqueta. La crecida en curso se agrega sola con la etiqueta '<año> (actual)'.
LAB = {'1904-10-24': '1905', '1911-11-21': '1911-12', '1919-05-15': '1919', '1931-04-17': '1931', '1971-01-15': '1971',
       '1979-04-22': '1979', '1982-03-28': '1982-83', '1988-05-04': '1988', '1992-03-31': '1992', '1997-06-05': '1997-98',
       '2014-05-06': '2014', '2015-11-28': '2015-16', '2019-03-24': '2019', '2023-03-14': '2023'}
# "Comparar con" del gráfico ¿Cuánto sube por día? (las mismas de RP.GRANDES en web/core.js)
DELTA_COMP = ['1904-10-24', '1911-11-21', '1919-05-15', '1982-03-28', '1988-05-04', '1992-03-31', '2015-11-28', '2019-03-24']
DELTA_HASTA = 90


def deltas(raw, lab):
    """Cambio diario sin interpolar: NaN si falta el día o el anterior; media de 7 días solo con los 7 deltas presentes."""
    s = raw.asfreq('D')
    dl = (s - s.shift(1)) * 100
    m7 = dl.rolling(7, min_periods=7).mean()
    rows = []
    for c in lab:
        t = pd.Timestamp(c); actual = lab[c].endswith('(actual)')
        if not actual and c not in DELTA_COMP: continue
        fin = s.index.max() if actual else t + pd.Timedelta(days=DELTA_HASTA)
        for ts in pd.date_range(t - pd.Timedelta(days=30), fin):
            v, dv, mv = s.get(ts), dl.get(ts), m7.get(ts)
            rows.append(dict(crecida=lab[c], cruce=c, dia=(ts - t).days, fecha=ts.strftime('%Y-%m-%d'),
                             nivel_m=None if pd.isna(v) else round(v, 2), delta_cm=None if pd.isna(dv) else int(round(dv)),
                             media7_cm=None if pd.isna(mv) else round(mv, 1)))
    return pd.DataFrame(rows)


def main():
    raw = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha')['nivel_m']
    d = raw.asfreq('D').interpolate(limit=10)
    E = pd.read_csv(PROC / 'eventos.csv', parse_dates=['cruce', 'fecha_pico'])
    ultimo = d.dropna().index.max()
    # una crecida sigue abierta si su último día (cruce + duración - 1) es el último dato: ev.py todavía no la cerró
    fin = E.cruce + pd.to_timedelta(E.dur - 1, unit='D')
    estado = np.where(fin >= ultimo, 'en curso', 'terminada')
    el_nino = ['sí' if (is_nino(c) or is_nino(p)) else 'no' for c, p in zip(E.cruce, E.fecha_pico)]

    lab = dict(LAB)
    for c, st in zip(E.cruce, estado):
        if st == 'en curso': lab[c.strftime('%Y-%m-%d')] = f'{c.year} (actual)'
    nino_por_cruce = dict(zip(E.cruce.dt.strftime('%Y-%m-%d'), el_nino))
    faltan = [c for c in lab if c not in nino_por_cruce]
    if faltan: raise ValueError(f'prep: crecidas destacadas que ya no aparecen en eventos.csv: {faltan}')

    rows = []
    for c, l in lab.items():
        t = pd.Timestamp(c)
        seg = d[t - pd.Timedelta(days=30):t + pd.Timedelta(days=460)]
        for ts, v in seg.items():
            if np.isnan(v): continue
            rows.append(dict(crecida=l, dia=(ts - t).days, fecha=ts.strftime('%Y-%m-%d'), nivel_m=round(v, 2), el_nino=nino_por_cruce[c]))
    T = pd.DataFrame(rows); T.to_csv(PROC / 'trayectorias.csv', index=False)
    D = deltas(raw, lab); D.to_csv(PROC / 'delta_diario.csv', index=False)

    E2 = pd.DataFrame({'fecha_cruce_4_5m': E.cruce.dt.strftime('%Y-%m-%d'), 'pico_m': E.pico, 'fecha_pico': E.fecha_pico.dt.strftime('%Y-%m-%d'),
                       'dias_hasta_pico': E.dias_a_pico, 'dias_sobre_4_5m': E.dur, 'subida_10_dias_m': E.sube10,
                       'nivel_60_dias_antes_m': E.nivel_m60, 'estado': estado, 'el_nino': el_nino})
    E2.to_csv(PROC / 'crecidas.csv', index=False)

    A = raw.groupby(raw.index.year).agg(maximo_m='max', minimo_m='min', dias='count').reset_index().rename(columns={'fecha': 'anio'})
    A.to_csv(PROC / 'anual.csv', index=False)
    print(f'prep: {len(T)} filas de trayectorias, {len(E2)} crecidas ({(estado == "en curso").sum()} en curso), {len(A)} años')


if __name__ == '__main__':
    main()
