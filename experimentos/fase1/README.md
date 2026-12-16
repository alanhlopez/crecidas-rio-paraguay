# Fase 1: revisión del modelo de proyección a 1–30 días (13/12/2026)

Nada de esto cambia el modelo publicado. Bloques de 5 años 1980–2026, entrenando solo con fechas anteriores a cada bloque;
IC 95% por bootstrap de **años** de emisión. Archivos: `backtest_fase1.py` → `resultados_bt_fase1.csv` (~35 min),
`evaluar_fase1.py` → `resultados/` (mae.csv, sesgo.csv, cobertura.csv), `seguimiento_2026.py` → `seguimiento_2026.csv`.

## Línea base honesta
v2 con la ANA atrasada como llega (1 día; Porto Murtinho, 2). Respecto del v2 con la ANA del mismo día (columna `v2`, como
`bt_v2.csv`; así no se puede emitir, porque la ANA llega con 1 o 2 días de atraso), empeora poco: a 7 días +0,6 cm en todas
las fechas y +2,3 cm en subida rápida (IC +0,9 a +3,6). **Todo lo demás se compara contra esta.**
Las emisiones diarias publicadas no usaron ninguna de las dos hasta el 15/12: del 10 al 15/12 salieron con las 9 estaciones
de la ANA vacías (corrección del 16/12/2026, `experimentos/correccion_ana/`). Desde el 16/12 cada estación entra con su atraso
medido (hoy, 1 día en todas), que es casi esta línea base.

## Error medio (MAE, cm) contra la línea base
| Variante | Todas, 15 d | Subida rápida, 7 d | Subida rápida, 15 d | Bajada, 30 d | Veredicto |
|---|---|---|---|---|---|
| Aceleración (cambio de la tasa a 3 y 7 días) | −0,1 [−0,3; +0,1] | −0,2 [−0,9; +0,5] | −1,4 [−2,8; −0,0] | −0,1 [−2,0; +1,7] | No mejora (a 30 d en subida rápida, +1,0) |
| Corrientes ANA + INA (remanso, repetida) | −0,2 [−0,5; +0,2] | −0,7 [−1,9; +0,6] | −1,1 [−4,1; +2,6] | −1,4 [−3,5; +0,8] | No mejora: todos los IC incluyen el cero |
| Mediana de LightGBM (q50) en vez de la media | −1,8 [−2,6; −1,2] | 0,0 [−2,2; +2,6] | −2,0 [−6,3; +2,6] | −10,7 [−17,4; −4,8] | Mejora en bajadas y en total; en subidas, igual |

Más de 7 m: desde 1980 solo 6 crecidas los pasaron (1982, 1988, 1992, 1997, 2015, 2019): no se reportan métricas.

## Sesgo (predicción − real) de la línea base
| Caso | 3 d | 7 d | 15 d | 30 d |
|---|---|---|---|---|
| Ya venía subiendo (d10 > 1 m al emitir), 34 años | −2,8 | −6,4 | −11,9 | −5,9 |
| La subida empieza después (d10 ≤ 1 m al emitir; sube > 1 m en los 10 días previos a la fecha proyectada) | −20,7 | −65,2 | −140,7 | −159,8 |

El segundo caso no se puede corregir: la condición depende del futuro y al emitir no se sabe si se va a cumplir.

## Rangos (fechas de prueba desde 1990; calibrados solo con bloques anteriores)
Cobertura del rango 5–95 (debería ser 90%) / ancho medio:
| Situación al emitir | Plazo | Actual | Por régimen | LightGBM cuantiles |
|---|---|---|---|---|
| Subida (d10 > 0,5) | 7 d | 83% / 88 cm | 81% / 81 cm | 72% / 72 cm |
| Subida | 15 d | 85% / 221 cm | 81% / 179 cm | 68% / 140 cm |
| Estable | 7 d | 94% / 87 cm | 86% / 58 cm | 81% / 46 cm |
| Bajada | 15 d | 94% / 222 cm | 91% / 193 cm | 74% / 117 cm |
Ningún método llega a 90% en subidas; los cuantiles de LightGBM quedan angostos en todas las situaciones. Por bloque, la
cobertura por régimen en subidas a 7 días va de 75% (2020–26) a 86% (2010–14): no es solo el último bloque.

