"""¿Cambia la pendiente del agua entre Asunción y Villeta con el nivel? (22/12/2026, evaluación interna)
Sin la cota del cero de Villeta no se puede calcular la pendiente absoluta: Δ superficie = (Z_asu − Z_vil) + (H_asu − H_vil), con
Z desconocidos. Pero (Z_asu − Z_vil) es fijo (si ninguna regla cambió de cero), así que la VARIACIÓN de (H_asu − H_vil) entre
fechas es la variación del desnivel, y dividida por la distancia por el río (31,8 km, distancias_rio.py) es la variación de la
pendiente. Lecturas del mismo día; Villeta: ANA (serie histórica) y DMH."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
import numpy as np, pandas as pd
from pipeline.rutas import ASU
D_KM = 31.8
a = pd.read_csv(ASU, parse_dates=['fecha']).groupby('fecha').nivel_m.last()
v = pd.read_csv(ROOT / 'data/raw/estaciones/67700000_Villeta.csv', parse_dates=['fecha'])
fu = v.groupby('fecha').fuente.first(); v = v.groupby('fecha').nivel_cm.mean() / 100
d = pd.DataFrame({'asu': a, 'vil': v, 'fuente': fu}).dropna(subset=['asu', 'vil'])
d['dif'] = d.asu - d.vil
print(f"días con las dos lecturas: {len(d)} ({d.index.min().date()}–{d.index.max().date()}); fuentes Villeta: {d.fuente.value_counts().to_dict()}")
# estabilidad del cero: mediana de la diferencia por década con el río en aguas medias (2–4 m en Asunción)
med = d[(d.asu > 2) & (d.asu < 4)].groupby(d[(d.asu > 2) & (d.asu < 4)].index.year // 10 * 10).dif.median().round(2)
print('mediana de Asunción − Villeta con Asunción entre 2 y 4 m, por década:', med.to_dict())
d['tramo'] = pd.cut(d.asu, [-2, 0, 2, 4, 5, 6, 7, 8, 9.5])
t = d.groupby('tramo', observed=True).agg(dias=('dif', 'size'), anios=('dif', lambda s: s.index.year.nunique()), dif_mediana=('dif', 'median'), p10=('dif', lambda s: s.quantile(.1)), p90=('dif', lambda s: s.quantile(.9)))
base = t.loc[t.index[2], 'dif_mediana']   # tramo 2–4 m
t['cambio_desnivel_m'] = (t.dif_mediana - base).round(2); t['cambio_pendiente_cm_km'] = (100 * t.cambio_desnivel_m / D_KM).round(1)
print(t.round(2).to_string())
alto = d[d.asu > 7]
print(f"\ncon Asunción > 7 m: {len(alto)} días, años {sorted(set(alto.index.year))}")
print(alto.groupby(alto.index.year).dif.agg(['size', 'median', 'min', 'max']).round(2).to_string())
print('\n2026, últimos días:'); print(d.tail(10)[['asu', 'vil', 'dif', 'fuente']].to_string())
