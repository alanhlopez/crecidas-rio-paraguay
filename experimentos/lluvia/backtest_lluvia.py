"""Backtest v2 vs v2 + lluvia (CHIRPS v2.0 por zona), mismas fechas, mismos bloques de 5 años que modelo.proy_corto_v2.

Variables de lluvia (6 zonas; 'oriental_abajo' se calcula pero NO entra): acumulados de 7, 15, 30, 60 y 90 días y su
anomalía contra la media 1991–2020 de esa época del año (misma ventana, suavizada ±15 días).

Disponibilidad (sin usar lluvia que todavía no existía):
- La preliminar de un bloque de 5 días (días 1–5, 6–10, 11–15, 16–20, 21–25, 26–fin) se publica 2 días después del fin del bloque.
  En la fecha t, la ventana termina en E(t) = último fin de bloque con E + 2 ≤ t (2 a 7 días de atraso).
- La final de un mes se publica ~ el 21 del mes siguiente (README de CHIRPS: "third week of the following month").
- Entrenamiento: versión final con la ventana que termina en E(t) (es lo que hay hoy en el archivo para fechas viejas).
- Proyección, dos variantes:
    'final': final con la ventana terminando en E(t) (optimista: ignora el error de la preliminar).
    'real' : desde 2015 (hay preliminares archivadas), cada día de la ventana es final si ya estaba publicada en t y
             preliminar si no. Antes de 2015 es igual a 'final'.

Uso: python experimentos/lluvia/backtest_lluvia.py PRELIM_VS_FINAL.csv SALIDA_DIR
"""
import json, sys
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import HV, PARAMS, construir
from pipeline.rutas import RAW

ZONAS = ['norte', 'sur', 'pantanal', 'chaco', 'oriental_arriba', 'parana']
VENT = [7, 15, 30, 60, 90]
ARRIBA = ['norte', 'sur', 'pantanal']
LLUVIA = RAW / 'lluvia'


def leer_lluvia(prelim_vs_final, zonas=ZONAS):
    """Final y preliminar por zona. 'murtinho' = norte + sur + pantanal ponderado por área (aguas arriba de Porto Murtinho)."""
    fin, pre = {}, {}
    pvf = pd.read_csv(prelim_vs_final, header=[0, 1], index_col=0, parse_dates=True)
    simples = [z for z in zonas if z != 'murtinho'] + (['norte', 'sur', 'pantanal'] if 'murtinho' in zonas else [])
    for z in dict.fromkeys(simples):
        s = pd.read_csv(LLUVIA / f'{z}.csv', parse_dates=['fecha'], index_col='fecha')
        fin[z] = s.mm[s.version == 'final']
        pre[z] = pd.concat([pvf['prelim'][z], s.mm[s.version == 'prelim']]).sort_index()
        pre[z] = pre[z][~pre[z].index.duplicated()]
    fin, pre = pd.DataFrame(fin), pd.DataFrame(pre)
    if 'murtinho' in zonas:
        geo = json.load(open(LLUVIA / 'zonas.geojson'))
        area = {f['properties']['zona']: f['properties']['area_km2'] for f in geo['features']}
        w = np.array([area[z] for z in ARRIBA]); w = w / w.sum()
        fin['murtinho'] = fin[ARRIBA].values @ w
        pre['murtinho'] = pre[ARRIBA].values @ w
    return fin[list(zonas)], pre[list(zonas)]


def fin_bloque_disponible(t):
    """E(t): último día de bloque de 5 días cuya preliminar ya estaba publicada en t (fin + 2 días ≤ t)."""
    d = t - pd.Timedelta(days=2)
    ult = d.days_in_month
    fines = np.array([5, 10, 15, 20, 25])
    dia = d.day
    if dia == ult:
        return d
    prev = fines[fines <= dia]
    if len(prev):
        return d.replace(day=int(prev.max()))
    return d.replace(day=1) - pd.Timedelta(days=1)  # fin del mes anterior


def ultimo_final(t):
    """F(t): último día con versión final publicada en t (la del mes M sale el 21 de M+1)."""
    m = t.to_period('M') - (1 if t.day >= 21 else 2)
    return m.to_timestamp(how='end').normalize()


