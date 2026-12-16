"""Proyección por ciudad (Concepción, Vallemí, Alberdi, Pilar), según experimentos/ciudades_proy/REGLA.md (escrita antes de correr).

Backtest por bloques de 5 años con el mismo modelo que emite la cadena (scripts/modelo/ciudades_proy.py), regla por ciudad y
plazo, plazos escalonados (un plazo solo si pasan los más cortos), rangos con su cobertura medida en años que no se usaron para
calibrarlos y los parámetros que usa la emisión diaria (data/processed/ciudades_proy_param.json). Nada se publica desde acá.
Uso: python experimentos/ciudades_proy/proy_ciudades.py [sufijo]      (escribe resultados/)
"""
import json, sys, time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.ciudades_proy import HZ, PARAM, armar  # noqa: E402
from modelo.proy_corto_v2 import PARAMS  # noqa: E402
from pipeline.ciudades import CIUDADES  # noqa: E402

OUT = Path(__file__).parent / 'resultados'; OUT.mkdir(exist_ok=True)
SUF = sys.argv[1] if len(sys.argv) > 1 else ''
NB = 10_000
P90 = {k: c['umbrales'][1] for k, c in CIUDADES.items()}
DESDE = {'concepcion': 1980, 'vallemi': 1980, 'pilar': 1980, 'alberdi': 1995}
TAUS = [0.05, 0.04, 0.03, 0.025, 0.02, 0.015, 0.01, 0.0075, 0.005]   # cola de cada lado del rango amplio, de más angosto a más ancho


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
    f = pd.Series(sorted(set(fechas))); return int((f.diff().dt.days.fillna(999) > 30).sum())


def regla(k, B):
    rng = np.random.default_rng(20261216); filas = []
    for h in HZ:
        g = B[(B.h == h) & (B.nivel0 > P90[k]) & (B.d10 > 0.5)].copy(); g['anio'] = g.fecha.dt.year
        A = g.assign(em=(g.modelo - g.real).abs(), ep=(g.persistencia - g.real).abs()).groupby('anio')[['em', 'ep']].agg(['sum', 'size'])
        sm, sp, n = A[('em', 'sum')].to_numpy(), A[('ep', 'sum')].to_numpy(), A[('em', 'size')].to_numpy()
        idx = rng.integers(0, len(n), size=(NB, len(n))); N = n[idx].sum(1)
        d = sm[idx].sum(1) / N - sp[idx].sum(1) / N; lo, hi = np.percentile(d, [2.5, 97.5])
        mm, mp = sm.sum() / n.sum(), sp.sum() / n.sum()
        filas.append(dict(ciudad=k, h=h, fechas=int(n.sum()), anios=len(n), crecidas=episodios(g.fecha), mae_modelo=round(mm, 3), mae_persistencia=round(mp, 3),
                          dif=round(mm - mp, 3), ic95_inf=round(lo, 3), ic95_sup=round(hi, 3), pasa=bool(mm < mp and hi < 0)))
    T = pd.DataFrame(filas)
    T['se_muestra'] = T.pasa.cumprod().astype(bool)   # escalonado (nota del 16/12): solo si pasan también los plazos más cortos
    return T


def cobertura(e, lo, hi): return round(100 * float(((e >= lo) & (e <= hi)).mean()))


