"""Pasa a la página el error del v2 en subidas que ocurren después de emitir (dato del experimento 2, sin escribirlo a mano).

Lee resultados/experimento2/metricas_experimento2.csv (todo el backtest 1980–2026, v2, subida rápida medida en la fecha
proyectada: el río sube > 1 m en los 10 días previos a esa fecha) y escribe data/processed/corto_subidas_nuevas.csv
(archivo estático: no lo regenera la cadena diaria; la cadena solo lo copia a web/data/).
Uso: python experimentos/lluvia/exportar_web.py
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
M = pd.read_csv(ROOT / 'experimentos/lluvia/resultados/experimento2/metricas_experimento2.csv')
m = M[(M.alcance == 'todo el backtest') & (M.situacion == 'subida rápida (fecha proyectada)')]
out = pd.DataFrame({'horizonte_dias': m.h, 'fechas': m.n, 'error_medio_m': (m.mae_v2_cm / 100).round(2),
                    'sesgo_m': (m.sesgo_v2_cm / 100).round(2), 'periodo': '1980–2026',
                    'fuente': 'experimentos/lluvia/resultados/experimento2/metricas_experimento2.csv (v2)'})
out.to_csv(ROOT / 'data/processed/corto_subidas_nuevas.csv', index=False)
print(out.to_string(index=False))
