"""Proyección por ciudad (Concepción, Vallemí, Alberdi, Pilar), según experimentos/ciudades_proy/REGLA.md (escrita antes de correr).

Backtest por bloques de 5 años, regla por ciudad y plazo, rangos con su cobertura y la proyección de hoy. Nada se publica.
Uso: python experimentos/ciudades_proy/proy_ciudades.py      (escribe resultados/ en esta carpeta)
"""
import json, sys, time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.proy_corto_v2 import PARAMS, UP, feats_base, serie_up  # noqa: E402
from pipeline.ciudades import CIUDADES, serie as serie_ciudad  # noqa: E402
from pipeline.rutas import ASU, COR_EXT  # noqa: E402

OUT = Path(__file__).parent / 'resultados'; OUT.mkdir(exist_ok=True)
HZ = [3, 7, 15]; MAX_ATRASO = 5; NB = 10_000
P90 = {k: c['umbrales'][1] for k, c in CIUDADES.items()}
DESDE = {'concepcion': 1980, 'vallemi': 1980, 'pilar': 1980, 'alberdi': 1995}


def con_exclusiones(k):
    s = serie_ciudad(CIUDADES[k]).copy()
    for a, b, _ in CIUDADES[k]['excluir']: s[(s.index >= a) & (s.index <= b)] = np.nan
    return s.dropna()


def fuerte_olimpo():
    h = pd.read_csv(ROOT / 'data/raw/dmh_historia/2000086010_Fuerte_Olimpo.csv', parse_dates=['fecha']).dropna(subset=['nivel_m']).groupby('fecha').nivel_m.first()
    d = pd.read_csv(ROOT / 'data/raw/estaciones/67024000_Fuerte_Olimpo.csv', parse_dates=['fecha']); d = d[d.fuente == 'DMH'].groupby('fecha').nivel_cm.mean() / 100
    return h.combine_first(d).sort_index()


def asuncion():
    s = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m; return s[~s.index.duplicated(keep='last')].dropna()


def corrientes():
    return pd.read_csv(COR_EXT, parse_dates=['fecha']).groupby('fecha').nivel_cm.mean() / 100


def entradas(k):
    """Estaciones de aguas arriba de cada ciudad (REGLA.md)."""
    E = {nm: serie_up(code).dropna() for code, nm in UP.items()}
    E['fuerte_olimpo'] = fuerte_olimpo()
    if k in ('concepcion', 'alberdi', 'pilar'): E['vallemi'] = con_exclusiones('vallemi')
    if k in ('alberdi', 'pilar'): E.update(concepcion=con_exclusiones('concepcion'), asuncion=asuncion(), corrientes=corrientes())
    if k == 'pilar': E['alberdi'] = con_exclusiones('alberdi')
    return E


def armar(k):
    obs = con_exclusiones(k).asfreq('D'); fill = obs.interpolate(limit=10); t0 = obs.dropna().index.max()
    XB = feats_base(fill)
    Y = pd.DataFrame({h: obs.shift(-h) - fill for h in HZ})
    partes, atrasos, excluidas = [], {}, {}
    for nm, s in entradas(k).items():
        s = s[s.index <= t0]; ult = s.index.max(); l = int((t0 - ult).days); atrasos[nm] = l
        if l > MAX_ATRASO: excluidas[nm] = f'{l} días de atraso'; continue
        f = s.asfreq('D').interpolate(limit=5).reindex(fill.index)
        X = pd.DataFrame({nm: f, **{f'{nm}_d{d}': f - f.shift(d) for d in (7, 15, 30, 60)}}).shift(l)
        vac = [c for c in X.columns if pd.isna(X.at[t0, c])]
        if vac: excluidas[nm] = 'variables vacías el día de emisión: ' + ', '.join(vac); continue
        partes.append(X)
    X = pd.concat([XB] + partes, axis=1)
    ok = XB.notna().all(axis=1) & fill.notna() & (XB.index >= fill.first_valid_index() + pd.Timedelta(days=95))
    return dict(obs=obs, fill=fill, XB=XB, X=X, Y=Y, ok=ok, t0=t0, atrasos=atrasos, excluidas=excluidas)


def backtest(k, D):
    X, Y, ok, fill, XB = D['X'], D['Y'], D['ok'], D['fill'], D['XB']
    fin = D['t0'].year; recs = []
    for a in range(DESDE[k], fin + 1, 5):
        start, end = pd.Timestamp(f'{a}-01-01'), pd.Timestamp(f'{min(a + 4, fin)}-12-31')
        te = ok & (X.index >= start) & (X.index <= end)
        for h in HZ:
            tr = ok & Y[h].notna() & (X.index + pd.Timedelta(days=h) < start); ts = te & Y[h].notna()
            if tr.sum() < 1000 or ts.sum() == 0: continue
            m = lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h])
            recs.append(pd.DataFrame({'fecha': X.index[ts], 'h': h, 'nivel0': fill[ts].values, 'd10': XB.loc[ts, 'd10'].values,
                                      'real': (fill[ts] + Y.loc[ts, h]).values, 'modelo': fill[ts].values + m.predict(X[ts]), 'persistencia': fill[ts].values}))
    return pd.concat(recs, ignore_index=True)