## Seguimiento de esta crecida (caso aparte, no regla)
10 emisiones del v2 del 3 al 12/12 (4 registradas o publicadas, 6 reemitidas con los datos de hoy). Ojo: no describen al v2
corregido. Las 6 reemitidas (3–7 y 9/12) usaron la ANA del mismo día, que ese día todavía no existía; las registradas del 10
al 12/12 salieron con la ANA vacía; solo la publicada del 8/12 tuvo la ANA como llegaba. Sesgo contra lo observado:
−0,18 m a 3 días (8 casos), −0,52 m a 7 días (4), −0,84 m a 10 días (1); dentro del rango 5–95: 75% a 3 días y 50% a 7 días.
En el backtest, en la misma situación, el sesgo a 7 días es −6 cm: esta crecida sube más sostenido de lo que el modelo vio.

## Calibración de rangos en subidas (regla fijada antes; `calibrar_subidas.py`)
Línea central q50. En subidas se elige el nivel de cola con la cobertura que habría tenido en los bloques anteriores; el
bloque de prueba no interviene. Rango amplio (meta 90%), cobertura nominal → calibrada, 1990–2026:
1 d 84 → 93% · 3 d 83 → 94% · 7 d 80 → 92% · 15 d 81 → 90% · 30 d 81 → 86%. Más ancho: a 7 días ~114 cm.
Por bloque, a 7 días: 94, 99, 91, 95, 94, 91 y **87% (2020–26)**; a 15 días el peor es 82% (2015–19). Estable y bajada,
sin calibrar: 85–90%. Tabla completa en `resultados/calibracion_subidas.csv`.

## Candidato en paralelo (desde el 13/12/2026)
`scripts/modelo/candidato.py`: q50 + estos rangos, con la ANA atrasada. Se guarda cada día en `data/forecasts_candidato/`
y no se publica. Reemplaza al v2 solo si mejora en la validación por bloques y en el seguimiento de esta crecida.

## Regla para pasar el candidato a la web (escrita el 14/12/2026, antes de que se cumpla)
- **Cuándo:** el día en que el promedio de 7 días del cambio diario de Asunción (`media7_cm` de `delta_diario.csv`, el de
  "¿Cuánto sube por día?") pase a negativo, es decir, cuando empiece la bajada.
- **Condición:** que en el seguimiento de esta crecida el candidato no haya sido peor que el v2 en las emisiones
  originales cumplidas. Cómo se mide (definido acá, antes de ver los datos): pares (fecha de emisión, plazo) en que existen
  la proyección guardada del candidato (`data/forecasts_candidato/`) y la del v2 (`data/forecasts/`), las dos emitidas ese
  día y con el nivel observado; error medio absoluto del candidato ≤ el del v2, en todos los plazos juntos. Se informa
  también por plazo (1, 3, 7, 15, 30), sin que eso cambie la decisión.
- **Ese día:** la línea central de la proyección diaria pasa a ser la mediana del candidato y en el método se agrega:
  "Desde el [fecha], la línea central usa la mediana (validación por bloques: mejora en bajadas, igual en subidas)".
  Las proyecciones ya emitidas (data/forecasts/, la publicada del 8/12) no se tocan.
- **Si no se cumple la condición:** sigue el v2 y se vuelve a mirar con más emisiones; no se ajusta nada para que pase.
- **Nota (16/12/2026, sin cambiar la regla de arriba):** por la corrección de la ANA, las emisiones del v2 hasta el 15/12
  salieron con las estaciones de aguas arriba vacías. Para la condición, en esas fechas el candidato se compara contra el v2
  recalculado (`data/forecasts_recalculadas/`) y desde el 16/12 contra las emitidas (`data/forecasts/`). Mismas fechas y
  plazos para los dos. El seguimiento público no cambia: sigue usando las emitidas.
- **Rangos (decidido el 14/12/2026):** al cambiar la línea, los rangos pasan a ser los del candidato: calibrados alrededor
  de la mediana con la misma regla fijada de antemano (`calibrar_subidas.py`, `candidato_rangos.csv`). El día del cambio,
  antes de publicar, se muestra su cobertura por bloque (`resultados/calibracion_subidas.csv`) y la leyenda pasa a decir la
  cobertura de esos rangos.
