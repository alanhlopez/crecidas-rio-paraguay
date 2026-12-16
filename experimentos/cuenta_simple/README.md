# Cuenta simple: "nivel de hoy + subida media de los últimos 7 (o 3) días × plazo" (14/12/2026)

`backtest_cuenta_simple.py`, mismas fechas y plazos que el backtest por bloques de la Fase 1 (1980–2026); IC 95% por
bootstrap de crecidas (fechas fuera de crecida agrupadas por año). La cuenta simple no se entrena.

**En el backtest pierde contra el v2 en todas las situaciones y plazos** (error medio, cm; diferencia contra v2 e IC).
"v2" es la columna `v2` del backtest de la Fase 1: v2 con la ANA del mismo día, como `bt_v2.csv`. Así no se puede emitir (la
ANA llega con atraso); el v2 que se emite desde el 16/12/2026 la usa atrasada y en el backtest se equivoca unos cm más
(`experimentos/fase1/README.md`, línea base). En el script la columna se llama "v2 publicado"; no es lo que se publicó.

| Situación al emitir | Plazo | v2 | Candidato (q50) | Simple 7 d | Simple 3 d | Simple 7 d − v2 |
|---|---|---|---|---|---|---|
| Subida | 3 d | 8,4 | 8,5 | 15,6 | 12,7 | +7,2 [+5,8; +8,6] |
| Subida | 7 d | 21,2 | 21,8 | 41,6 | 37,0 | +20,4 [+16,3; +24,6] |
| Subida | 15 d | 48,5 | 48,2 | 107,6 | 100,2 | +59,1 [+47,8; +71,4] |
| Estable | 7 d | 13,6 | 13,2 | 15,8 | 15,5 | +2,2 [+1,7; +2,7] |
| Bajada | 7 d | 18,2 | 16,9 | 27,4 | 24,4 | +9,2 [+6,1; +12,3] |

**En los 10 días antes de cada pico** (35 picos) se pasa de largo, como se esperaba: sesgo +27 cm a 7 días y +91 cm a
15 días (simple 7 d); el v2, −5 y −2 cm.

**En esta crecida** (emisiones originales, al 14/12; las del v2 del 10 al 14/12 salieron con las estaciones de la ANA vacías,
corrección del 16/12/2026, así que no describen al v2 corregido): a 1 día, v2 −0,07 m y simple −0,03 m (5 casos); a 3 días, v2 −0,32 m y
simple 7 d −0,09 m (3 casos). Mientras el río sube parejo la cuenta simple acierta más; el backtest dice que lo paga cuando la
subida se frena. Son pocos casos de una sola crecida: no es evidencia para cambiar nada. `seguimiento_2026.csv` se
actualiza corriendo de nuevo el script.
