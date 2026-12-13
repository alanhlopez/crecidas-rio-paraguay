"""Rangos del candidato en paralelo (q50 + rangos por situación, subidas calibradas): cuantiles del error real − q50 del
backtest de la Fase 1, con TODOS los bloques (es lo que se sabe hoy), por situación al emitir y plazo (1, 3, 7, 15, 30 días).
Subida: nivel de cola elegido con la misma regla fijada en calibrar_subidas.py (k = después del último bloque).
Escribe data/processed/candidato_rangos.csv (archivo estático: lo lee modelo/candidato.py cada día).
Uso: python experimentos/fase1/rangos_candidato.py resultados_bt_fase1.csv SALIDA.csv [COLUMNA_CENTRAL]   (q50 por defecto)
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, 'experimentos/fase1')
from calibrar_subidas import TAU_AMPLIO, TAU_CENTRAL, bloque, elegir  # noqa: E402

COL = sys.argv[3] if len(sys.argv) > 3 else 'q50'
B = pd.read_csv(sys.argv[1], parse_dates=['fecha'], usecols=['fecha', 'h', 'd10', 'real', COL])
B['bl'] = B.fecha.map(bloque); B['e'] = B.real - B[COL]
B['reg'] = np.where(B.d10 > 0.5, 'subida', np.where(B.d10 < -0.5, 'bajada', 'estable'))
R = []
for (h, reg), S in B.groupby(['h', 'reg']):
    ta = elegir(S, 9999, TAU_AMPLIO, .90) if reg == 'subida' else .05
    tc = elegir(S, 9999, TAU_CENTRAL, .60) if reg == 'subida' else .20
    R.append(dict(situacion=reg, horizonte_dias=h, tau_amplio=ta, tau_central=tc, n=len(S),
                  e_p05=round(S.e.quantile(ta), 3), e_p20=round(S.e.quantile(tc), 3), e_p80=round(S.e.quantile(1 - tc), 3), e_p95=round(S.e.quantile(1 - ta), 3)))
R = pd.DataFrame(R); R.to_csv(sys.argv[2], index=False); print(R.to_string(index=False))