def rangos(B):
    """Por plazo y situación: cuantiles para la emisión (todos los errores fuera de muestra) y cobertura medida en 2010–2026 con
    rangos calibrados solo con los años anteriores. A 15 días, el rango amplio se ensancha (nota del 16/12): el nivel de cola se
    elige con los años 2005–2009 (calibrando con los anteriores) como el más angosto que cubre al menos 90%; la cobertura que se
    informa es la de 2010–2026, que no intervino."""
    B = B.assign(e=B.real - B.modelo, sit=np.where(B.d10 > 0.5, 'subida', 'resto')); out = []
    for (h, s), g in B.groupby(['h', 'sit']):
        tau = 0.05
        if h == 15:
            cal, aj = g[g.fecha < '2005-01-01'].e, g[(g.fecha >= '2005-01-01') & (g.fecha < '2010-01-01')].e
            tau = TAUS[-1]
            for t in TAUS:
                if cobertura(aj, *cal.quantile([t, 1 - t])) >= 90: tau = t; break
        cal, tst = g[g.fecha < '2010-01-01'].e, g[g.fecha >= '2010-01-01'].e
        out.append(dict(h=h, situacion=s, n=len(g), tau=tau, amplio=[round(float(g.e.quantile(tau)), 3), round(float(g.e.quantile(1 - tau)), 3)],
                        central=[round(float(g.e.quantile(.2)), 3), round(float(g.e.quantile(.8)), 3)],
                        cobertura_amplio_pct=cobertura(tst, *cal.quantile([tau, 1 - tau])), cobertura_central_pct=cobertura(tst, *cal.quantile([.2, .8])),
                        fechas_medidas=len(tst)))
    return pd.DataFrame(out)


def main():
    T, R, A, P = [], [], {}, dict(fuente='experimentos/ciudades_proy (REGLA.md, proy_ciudades.py)', generado=pd.Timestamp.now().strftime('%Y-%m-%d %H:%M'), ciudades={})
    for k in CIUDADES:
        t = time.time(); D = armar(k); B = backtest(k, D); B.to_csv(OUT / f'bt_{k}{SUF}.csv', index=False)
        Tk = regla(k, B); RG = rangos(B); T.append(Tk); R.append(RG.assign(ciudad=k))
        A[k] = dict(datos_hasta=D['t0'].strftime('%Y-%m-%d'), atrasos=D['atrasos'], excluidas=D['excluidas'])
        # nota del 16/12 (noche): además de pasar la regla, el rango amplio tiene que haber cubierto al menos 8 de cada 10 casos en
        # subidas en 2010–2026; solo quita plazos, y escalonado (si un plazo no cumple, tampoco se muestran los más largos)
        cub = {int(h): int(r.cobertura_amplio_pct) for h, r in RG[RG.situacion == 'subida'].set_index('h').iterrows()}
        Tk['cobertura_subida_pct'] = Tk.h.map(cub); Tk['se_muestra'] = (Tk.pasa & (Tk.cobertura_subida_pct >= 80)).cumprod().astype(bool)
        pl = [int(h) for h in Tk[Tk.se_muestra].h]
        P['ciudades'][k] = dict(plazos=pl,
            error_tipico={str(int(r.h)): dict(modelo_m=r.mae_modelo, persistencia_m=r.mae_persistencia, fechas=int(r.fechas), anios=int(r.anios)) for r in Tk.itertuples() if r.h in pl},
            rangos={str(h): {s: dict(amplio=r.amplio, central=r.central) for s, r in RG[RG.h == h].set_index('situacion').iterrows()} for h in pl},
            cobertura={str(h): {s: dict(amplio_pct=int(r.cobertura_amplio_pct), central_pct=int(r.cobertura_central_pct), tau=r.tau) for s, r in RG[RG.h == h].set_index('situacion').iterrows()} for h in pl},
            texto=None if len(pl) == len(HZ) else 'A más plazo todavía no tenemos una proyección confiable para esta ciudad.')
        print(f'{k}: {len(B)} filas de backtest, {time.time() - t:.0f} s', flush=True)
    T = pd.concat(T); R = pd.concat(R)
    T.to_csv(OUT / f'regla{SUF}.csv', index=False); R.to_csv(OUT / f'rangos{SUF}.csv', index=False)
    json.dump(A, open(OUT / f'entradas{SUF}.json', 'w'), ensure_ascii=False, indent=1)
    if not SUF: json.dump(P, open(PARAM, 'w'), ensure_ascii=False, indent=1)
    pd.set_option('display.width', 250)
    print(T.to_string(index=False)); print(R.drop(columns=['n']).to_string(index=False))


if __name__ == '__main__':
    main()