def episodios(fechas):
    """Crecidas distintas en el corte: fechas separadas por más de 30 días cuentan como otra."""
    f = pd.Series(sorted(set(fechas))); return int((f.diff().dt.days.fillna(999) > 30).sum())


def regla(k, B):
    rng = np.random.default_rng(20261216); filas = []
    for h in HZ:
        g = B[(B.h == h) & (B.nivel0 > P90[k]) & (B.d10 > 0.5)].copy()
        if g.empty: filas.append(dict(ciudad=k, h=h, fechas=0, anios=0, crecidas=0, mae_modelo=np.nan, mae_persistencia=np.nan, dif=np.nan, ic95='—', pasa=False)); continue
        g['anio'] = g.fecha.dt.year
        A = g.assign(em=(g.modelo - g.real).abs(), ep=(g.persistencia - g.real).abs()).groupby('anio')[['em', 'ep']].agg(['sum', 'size'])
        sm, sp, n = A[('em', 'sum')].to_numpy(), A[('ep', 'sum')].to_numpy(), A[('em', 'size')].to_numpy()
        idx = rng.integers(0, len(n), size=(NB, len(n))); N = n[idx].sum(1)
        d = sm[idx].sum(1) / N - sp[idx].sum(1) / N; lo, hi = np.percentile(d, [2.5, 97.5])
        mm, mp = sm.sum() / n.sum(), sp.sum() / n.sum()
        filas.append(dict(ciudad=k, h=h, fechas=int(n.sum()), anios=len(n), crecidas=episodios(g.fecha), mae_modelo=round(mm, 3), mae_persistencia=round(mp, 3),
                          dif=round(mm - mp, 3), ic95=f'{lo:+.3f} a {hi:+.3f}', pasa=bool(mm < mp and hi < 0)))
    return pd.DataFrame(filas)


def rangos(B):
    B = B.assign(e=B.real - B.modelo, sit=np.where(B.d10 > 0.5, 'subida', 'resto')); out = []
    for (h, s), g in B.groupby(['h', 'sit']):
        q = g.e.quantile([.05, .2, .8, .95]).values
        cal, tst = g[g.fecha < '2010-01-01'].e, g[g.fecha >= '2010-01-01'].e
        if len(cal) > 50 and len(tst) > 20:
            a, b = cal.quantile([.05, .95]); c, d = cal.quantile([.2, .8])
            cova, covc = round(100 * float(((tst >= a) & (tst <= b)).mean())), round(100 * float(((tst >= c) & (tst <= d)).mean()))
        else: cova = covc = None
        out.append(dict(h=h, situacion=s, n=len(g), e_p05=round(q[0], 3), e_p20=round(q[1], 3), e_p80=round(q[2], 3), e_p95=round(q[3], 3),
                        cobertura_amplio_2010_2026_pct=cova, cobertura_central_2010_2026_pct=covc))
    return pd.DataFrame(out)


def hoy(k, D, RG):
    X, Y, ok, fill, t0 = D['X'], D['Y'], D['ok'], D['fill'], D['t0']
    x0 = X.loc[[t0]]
    if x0.isna().any(axis=None): raise RuntimeError(f'{k}: variables vacías el día de emisión: {list(x0.columns[x0.isna().iloc[0]])}')
    sit = 'subida' if D['XB'].d10.iloc[-1] > 0.5 else 'resto'; n0 = float(fill.iloc[-1]); out = []
    for h in HZ:
        tr = ok & Y[h].notna(); p = n0 + float(lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]).predict(x0)[0])
        r = RG[(RG.h == h) & (RG.situacion == sit)].iloc[0]
        out.append(dict(ciudad=k, h=h, fecha=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), nivel0=round(n0, 2), proyeccion=round(p, 2),
                        amplio=f'{p + r.e_p05:.2f}–{p + r.e_p95:.2f}', central=f'{p + r.e_p20:.2f}–{p + r.e_p80:.2f}', situacion=sit))
    return out


def main():
    T, H, R, A = [], [], [], {}
    for k in CIUDADES:
        t = time.time(); D = armar(k); B = backtest(k, D); B.to_csv(OUT / f'bt_{k}.csv', index=False)
        T.append(regla(k, B)); RG = rangos(B).assign(ciudad=k); R.append(RG); H += hoy(k, D, RG)
        A[k] = dict(datos_hasta=D['t0'].strftime('%Y-%m-%d'), atrasos=D['atrasos'], excluidas=D['excluidas'])
        print(f'{k}: {len(B)} filas de backtest, {time.time() - t:.0f} s', flush=True)
    T = pd.concat(T); R = pd.concat(R); H = pd.DataFrame(H)
    T.to_csv(OUT / 'regla.csv', index=False); R.to_csv(OUT / 'rangos.csv', index=False); H.to_csv(OUT / 'hoy.csv', index=False)
    json.dump(A, open(OUT / 'entradas.json', 'w'), ensure_ascii=False, indent=1)
    pd.set_option('display.width', 250)
    print(T.to_string(index=False)); print(R.to_string(index=False)); print(H.to_string(index=False)); print(json.dumps(A, ensure_ascii=False))


if __name__ == '__main__':
    main()
