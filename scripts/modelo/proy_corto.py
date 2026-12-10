
# proy_corto.py — proyección experimental 1–30 días del nivel del río Paraguay en Asunción (solo datos DMH de Asunción)
import pandas as pd, numpy as np, lightgbm as lgb, json, sys
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
SRC = sys.argv[1] if len(sys.argv) > 1 else 'nivel_rio_asuncion_1904_2026.csv'
raw = pd.read_csv(SRC, parse_dates=['fecha']).set_index('fecha').nivel_m
obs = raw.asfreq('D')                 # días sin dato quedan vacíos: nunca se usan como objetivo
fill = obs.interpolate(limit=10)      # relleno solo para construir variables de entrada
H = list(range(1, 31)); HV = [1, 3, 7, 15, 30]
LAGS = [1, 2, 3, 5, 7, 10, 15, 20, 30, 45, 60, 90]
def feats(s):
    X = pd.DataFrame(index=s.index); X['nivel'] = s
    for l in LAGS: X[f'd{l}'] = s - s.shift(l)
    for w in [7, 30, 90]: X[f'm{w}'] = s - s.rolling(w).mean()
    X['sd15'] = s.diff().rolling(15).std()
    X['acc7'] = (s - s.shift(7)) - (s.shift(7) - s.shift(14))
    doy = s.index.dayofyear
    X['sin'] = np.sin(2*np.pi*doy/365.25); X['cos'] = np.cos(2*np.pi*doy/365.25)
    return X
X = feats(fill)
Y = pd.DataFrame({h: obs.shift(-h) - fill for h in H})      # objetivo: cambio observado a h días
ok = X.notna().all(axis=1) & fill.notna() & (X.index >= '1905-01-01')
PARAMS = dict(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=50, subsample=0.8,
              subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1, random_state=0)
def clim_table(idx, h):
    d = Y.loc[idx, h].dropna(); doy = d.index.dayofyear.values; v = d.values; t = np.zeros(367)
    for k in range(1, 367):
        dd = np.abs(doy - k); dd = np.minimum(dd, 366 - dd); t[k] = v[dd <= 15].mean()
    return t
# 1) Validación temporal: bloques de 5 años desde 1980; se entrena solo con objetivos anteriores al bloque
blocks = [(y, y + 4) for y in range(1980, 2020, 5)] + [(2020, 2026)]
recs = []
for a, b in blocks:
    start, end = pd.Timestamp(f'{a}-01-01'), pd.Timestamp(f'{b}-12-31')
    te = ok & (X.index >= start) & (X.index <= end)
    for h in HV:
        tr = ok & Y[h].notna() & (X.index + pd.Timedelta(days=h) < start)
        ts = te & Y[h].notna()
        m = lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h])
        r = make_pipeline(StandardScaler(), Ridge(1.0)).fit(X[tr], Y.loc[tr, h])
        ct = clim_table(X.index[tr], h)
        recs.append(pd.DataFrame({'fecha': X.index[ts], 'h': h, 'nivel0': fill[ts].values, 'd10': X.loc[ts, 'd10'].values,
            'real': (fill[ts] + Y.loc[ts, h]).values, 'persistencia': fill[ts].values,
            'climatologia': fill[ts].values + ct[X.index[ts].dayofyear],
            'ridge': fill[ts].values + r.predict(X[ts]), 'lightgbm': fill[ts].values + m.predict(X[ts])}))
BT = pd.concat(recs, ignore_index=True)
MOD = ['persistencia', 'climatologia', 'ridge', 'lightgbm']
REG = {'todas las fechas': BT.h > 0, 'crecida o subida': (BT.nivel0 >= 4.5) | (BT.d10 > 0.5),
       'bajada': BT.d10 < -0.5, 'subida rápida (>1 m en 10 días)': BT.d10 > 1.0}
met = []
for rn, msk in REG.items():
    for h in HV:
        s = BT[msk & (BT.h == h)]
        for k in MOD:
            e = s[k] - s.real
            met.append(dict(regimen=rn, horizonte_dias=h, modelo=k, mae_m=round(e.abs().mean(), 3),
                            rmse_m=round(np.sqrt((e**2).mean()), 3), bias_m=round(e.mean(), 3), n=len(s)))