def variables(idx, fin, pre, modo):
    """Matriz de variables de lluvia para las fechas de emisión idx. modo 'final' o 'real'."""
    dias = pd.date_range(fin.index.min(), max(fin.index.max(), pre.index.max()))
    F = fin.reindex(dias)
    P = pre.reindex(dias)
    if modo == 'final':
        P = F.copy()
    P = P.fillna(F)  # sin preliminar archivada (antes de 2015): se usa la final
    zonas = list(fin.columns)
    cf = np.vstack([np.zeros(len(zonas)), np.nancumsum(F.values, axis=0)])  # cf[i] = suma de los primeros i días
    cp = np.vstack([np.zeros(len(zonas)), np.nancumsum(P.values, axis=0)])
    pos = {d: i for i, d in enumerate(dias)}
    t0 = dias[0]
    E = np.array([pos.get(fin_bloque_disponible(t), -1) for t in idx])
    Fi = np.array([pos.get(ultimo_final(t), -1 if ultimo_final(t) < t0 else len(dias) - 1) for t in idx])
    if modo == 'final':
        Fi = np.maximum(Fi, E)  # todo final
    # sin final publicada todavía (fines de la serie): ultimo_final puede caer después del último dato final
    Fi = np.minimum(Fi, pos[fin.index.max()])
    clim = climatologia(fin)
    doyE = np.array([dias[e].dayofyear if e >= 0 else 1 for e in E])
    cols = {}
    for k in VENT:
        ini = E - k + 1  # índice del primer día de la ventana
        ultimo = fin.index.max() if modo == 'final' else max(fin.index.max(), pre.index.max())
        valido = (ini >= 0) & (E >= 0) & (E <= pos[ultimo])
        corte = np.clip(np.minimum(Fi, E), ini - 1, None)  # último día que va con la final
        a = np.where(valido[:, None],
                     (cf[np.clip(corte + 1, 0, None)] - cf[np.clip(ini, 0, None)]) +
                     (cp[np.clip(E + 1, 0, None)] - cp[np.clip(corte + 1, 0, None)]), np.nan)
        for j, z in enumerate(zonas):
            cols[f'll_{z}_{k}'] = a[:, j]
            cols[f'lla_{z}_{k}'] = a[:, j] - clim[(z, k)].reindex(doyE).values
    return pd.DataFrame(cols, index=idx)


def climatologia(fin):
    """Media 1991–2020 del acumulado de k días que termina en cada día del año (suavizada ±15 días)."""
    out = {}
    for z in fin.columns:
        s = fin[z]
        for k in VENT:
            a = s.rolling(k).sum()['1991':'2020']
            c = a.groupby(a.index.dayofyear).mean().reindex(range(1, 367)).interpolate()
            c = pd.concat([c.iloc[-15:], c, c.iloc[:15]]).rolling(31, center=True).mean().iloc[15:-15]
            c.index = range(1, 367)
            out[(z, k)] = c
    return out


def main(prelim_vs_final, salida):
    salida = Path(salida); salida.mkdir(parents=True, exist_ok=True)
    fin, pre = leer_lluvia(prelim_vs_final)
    D = construir()
    XB, XU, fill, Y, ok, obs = D['XB'], D['XU'], D['fill'], D['Y'], D['ok'], D['obs']
    X0 = pd.concat([XB, XU], axis=1)
    LF = variables(XB.index, fin, pre, 'final')
    LR = variables(XB.index, fin, pre, 'real')
    LF.to_parquet(salida / 'variables_lluvia_final.parquet'); LR.to_parquet(salida / 'variables_lluvia_real.parquet')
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
            m0 = lgb.LGBMRegressor(**PARAMS).fit(X0[tr], Y.loc[tr, h])
            df['v2'] = fill[ts].values + m0.predict(X0[ts])
            m1 = lgb.LGBMRegressor(**PARAMS).fit(XF[tr], Y.loc[tr, h])
            df['lluvia_final'] = fill[ts].values + m1.predict(XF[ts])
            df['lluvia_real'] = fill[ts].values + m1.predict(XR[ts])
            recs.append(df)
            print(f'{a}–{b} h={h}: {ts.sum()} fechas', flush=True)
    bt = pd.concat(recs, ignore_index=True)
    # situación medida en la fecha proyectada (información extra)
    f10 = fill.reindex(bt.fecha + pd.to_timedelta(bt.h - 10, unit='D')).values
    bt['d10_obj'] = bt.real.values - f10
    bt.to_csv(salida / 'bt_lluvia.csv', index=False)
    print('escrito', salida / 'bt_lluvia.csv')


if __name__ == '__main__':
    main(*sys.argv[1:])
