# ciudades_proy.py — proyección experimental por ciudad (Concepción, Vallemí, Alberdi, Pilar). Regla y prueba en
# experimentos/ciudades_proy/ (REGLA.md, proy_ciudades.py). NO toca la proyección de Asunción ni la cadena: corre como paso no
# bloqueante, después de la emisión de Asunción.
# - Entradas: el nivel de la ciudad y las estaciones de aguas arriba (las 9 de la ANA, Fuerte Olimpo y, según la ciudad, Vallemí y
#   Concepción; Alberdi y Pilar suman Asunción y Corrientes; Pilar, Alberdi). Cada una con su atraso real medido al emitir, el
#   mismo al entrenar y al predecir. Una estación con más de 5 días de atraso o con variables vacías ese día se excluye; si
#   igual queda una variable vacía, esa ciudad no emite ese día.
# - Tramos dudosos fuera: Concepción 1962, Vallemí 13/2–9/9/2011 y Fuerte Olimpo 9/2–9/9/2011 (como entrada).
# - Plazos y rangos: los que pasaron la regla (data/processed/ciudades_proy_param.json, generado por la prueba). Solo se
#   muestran plazos que pasaron, y solo si también pasaron los más cortos.
# - Cada emisión se guarda en data/forecasts_ciudades/<ciudad>/AAAA-MM-DD.json y no se vuelve a escribir. Desde el 17/12 salen con
#   publicado=true (las del 16/12 quedan como se guardaron, con false). Si falta una estación clave, aviso_entradas.
import json
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

from modelo.proy_corto_v2 import PARAMS, UP, feats_base, serie_up
from pipeline.ciudades import CIUDADES, serie as serie_ciudad
from pipeline.rutas import ASU, COR_EXT, PROC, ROOT

HZ = [3, 7, 15]; MAX_ATRASO = 5
PARAM = PROC / 'ciudades_proy_param.json'
DEST = ROOT / 'data' / 'forecasts_ciudades'
EXCLUIR_ENTRADAS = {'fuerte_olimpo': [('2011-02-09', '2011-09-09', 'Fuerte Olimpo del 9/2 al 9/9/2011: hasta 2,3 m por debajo de la ANA '
                                       'mientras las estaciones vecinas suben (control del 16/12/2026)')]}


# Estaciones clave de cada ciudad: si alguna queda excluida, la emisión sale con un aviso visible
CLAVE = {'concepcion': ['vallemi', 'pmurtinho'], 'vallemi': ['pmurtinho'], 'alberdi': ['asuncion', 'corrientes'],
         'pilar': ['asuncion', 'alberdi', 'corrientes']}
NOMBRE_ENTRADA = {'vallemi': 'Vallemí', 'pmurtinho': 'Porto Murtinho', 'asuncion': 'Asunción', 'corrientes': 'Corrientes', 'alberdi': 'Alberdi'}


class EntradasIncompletas(RuntimeError):
    pass


def con_exclusiones(k):
    s = serie_ciudad(CIUDADES[k]).copy()
    for a, b, _ in CIUDADES[k]['excluir']: s[(s.index >= a) & (s.index <= b)] = np.nan
    return s.dropna()


def fuerte_olimpo():
    h = pd.read_csv(ROOT / 'data/raw/dmh_historia/2000086010_Fuerte_Olimpo.csv', parse_dates=['fecha']).dropna(subset=['nivel_m']).groupby('fecha').nivel_m.first()
    d = pd.read_csv(ROOT / 'data/raw/estaciones/67024000_Fuerte_Olimpo.csv', parse_dates=['fecha']); d = d[d.fuente == 'DMH'].groupby('fecha').nivel_cm.mean() / 100
    s = h.combine_first(d).sort_index()
    for a, b, _ in EXCLUIR_ENTRADAS['fuerte_olimpo']: s[(s.index >= a) & (s.index <= b)] = np.nan
    return s.dropna()


def asuncion():
    s = pd.read_csv(ASU, parse_dates=['fecha']).set_index('fecha').nivel_m; return s[~s.index.duplicated(keep='last')].dropna()


def corrientes():
    return pd.read_csv(COR_EXT, parse_dates=['fecha']).groupby('fecha').nivel_cm.mean() / 100


