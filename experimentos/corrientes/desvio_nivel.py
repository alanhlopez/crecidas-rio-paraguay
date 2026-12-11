"""¿El desvío de la Corrientes reconstruida crece con el nivel? (diciembre de 2026)

Compara Lumajava − reconstrucción (puntos desde el 15/09/2026, sin filas marcadas 'repetido' o 'salto') contra el nivel de
Corrientes (Lumajava), de Humaitá y de Itá Corá del día anterior (DMH; las dos entradas de la regresión). Como referencia, el
residuo histórico de la misma regresión (ANA 68100000 − ajuste, 2019–2024, dentro de la muestra) contra los mismos ejes.
Si los puntos de 2026 siguen la tendencia del residuo histórico, el desvío es la regresión fuera de su rango; si quedan
corridos de esa nube en forma pareja, apunta a otro cero de escala. Solo análisis: no cambia nada del dashboard.
Uso (necesita matplotlib): python experimentos/corrientes/desvio_nivel.py SALIDA_DIR
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'experimentos/corrientes/resultados'
OUT.mkdir(parents=True, exist_ok=True)
rd = lambda f: pd.read_csv(ROOT / f, parse_dates=['fecha']).set_index('fecha').nivel_cm.groupby(level=0).mean().asfreq('D') / 100

cor = rd('data/raw/estaciones/68100000_Corrientes.csv')
ic, hu = rd('data/raw/parana/DMH_Ita_Cora.csv'), rd('data/raw/parana/DMH_Humaita.csv')
X = pd.concat({'ic': ic.shift(1), 'hu': hu}, axis=1)
j = pd.concat([cor.rename('c'), X], axis=1).dropna()
m = LinearRegression().fit(j[['ic', 'hu']], j.c)                          # igual que pipeline/corrientes.py
hist = pd.DataFrame({'nivel_cor': j.c, 'hu': j.hu, 'ic': j.ic, 'dif_cm': (j.c - m.predict(j[['ic', 'hu']])) * 100})

S = pd.read_csv(ROOT / 'data/processed/lumajava_series.csv', parse_dates=['fecha'], keep_default_na=False)
L = S[(S.estacion == 'corrientes') & (S.calidad == '')].set_index('fecha').nivel_m
rec = rd('data/raw/parana/68100000_Corrientes_extendida.csv')
act = pd.DataFrame({'nivel_cor': L, 'hu': hu.reindex(L.index), 'ic': ic.shift(1).reindex(L.index)})
act['dif_cm'] = (L - rec.reindex(L.index)) * 100
act = act.dropna()

filas = []
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
for a, (col, nombre) in zip(ax, [('nivel_cor', 'Corrientes (Lumajava; histórico: ANA)'), ('hu', 'Humaitá (DMH)'),
                                ('ic', 'Itá Corá, día anterior (DMH)')]):
    a.scatter(hist[col], hist.dif_cm, s=5, c='#bbbbbb', label='2019–2024: ANA − ajuste (en la muestra)')
    a.scatter(act[col], act.dif_cm, s=18, c='#c0392b', label='15/09–11/12/2026: Lumajava − reconstrucción')
    for nom, d in [('2026', act), ('historico', hist), ('historico >4,5 m Corrientes', hist[hist.nivel_cor > 4.5])]:
        p = np.polyfit(d[col], d.dif_cm, 1)
        filas.append(dict(serie=nom, eje=col, n=len(d), pendiente_cm_por_m=round(p[0], 1), ordenada_cm=round(p[1], 1),
                          r=round(np.corrcoef(d[col], d.dif_cm)[0, 1], 2),
                          rango_m=f'{d[col].min():.2f}–{d[col].max():.2f}'))
        if nom != 'historico >4,5 m Corrientes':
            xs = np.linspace(d[col].min(), d[col].max(), 2)
            a.plot(xs, np.polyval(p, xs), c='#c0392b' if nom == '2026' else '#555555', lw=1.5)
    a.axhline(0, c='k', lw=.6); a.set_xlabel(f'{nombre} (m)'); a.grid(alpha=.3)
ax[0].set_ylabel('diferencia (cm)'); ax[0].legend(fontsize=8, loc='upper left')
fig.suptitle('Corrientes: diferencia contra la reconstrucción (Itá Corá + Humaitá) según el nivel', fontsize=11)
fig.tight_layout(); fig.savefig(OUT / 'desvio_vs_nivel.png', dpi=110)
T = pd.DataFrame(filas); T.to_csv(OUT / 'pendientes.csv', index=False)
act.round(3).to_csv(OUT / 'desvio_2026.csv')
print(T.to_string(index=False))
