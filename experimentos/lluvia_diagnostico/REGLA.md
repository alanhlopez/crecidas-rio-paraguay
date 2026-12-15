# Regla de la prueba de lluvia pronosticada en el modelo (ETAPA 2) — fijada el 15/12/2026, ANTES de cualquier prueba

Nada se corre hasta después de la crecida 2026-27 y con OK del usuario. Esta regla no se cambia mirando resultados.

## Variable
- Lluvia pronosticada de 1 a 10 días (CHIRPS3-GEFS, acumulado `10_day`) promediada en la **cuenca incremental Porto Murtinho →
  Asunción**, de la **emisión disponible en cada fecha de emisión del modelo** (la del mismo día solo si ya estaba publicada a la
  hora de corrida del pipeline; si no, la anterior). Nunca lluvia observada posterior ni emisiones que todavía no existían.

## Prueba
- Mismo backtest por bloques del v2 (entrenando solo con fechas anteriores a cada bloque), mismos parámetros, mismas fechas.
  Referencia: v2 con la ANA atrasada como llega. Solo fechas con pronóstico archivado: 2001–2019 y 2021–2026 (2020 no existe).
- Métrica: raíz del error cuadrático medio (RMSE).
- "Crecidas": al emitir, nivel de Asunción > 5 m y subida de 10 días > 0,5 m.

## Se adopta solo si
- baja el RMSE en crecidas **a 7 días y a 15 días en al menos 3 cm cada uno**,
- **en la prueba completa Y en 2021–2026 por separado** (2001–2019 son pronósticos recalculados —reforecasts GEFSv12— y salen
  optimistas: 2021–2026 es lo que se vio en tiempo real).
- Si no cumple las cuatro condiciones, se descarta. No hay "casi pasa".

## Aunque pase
- **No reemplaza el modelo publicado durante una crecida.** Corre en paralelo como cualquier candidato y sigue la regla de
  producción (validación por bloques + seguimiento), con la comparación mostrada antes.
