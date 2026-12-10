
# proy_corto_v3.py — prueba del remanso: v2 + niveles aguas abajo (Pilar, Paraná en Corrientes)
import pandas as pd, numpy as np, lightgbm as lgb, glob, sys, re
ASU = sys.argv[1]; EST = sys.argv[2]; ONI = sys.argv[3]
raw = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m
obs = raw.asfreq('D'); fill = obs.interpolate(limit=10)
H = list(range(1, 31)); HV = [1, 3, 7, 15, 30]
LAGS = [1, 2, 3, 5, 7, 10, 15, 20, 30, 45, 60, 90]
def feats_base(s):
    X = pd.DataFrame(index=s.index); X['nivel'] = s
    for l in LAGS: X[f'd{l}'] = s - s.shift(l)
    for w in [7, 30, 90]: X[f'm{w}'] = s - s.rolling(w).mean()
    X['sd15'] = s.diff().rolling(15).std(); X['acc7'] = (s - s.shift(7)) - (s.shift(7) - s.shift(14))
    doy = s.index.dayofyear; X['sin'] = np.sin(2*np.pi*doy/365.25); X['cos'] = np.cos(2*np.pi*doy/365.25)
    return X
# estaciones con dato hasta hoy (las que se pueden usar para proyectar ahora)
UP = {'66010000':'bugres','66070004':'caceres','66120000':'pconceicao','66600000':'sjeronimo','66825000':'ladario',
      '66870000':'coxim','66910000':'miranda','66960008':'pesperanca','67100000':'pmurtinho'}
def feats_up(idx):
    X = pd.DataFrame(index=idx)
    for code, nm in UP.items():
        f = glob.glob(f'{EST}/{code}_*.csv')[0]
        s = pd.read_csv(f, parse_dates=['fecha']).set_index('fecha').nivel_cm.groupby(level=0).mean().asfreq('D').interpolate(limit=5) / 100
        s = s.reindex(idx)
        X[f'{nm}'] = s
        for l in [7, 15, 30, 60]: X[f'{nm}_d{l}'] = s - s.shift(l)
    return X
def feats_oni(idx):
    t = pd.read_csv(ONI, sep=r'\s+')
    mid = {'DJF':1,'JFM':2,'FMA':3,'MAM':4,'AMJ':5,'MJJ':6,'JJA':7,'JAS':8,'ASO':9,'SON':10,'OND':11,'NDJ':12}
    t['f'] = [pd.Timestamp(int(y) + (1 if s=='NDJ' else 0) if False else int(y), mid[s], 1) for s, y in zip(t.SEAS, t.YR)]
    # disponible un mes después del trimestre: el trimestre centrado en m se publica ~ al final de m+1
    o = t.set_index('f').ANOM.sort_index(); o.index = o.index + pd.offsets.MonthBegin(2)
    return pd.DataFrame({'oni': o.reindex(idx, method='ffill')}, index=idx)
XB = feats_base(fill); XU = feats_up(fill.index); XO = feats_oni(fill.index)
Y = pd.DataFrame({h: obs.shift(-h) - fill for h in H})
ok = XB.notna().all(axis=1) & fill.notna() & (XB.index >= '1905-01-01')
PARAMS = dict(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=50, subsample=0.8, subsample_freq=1,
              colsample_bytree=0.8, reg_lambda=1.0, verbose=-1, random_state=0)

COR = sys.argv[4]; PIL = sys.argv[5]
def serie(f): return pd.read_csv(f, parse_dates=['fecha']).set_index('fecha').nivel_cm.groupby(level=0).mean().asfreq('D').interpolate(limit=5) / 100
def feats_down(idx, f, nm):
    s = serie(f).reindex(idx); X = pd.DataFrame(index=idx); X[nm] = s
    for l in [7, 15, 30]: X[f'{nm}_d{l}'] = s - s.shift(l)
    X[f'asu_menos_{nm}'] = fill - s; X[f'asu_menos_{nm}_d15'] = X[f'asu_menos_{nm}'] - X[f'asu_menos_{nm}'].shift(15)
    return X
XP = feats_down(fill.index, PIL, 'pilar'); XC = feats_down(fill.index, COR, 'corrientes')
XC['corrientes_anom'] = XC.corrientes - XC.corrientes.groupby(XC.index.dayofyear).transform('median')
SETS = {'+pilar': pd.concat([XB, XU, XP], axis=1), '+corrientes': pd.concat([XB, XU, XC], axis=1), '+pilar+corrientes': pd.concat([XB, XU, XP, XC], axis=1)}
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
BT = pd.concat(recs, ignore_index=True)
