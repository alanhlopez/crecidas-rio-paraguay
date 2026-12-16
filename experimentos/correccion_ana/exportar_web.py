"""Archivos estáticos de la página que salen del backtest de referencia (corrección del 16/12/2026):
  - data/processed/corto_metricas.csv y corto_prueba.csv: emitir_v2.errores_backtest() con bt_v2_ana1.csv (ANA atrasada 1 día);
  - data/processed/corto_subidas_nuevas.csv: error del v2 cuando la subida empieza después de emitir (el río sube > 1 m en los
    10 días previos a la FECHA PROYECTADA, definición del experimento 2 de experimentos/lluvia/), ahora con bt_v2_ana1.csv.
    Antes salía de experimentos/lluvia/exportar_web.py (v2 con la ANA del mismo día).
No toca la proyección central, los rangos ni las proyecciones guardadas.
Uso: python experimentos/correccion_ana/exportar_web.py
"""
import sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'scripts'))
from modelo.emitir_v2 import BT_REF, errores_backtest
from modelo.proy_corto_v2 import construir
from pipeline.rutas import PROC

eb = errores_backtest()
eb['MET'].to_csv(PROC / 'corto_metricas.csv', index=False); eb['BV'].to_csv(PROC / 'corto_prueba.csv', index=False)
B = pd.read_csv(BT_REF, parse_dates=['fecha']); fill = construir()['fill']
B['d10_obj'] = B.real.values - fill.reindex(B.fecha + pd.to_timedelta(B.h - 10, unit='D')).values
filas = []
for h in [1, 3, 7, 15, 30]:
    s = B[(B.d10_obj > 1.0) & (B.h == h)]; e = s['base+aguas arriba'] - s.real
    filas.append(dict(horizonte_dias=h, fechas=len(s), error_medio_m=round(e.abs().mean(), 2), sesgo_m=round(e.mean(), 2),
                      periodo=f'{B.fecha.min().year}–{B.fecha.max().year}', fuente=f'{BT_REF.relative_to(ROOT)} (v2, ANA atrasada 1 día)'))
out = pd.DataFrame(filas); out.to_csv(PROC / 'corto_subidas_nuevas.csv', index=False)
print(out.to_string(index=False))
print(eb['MET'][eb['MET'].regimen.str.startswith('subida rápida')].to_string(index=False))