def entradas(k):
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
        s = s[s.index <= t0]; l = int((t0 - s.index.max()).days); atrasos[nm] = l
        if l > MAX_ATRASO: excluidas[nm] = f'{l} días de atraso'; continue
        f = s.asfreq('D').interpolate(limit=5).reindex(fill.index)
        X = pd.DataFrame({nm: f, **{f'{nm}_d{d}': f - f.shift(d) for d in (7, 15, 30, 60)}}).shift(l)
        vac = [c for c in X.columns if pd.isna(X.at[t0, c])]
        if vac: excluidas[nm] = 'variables vacías el día de emisión: ' + ', '.join(vac); continue
        partes.append(X)
    X = pd.concat([XB] + partes, axis=1)
    ok = XB.notna().all(axis=1) & fill.notna() & (XB.index >= fill.first_valid_index() + pd.Timedelta(days=95))
    return dict(obs=obs, fill=fill, XB=XB, X=X, Y=Y, ok=ok, t0=t0, atrasos=atrasos, excluidas=excluidas)


def situacion(d10):
    return 'subida' if d10 > 0.5 else 'resto'


def emitir(k, P):
    """Proyección de hoy para la ciudad k con los plazos y rangos de P (parámetros de la prueba)."""
    D = armar(k); X, Y, ok, fill, t0 = D['X'], D['Y'], D['ok'], D['fill'], D['t0']
    x0 = X.loc[[t0]]
    if x0.isna().any(axis=None): raise EntradasIncompletas(f'{k}: variables vacías el día de emisión: {list(x0.columns[x0.isna().iloc[0]])}')
    sit = situacion(float(D['XB'].d10.iloc[-1])); n0 = float(fill.iloc[-1]); filas = []
    for h in P['plazos']:
        tr = ok & Y[h].notna(); p = n0 + float(lgb.LGBMRegressor(**PARAMS).fit(X[tr], Y.loc[tr, h]).predict(x0)[0])
        q = P['rangos'][str(h)][sit]
        filas.append(dict(dia=h, fecha=(t0 + pd.Timedelta(days=h)).strftime('%Y-%m-%d'), prediccion=round(p, 2),
                          p05=round(p + q['amplio'][0], 2), p20=round(p + q['central'][0], 2), p80=round(p + q['central'][1], 2), p95=round(p + q['amplio'][1], 2)))
    faltan = [n for n in CLAVE[k] if n in D['excluidas']]
    aviso = ('Proyección emitida sin ' + ', '.join(f"{NOMBRE_ENTRADA[n]} ({D['excluidas'][n]})" for n in faltan) + ': menos confiable que de costumbre.') if faltan else None
    return dict(ciudad=k, nombre=CIUDADES[k]['nombre'], datos_hasta=t0.strftime('%Y-%m-%d'), nivel_al_emitir_m=round(n0, 2), situacion=sit,
                proyeccion=filas, atrasos=D['atrasos'], excluidas=D['excluidas'], aviso_entradas=aviso, experimental=True, publicado=True)


def main():
    if not PARAM.exists(): print('ciudades_proy: AVISO falta ciudades_proy_param.json; no se emite'); return
    P = json.load(open(PARAM)); out = dict(param=dict(fuente=P['fuente'], ciudades={}), ciudades={}, estado={})
    for k in CIUDADES:
        Pk = P['ciudades'][k]; out['param']['ciudades'][k] = {x: Pk[x] for x in ('plazos', 'error_tipico', 'cobertura', 'texto') if x in Pk}
        carpeta = DEST / k; carpeta.mkdir(parents=True, exist_ok=True); motivo = None
        try:
            if not Pk['plazos']: raise EntradasIncompletas(f'{k}: ningún plazo pasó la regla')
            r = emitir(k, Pk); f = carpeta / f"{r['datos_hasta']}.json"
            if f.exists(): print(f"ciudades_proy: {k} ya tiene la emisión con datos al {r['datos_hasta']}, no se toca")
            else:
                json.dump(r, open(f, 'w'), ensure_ascii=False, indent=1)
                print(f"ciudades_proy: {k} datos al {r['datos_hasta']} → " + ', '.join(f"{x['dia']} d {x['prediccion']:.2f} m" for x in r['proyeccion']))
        except Exception as e:
            motivo = f'{type(e).__name__}: {e}'; print(f'ciudades_proy: AVISO {k} no emite hoy ({motivo})')
        out['estado'][k] = dict(no_emitio_hoy=motivo)   # la página compara además la fecha de la emisión con el último dato
        guardadas = sorted(carpeta.glob('*.json'))   # la página muestra siempre una emisión guardada, tal como salió
        if guardadas: out['ciudades'][k] = json.load(open(guardadas[-1]))
    json.dump(out, open(PROC / 'ciudades_proy.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    sys.exit(main())
