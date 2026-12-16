# Error en crecidas, backtest 1980–2026 (`crecidas_1980_2026.py` → `crecidas_1980_2026.csv`)

**Pregunta:** cuando el río ya está alto y subiendo, ¿el v2 se equivoca menos que suponer que el río queda igual (persistencia)?

- **Corte "crecidas":** al emitir, nivel de Asunción > 5 m y subida de 10 días > 0,5 m (el mismo umbral de "subida" de los rangos).
- **Datos:** todas las emisiones del backtest por bloques de la Fase 1, en `experimentos/fase1/resultados_bt_fase1.csv`.
  **Ese archivo no está en el repo** (está en `.gitignore`). Se genera con
  `PYTHONPATH=scripts python experimentos/fase1/backtest_fase1.py experimentos/fase1/resultados_bt_fase1.csv` (~30–40 min).
  Modelo: v2 con las estaciones de la ANA atrasadas como llegan (columna `base`: 1 día; Porto Murtinho, 2). No es el v2 de
  `bt_v2.csv` (ANA del mismo día). Con el backtest de referencia de la página desde el 16/12/2026 (`data/processed/bt_v2_ana1.csv`,
  todas atrasadas 1 día) da lo mismo a 30 días: 0,79 m contra 0,90 m en 406 fechas, IC 95% de la diferencia −0,34 a +0,10
  (`experimentos/correccion_ana/numeros_web.py`). La página toma ese.
- **Métricas:** error medio absoluto (MAE, la que usa la página) y raíz del error cuadrático medio (RMSE), en m.
- **Intervalo:** de la diferencia v2 − persistencia, por bootstrap de años (las fechas de una misma crecida no son
  independientes): 10.000 remuestreos con reposición, semilla fija. Diferencia negativa = el v2 se equivoca menos.

RMSE:

| Plazo | Fechas | Años | v2 | Persistencia | Diferencia | IC 90% | IC 95% |
|---|---|---|---|---|---|---|---|
| 7 d | 408 | 20 | 0,208 | 0,430 | −0,222 | −0,268 a −0,177 | −0,278 a −0,169 |
| 15 d | 407 | 19 | 0,513 | 0,748 | −0,235 | −0,356 a −0,120 | −0,374 a −0,101 |
| 30 d | 406 | 19 | 1,087 | 1,128 | −0,041 | −0,300 a +0,197 | −0,345 a +0,234 |

Error medio absoluto (MAE):

| Plazo | Fechas | Años | v2 | Persistencia | Diferencia | IC 95% | v2 mejor en |
|---|---|---|---|---|---|---|---|
| 7 d | 408 | 20 | 0,147 | 0,354 | −0,207 | −0,258 a −0,153 | 100% de los remuestreos |
| 15 d | 407 | 19 | 0,371 | 0,605 | −0,234 | −0,362 a −0,116 | 100% |
| 30 d | 406 | 19 | 0,793 | 0,901 | −0,108 | −0,354 a +0,109 | 83% |

**Lectura:** a 7 y 15 días el v2 es claramente mejor que la persistencia en crecidas. A 30 días no se distingue: el
intervalo cruza el 0 con las dos métricas (el v2 sale mejor en el 62% de los remuestreos con RMSE y en el 83% con MAE). Con pocos años (por ejemplo, solo 2016–2025: 3 años
con crecidas) el resultado a 30 días puede salir a favor o en contra; no alcanza para concluir.

Uso: `python experimentos/fase1/crecidas_1980_2026.py`