MET = pd.DataFrame(met)
# 2) Incertidumbre: errores fuera de muestra de LightGBM en fechas con subida >1 m en 10 días
REGIME = BT.d10 > 1.0
Q = {}; COV = {}
for h in HV:
    s = BT[REGIME & (BT.h == h)]; e = s.real - s.lightgbm
    Q[h] = e.quantile([.05, .2, .8, .95]).values
    cal, tst = e[s.fecha < '2005-01-01'], e[s.fecha >= '2005-01-01']
    a, b = cal.quantile([.05, .95])
    COV[h] = round(float(((tst >= a) & (tst <= b)).mean()), 2)
# 3) Modelo final: todos los datos, un modelo por horizonte (1–30 días)
t0 = X.index[-1]; x0 = X.loc[[t0]]; lvl0 = float(fill.iloc[-1])
pred = {}
for h in H:
    tr = ok & Y[h].notna()
    pred[h] = lvl0 + float(lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]).predict(x0)[0])
def qint(h, j):  # cuantil del error, interpolado linealmente entre los horizontes medidos
    return float(np.interp(h, HV, [Q[k][j] for k in HV]))
rows = []
for k in range(-90, 1):
    d = t0 + pd.Timedelta(days=k); v = obs.get(d, np.nan)
    rows.append(dict(fecha=d.strftime('%Y-%m-%d'), dia=k, observado=None if pd.isna(v) else round(float(v), 2),
                     prediccion=None, p05=None, p20=None, p80=None, p95=None))
rows[-1].update(prediccion=round(lvl0, 2), p05=round(lvl0, 2), p20=round(lvl0, 2), p80=round(lvl0, 2), p95=round(lvl0, 2))
for h in H:
    p = pred[h]
    rows.append(dict(fecha=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), dia=h, observado=None, prediccion=round(p, 2),
                     p05=round(p + qint(h, 0), 2), p20=round(p + qint(h, 1), 2), p80=round(p + qint(h, 2), 2), p95=round(p + qint(h, 3), 2)))
# 4) Indicadores por horizonte (3, 7, 15, 30)
IND = []
for h in [3, 7, 15, 30]:
    s = BT[REGIME & (BT.h == h)]; e = (s.real - s.lightgbm).values; p = pred[h]; dlt = p - lvl0
    m = MET[(MET.regimen == 'subida rápida (>1 m en 10 días)') & (MET.horizonte_dias == h)].set_index('modelo')
    IND.append(dict(horizonte_dias=h, fecha_final=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), ultimo_nivel_m=round(lvl0, 2),
        nivel_proyectado_m=round(p, 2), diferencia_m=round(dlt, 2),
        tendencia='creciente' if dlt > 0.10 else ('descendente' if dlt < -0.10 else 'estable'),
        rango_amplio_min_m=round(p + Q[h][0], 2), rango_amplio_max_m=round(p + Q[h][3], 2),
        cobertura_rango_amplio_prueba=COV[h],
        error_medio_m=float(m.loc['lightgbm', 'mae_m']), error_persistencia_m=float(m.loc['persistencia', 'mae_m']),
        prob_sobre_5_5_pct=round(100 * float(np.mean(p + e > 5.5))), prob_sobre_8_pct=round(100 * float(np.mean(p + e > 8.0))),
        n_errores=len(e)))
# 5) Prueba visible: qué predijo el modelo (fuera de muestra) y qué pasó, desde 2019
BV = BT[(BT.h.isin([3, 7, 15, 30])) & (BT.fecha >= '2019-01-01')].copy()
BV['fecha_objetivo'] = (BV.fecha + pd.to_timedelta(BV.h, unit='D')).dt.strftime('%Y-%m-%d')
BV = BV[['fecha_objetivo', 'h', 'real', 'lightgbm', 'persistencia']].rename(columns={'h': 'horizonte_dias', 'real': 'nivel_real_m', 'lightgbm': 'prediccion_m', 'persistencia': 'quedarse_igual_m'}).round(2)
