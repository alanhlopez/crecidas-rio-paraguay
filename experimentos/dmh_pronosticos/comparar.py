"""Seguimiento INTERNO: pronósticos de la DMH vs nuestra proyección vs lo observado, en Asunción.
- DMH: data/raw/dmh_pronosticos/pronosticos.csv (boletín semanal +7/+14 días, ±20 cm; informe de crecidas +7 días con rango).
- Nuestra proyección: solo emisiones ORIGINALES (data/processed/registro_eval.csv: la publicada del 8/12 y las guardadas el día
  de emisión), emitidas con datos del mismo día que el pronóstico de la DMH, para la misma fecha objetivo. Si no hay una
  emisión nuestra de ese día, queda vacía (el registro diario empezó el 10/12).
- Observado: DMH, Asunción.
No se muestra en la web. Uso: python experimentos/dmh_pronosticos/comparar.py (desde la raíz)
"""
import pandas as pd

D = pd.read_csv('data/raw/dmh_pronosticos/pronosticos.csv', parse_dates=['datos_al', 'fecha_objetivo'])
D = D[D.estacion == 'Asunción']
E = pd.read_csv('data/processed/registro_eval.csv', parse_dates=['emision', 'fecha_objetivo'])
O = pd.read_csv('data/raw/asuncion/nivel_rio_asuncion_1904_2026.csv', parse_dates=['fecha']).drop_duplicates('fecha', keep='last').set_index('fecha').nivel_m
filas = []
for _, d in D.iterrows():
    e = E[(E.emision == d.datos_al) & (E.fecha_objetivo == d.fecha_objetivo)]
    e = e.iloc[0] if len(e) else None; o = O.get(d.fecha_objetivo)
    filas.append(dict(documento=d.documento, tipo=d.tipo, datos_al=d.datos_al.date(), fecha_objetivo=d.fecha_objetivo.date(), plazo_dias=(d.fecha_objetivo - d.datos_al).days,
                      dmh_m=d.nivel_pronosticado_m, dmh_rango=f'{d.rango_min_m:.2f}–{d.rango_max_m:.2f}',
                      nuestro_m=None if e is None else e.prediccion_m, nuestro_5_95=None if e is None else f'{e.p05:.2f}–{e.p95:.2f}',
                      observado_m=None if o is None or pd.isna(o) else o))
F = pd.DataFrame(filas)
F['error_dmh_m'] = (F.dmh_m - F.observado_m).round(2); F['error_nuestro_m'] = (F.nuestro_m - F.observado_m).round(2)
F.to_csv('experimentos/dmh_pronosticos/comparacion_asuncion.csv', index=False)
print(F.to_string(index=False))
