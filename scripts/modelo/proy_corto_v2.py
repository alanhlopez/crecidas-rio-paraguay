# proy_corto_v2.py — proyección 1–30 días en Asunción con estaciones aguas arriba (ANA) e índice ONI (NOAA)
# Variables (construir) + backtest por bloques de 5 años (backtest). La emisión diaria está en emitir_v2.py.
# Backtest:  python -m modelo.proy_corto_v2 [salida.csv] [--atraso-ana N]   (~6 min)
#   Referencia de la web desde la corrección del 16/12/2026: data/processed/bt_v2_ana1.csv (ANA atrasada 1 día, igual al entrenar
#   y al predecir, como llega en la emisión diaria). data/processed/bt_v2.csv (ANA del mismo día) queda como estaba: de ahí
#   salen los rangos de las emisiones anteriores al 14/12/2026.
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

from pipeline.rutas import ASU, EST, ONI, PROC, estacion

H = list(range(1, 31)); HV = [1, 3, 7, 15, 30]
LAGS = [1, 2, 3, 5, 7, 10, 15, 20, 30, 45, 60, 90]
# estaciones con dato hasta hoy (las que se pueden usar para proyectar ahora)
UP = {'66010000': 'bugres', '66070004': 'caceres', '66120000': 'pconceicao', '66600000': 'sjeronimo', '66825000': 'ladario',
      '66870000': 'coxim', '66910000': 'miranda', '66960008': 'pesperanca', '67100000': 'pmurtinho'}
PARAMS = dict(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=50, subsample=0.8, subsample_freq=1,
              colsample_bytree=0.8, reg_lambda=1.0, verbose=-1, random_state=0)


def feats_base(s):
    X = pd.DataFrame(index=s.index); X['nivel'] = s
    for l in LAGS: X[f'd{l}'] = s - s.shift(l)
    for w in [7, 30, 90]: X[f'm{w}'] = s - s.rolling(w).mean()
    X['sd15'] = s.diff().rolling(15).std(); X['acc7'] = (s - s.shift(7)) - (s.shift(7) - s.shift(14))
    doy = s.index.dayofyear; X['sin'] = np.sin(2 * np.pi * doy / 365.25); X['cos'] = np.cos(2 * np.pi * doy / 365.25)
    return X


def serie_up(code, hasta=None):
    """Nivel diario (m) de una estación ANA, sin interpolar, cortado en `hasta` si se indica."""
    s = pd.read_csv(estacion(code), parse_dates=['fecha']).set_index('fecha').nivel_cm.groupby(level=0).mean() / 100
    if hasta is not None: s = s[s.index <= hasta]
    return s


def feats_up(idx, hasta=None):
    X = pd.DataFrame(index=idx)
    for code, nm in UP.items():
        s = serie_up(code, hasta).asfreq('D').interpolate(limit=5)
        s = s.reindex(idx)
        X[f'{nm}'] = s
        for l in [7, 15, 30, 60]: X[f'{nm}_d{l}'] = s - s.shift(l)
    return X


def feats_oni(idx, oni=ONI):
    t = pd.read_csv(oni, sep=r'\s+')
    mid = {'DJF': 1, 'JFM': 2, 'FMA': 3, 'MAM': 4, 'AMJ': 5, 'MJJ': 6, 'JJA': 7, 'JAS': 8, 'ASO': 9, 'SON': 10, 'OND': 11, 'NDJ': 12}
    t['f'] = [pd.Timestamp(int(y), mid[s], 1) for s, y in zip(t.SEAS, t.YR)]
    # disponible un mes después del trimestre: el trimestre centrado en m se publica ~ al final de m+1
    o = t.set_index('f').ANOM.sort_index(); o.index = o.index + pd.offsets.MonthBegin(2)
    return pd.DataFrame({'oni': o.reindex(idx, method='ffill')}, index=idx)


def construir(asu=ASU, hasta=None, con_oni=False):
    """Variables y objetivos. `hasta` (Timestamp) corta todas las series en esa fecha: sirve para reemitir una proyección pasada
    sin usar datos posteriores."""
    raw = pd.read_csv(asu, parse_dates=['fecha']).set_index('fecha').nivel_m
    if hasta is not None: raw = raw[raw.index <= hasta]
    obs = raw.asfreq('D'); fill = obs.interpolate(limit=10)
    XB = feats_base(fill); XU = feats_up(fill.index, hasta)
    Y = pd.DataFrame({h: obs.shift(-h) - fill for h in H})
    ok = XB.notna().all(axis=1) & fill.notna() & (XB.index >= '1905-01-01')
    out = dict(raw=raw, obs=obs, fill=fill, XB=XB, XU=XU, Y=Y, ok=ok)
    if con_oni: out['XO'] = feats_oni(fill.index)
    return out


def backtest(atraso_ana=0):
    """`atraso_ana`: días que se atrasan todas las variables de la ANA (al entrenar y al predecir)."""
    D = construir(con_oni=True)
    XB, XU, XO, fill, Y, ok = D['XB'], D['XU'], D['XO'], D['fill'], D['Y'], D['ok']
    XU = XU.shift(atraso_ana)
    SETS = {'base': XB, 'base+aguas arriba': pd.concat([XB, XU], axis=1), 'base+aguas arriba+ONI': pd.concat([XB, XU, XO], axis=1)}
    blocks = [(y, y + 4) for y in range(1980, 2020, 5)] + [(2020, 2026)]
    recs = []
    for a, b in blocks:
        start, end = pd.Timestamp(f'{a}-01-01'), pd.Timestamp(f'{b}-12-31')
        te = ok & (XB.index >= start) & (XB.index <= end)
        for h in HV:
            tr = ok & Y[h].notna() & (XB.index + pd.Timedelta(days=h) < start); ts = te & Y[h].notna()
            df = pd.DataFrame({'fecha': XB.index[ts], 'h': h, 'nivel0': fill[ts].values, 'd10': XB.loc[ts, 'd10'].values,
                               'real': (fill[ts] + Y.loc[ts, h]).values, 'persistencia': fill[ts].values})
            for nm, X in SETS.items():
                m = lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]); df[nm] = fill[ts].values + m.predict(X[ts])
            recs.append(df)
    return pd.concat(recs, ignore_index=True)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    atraso = int(sys.argv[sys.argv.index('--atraso-ana') + 1]) if '--atraso-ana' in sys.argv else 0
    if atraso: args = [a for a in args if a != str(atraso)]
    out = args[0] if args else PROC / 'bt_v2_nuevo.csv'
    backtest(atraso).to_csv(out, index=False); print('backtest v2 escrito en', out)
    import json; from pipeline.entradas import huella, archivos_v2, commit  # huella de las entradas, al lado del backtest
    json.dump(dict(commit=commit(), archivos=huella(archivos_v2()[:-5] + [ONI])), open(f'{out}.entradas.json', 'w'), indent=1)
