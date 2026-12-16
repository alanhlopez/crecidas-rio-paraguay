"""Números históricos de la página con el backtest de referencia nuevo (data/processed/bt_v2_ana1.csv: ANA atrasada 1 día,
igual al entrenar y al predecir) al lado de los de antes (data/processed/bt_v2.csv: ANA del mismo día). No cambia nada del
modelo: solo describe sus errores. Mismas definiciones que la página:
  - tarjeta "Error medio a este plazo, en subidas rápidas" y "Error en la prueba histórica": MAE con subida de 10 días > 1 m
    al emitir (emitir_v2.errores_backtest, régimen 'subida rápida').
  - mejora de las estaciones de aguas arriba: 1 − MAE(con aguas arriba) / MAE(solo Asunción), subida rápida, 7, 15 y 30 días,
    con intervalo del 95% por bootstrap de años (10.000 remuestreos, semilla fija).
  - "a 15 días erró en promedio unos 1,3 m": definición del experimento 2 (experimentos/lluvia/experimento2.py): subida > 1 m
    en los 10 días previos a la FECHA PROYECTADA, todo el backtest.
  - probabilidad de superar 5,5 m: definición de la celda 13 del notebook (y de la 23 para el v2): subida rápida al emitir,
    errores de antes de 2005 para calcular la probabilidad, fechas desde 2005 para comprobarla; promedio de la probabilidad
    contra frecuencia real, a 3, 7, 15 y 30 días.
  - aclaración de 30 días: crecidas (nivel > 5 m y subida de 10 días > 0,5 m al emitir), MAE contra persistencia.
  - cobertura de los rangos publicados (rangos_v2.csv, sin cambios) alrededor de cada línea, 1990–2026, por situación.
Salida: numeros_web.csv (una fila por número) y cobertura_rangos_ana1.csv.
Uso: python experimentos/correccion_ana/numeros_web.py
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
AQ = Path(__file__).parent; ROOT = AQ.parents[1]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.proy_corto_v2 import construir

REN = {'base': 'asuncion', 'base+aguas arriba': 'aa', 'base+aguas arriba+ONI': 'oni'}
BTS = {'antes (ANA al día)': ROOT / 'data/processed/bt_v2.csv', 'intermedia (ANA al día, datos de hoy)': None,
       'después (ANA atrasada 1 día)': ROOT / 'data/processed/bt_v2_ana1.csv'}
fill = construir()['fill']


def leer(ver):
    """Columna intermedia: ANA del mismo día corrida con los datos de hoy (columna 'sincronico' de backtest_predicciones.csv,
    mismo código; 'solo Asunción' y persistencia no usan la ANA y salen de bt_v2_ana1.csv). Separa el efecto del atraso del
    de los cambios de datos desde que se hizo bt_v2.csv. Sin la versión con ONI."""
    if ver != 'intermedia (ANA al día, datos de hoy)': return pd.read_csv(BTS[ver], parse_dates=['fecha']).rename(columns=REN)
    n = pd.read_csv(BTS['después (ANA atrasada 1 día)'], parse_dates=['fecha']).rename(columns=REN)
    c = pd.read_csv(AQ / 'backtest_predicciones.csv', parse_dates=['fecha'], usecols=['fecha', 'h', 'sincronico'])
    n = n.drop(columns=['aa', 'oni']).merge(c, on=['fecha', 'h']).rename(columns={'sincronico': 'aa'}); n['oni'] = np.nan
    return n
NB = 10_000


def boot_ratio(g, a, b, seed=20261216):
    """1 − MAE(a)/MAE(b) con IC 95% por bootstrap de años."""
    rng = np.random.default_rng(seed); g = g.assign(anio=g.fecha.dt.year)
    A = g.assign(ea=(g[a] - g.real).abs(), eb=(g[b] - g.real).abs()).groupby('anio')[['ea', 'eb']].sum().to_numpy()
    idx = rng.integers(0, len(A), size=(NB, len(A))); S = A[idx].sum(axis=1)
    r = 1 - S[:, 0] / S[:, 1]
    return 1 - A[:, 0].sum() / A[:, 1].sum(), np.percentile(r, 2.5), np.percentile(r, 97.5), len(A)


filas = []
def fila(numero, h, version, valor, **kw): filas.append(dict(numero=numero, h=h, version=version, valor=valor, **kw))

for ver in BTS:
    B = leer(ver)
    sub = B.d10 > 1.0
    for h in [1, 3, 7, 15, 30]:
        s = B[sub & (B.h == h)]
        for k in ['aa', 'persistencia', 'asuncion', 'oni']:
            fila(f'MAE subida rápida ({k})', h, ver, round((s[k] - s.real).abs().mean(), 3), n=len(s))
    for h in [7, 15, 30]:
        s = B[sub & (B.h == h)]
        v, lo, hi, na = boot_ratio(s, 'aa', 'asuncion')
        fila('mejora aguas arriba vs solo Asunción (subida rápida)', h, ver, round(100 * v, 1), ic95=f'{100 * lo:.1f} a {100 * hi:.1f}', anios=na, n=len(s))
        if s.oni.isna().all(): continue
        v, lo, hi, na = boot_ratio(s, 'oni', 'aa')
        fila('mejora ONI vs aguas arriba (subida rápida)', h, ver, round(100 * v, 1), ic95=f'{100 * lo:.1f} a {100 * hi:.1f}', anios=na, n=len(s))
    # experimento 2: subida rápida medida en la fecha proyectada
    B['d10_obj'] = B.real.values - fill.reindex(B.fecha + pd.to_timedelta(B.h - 10, unit='D')).values
    for h in [1, 3, 7, 15, 30]:
        s = B[(B.d10_obj > 1.0) & (B.h == h)]; e = s.aa - s.real
        fila('subidas nuevas (fecha proyectada): MAE', h, ver, round(e.abs().mean(), 2), sesgo=round(e.mean(), 2), n=len(s))
    # probabilidad de superar 5,5 m: calibrada con errores antes de 2005, comprobada desde 2005
    pm, fr = [], []
    for h in [3, 7, 15, 30]:
        s = B[sub & (B.h == h)]; e = s.real - s.aa
        cal = e[s.fecha < '2005-01-01'].values; t = s[s.fecha >= '2005-01-01']
        pr = np.array([np.mean(v + cal > 5.5) for v in t.aa]); y = (t.real > 5.5).values
        fila('prob > 5,5 m: media dicha (prueba desde 2005)', h, ver, round(100 * pr.mean(), 1), n=len(t))
        fila('prob > 5,5 m: frecuencia real (prueba desde 2005)', h, ver, round(100 * y.mean(), 1), n=len(t))
        pm.append(pr.mean()); fr.append(y.mean())
    fila('prob > 5,5 m: media dicha, promedio 3/7/15/30', 'prom', ver, round(100 * np.mean(pm), 1))
    fila('prob > 5,5 m: frecuencia real, promedio 3/7/15/30', 'prom', ver, round(100 * np.mean(fr), 1))
    # crecidas: nivel > 5 m y subiendo
    cr = (B.nivel0 > 5) & (B.d10 > 0.5)
    for h in [7, 15, 30]:
        s = B[cr & (B.h == h)]
        fila('crecidas (>5 m y subiendo): MAE v2', h, ver, round((s.aa - s.real).abs().mean(), 3), n=len(s), hasta=str(s.fecha.max().date()))
        fila('crecidas (>5 m y subiendo): MAE persistencia', h, ver, round((s.persistencia - s.real).abs().mean(), 3), n=len(s))

T = pd.DataFrame(filas); T.to_csv(AQ / 'numeros_web.csv', index=False)

# cobertura de los rangos publicados con cada backtest, 1990–2026 (mismo cálculo que evaluar.py)
R = pd.read_csv(ROOT / 'data/processed/rangos_v2.csv'); cob = []
for ver in BTS:
    C = leer(ver); C = C[C.fecha >= '1990-01-01']
    C['situacion'] = np.where(C.d10 > 0.5, 'subida', np.where(C.d10 < -0.5, 'bajada', 'estable'))
    C = C.merge(R, left_on=['situacion', 'h'], right_on=['situacion', 'horizonte_dias']); e = C.real - C.aa
    C['a'] = (e >= C.e_p05) & (e <= C.e_p95); C['c'] = (e >= C.e_p20) & (e <= C.e_p80)
    for (s, h), g in C.groupby(['situacion', 'h']):
        cob.append(dict(version=ver, situacion=s, h=h, n=len(g), declarada_amplio_pct=g.cobertura_amplio_pct.iloc[0],
                        declarada_central_pct=g.cobertura_central_pct.iloc[0], amplio_pct=round(100 * g.a.mean()), central_pct=round(100 * g.c.mean())))
pd.DataFrame(cob).to_csv(AQ / 'cobertura_rangos_ana1.csv', index=False)
pd.set_option('display.width', 250)
print(T.pivot_table(index=['numero', 'h'], columns='version', values='valor', aggfunc='first').to_string())
print(T[T.ic95.notna()][['numero', 'h', 'version', 'valor', 'ic95', 'anios']].to_string(index=False))
print(pd.DataFrame(cob).pivot_table(index=['situacion', 'h'], columns='version', values=['amplio_pct', 'central_pct']).to_string())
