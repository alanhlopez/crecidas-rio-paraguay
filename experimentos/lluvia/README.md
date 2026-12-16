# ¿La lluvia mejora las proyecciones? (etapa 1, diciembre de 2026)

**Resultado: no.** Las dos variantes de la proyección a 1–30 días quedaron descartadas con reglas fijadas antes de correrlas, y en el pico de temporada la lluvia tampoco mejoró. Nada de esto está en la página ni en la cadena diaria.

## Datos

- **CHIRPS v2.0 diaria a 0,25°** (CHC, UCSB), 1981 a la fecha. La versión final sale ~el 21 del mes siguiente; para los días posteriores se usa la **preliminar**, que sale 2 días después de cada bloque de 5 días. Columna `version` en cada CSV.
  - Se eligió v2 y no v3 (publicada en 2025) porque v3 no tiene preliminar diaria y da más lluvia que v2: **si v2 deja de actualizarse, hay que migrar todo a v3 (historia y preliminar) y repetir las pruebas; no mezclar versiones.**
  - Se descartó el recorte de la IRI (Columbia): no coincide con el CHC (2% de las celdas-día distintas, hasta 95 mm; ~1% en el total anual).
  - La preliminar difiere bastante de la final: en acumulados de 7 días ~20% (error medio absoluto) y es algo más seca; en 90 días, ~10%. Archivo `data/raw/lluvia/prelim_vs_final.csv` (2015–2026).
- **Zonas** (`zonas.py`, HydroBASINS nivel 7 + contorno de Paraguay de Natural Earth; `data/raw/lluvia/zonas.geojson`, mapa en `mapa_zonas.png`): cabecera norte (aguas arriba de Cáceres, Cuiabá y Rondonópolis), afluentes del sur del Pantanal (Taquari en Coxim, Miranda, Aquidauana), Pantanal (resto aguas arriba de Porto Murtinho, incluye la parte boliviana), Chaco paraguayo, Paraguay oriental aguas arriba de Asunción, Paraguay oriental aguas abajo de Asunción (se calcula, no entra al modelo), Paraná alto hasta Corrientes. Fuera: Pilcomayo y Bermejo en Argentina y Bolivia.
- Lluvia media por zona: promedio de celdas ponderado por la fracción de cada celda dentro de la zona y por cos(latitud) (`medias_zonas.py`).

## Sin trampa: qué lluvia "existía" cada día

- En la fecha t, la ventana termina en el último fin de bloque de 5 días con preliminar publicada (fin + 2 días ≤ t): 2 a 7 días de atraso.
- **Variante realista** (la que se evalúa): desde 2015, cada día de la ventana es final si ya estaba publicada en t (el 21 del mes siguiente) y preliminar si no. Antes de 2015 no hay preliminares archivadas y se usa la final (optimista).
- Entrenamiento con la final (es lo que queda en el archivo para fechas viejas).
- La anomalía es contra la media 1991–2020, como se pidió; para los primeros bloques eso usa años posteriores (filtración menor: solo la curva estacional).

## Experimento 1: v2 + 60 variables de lluvia — DESCARTADO

Variables: acumulados de 7, 15, 30, 60 y 90 días y sus anomalías en 6 zonas. Mismo backtest que v2 (bloques de 5 años, 1980–2026, entrenando solo con fechas anteriores), mismas fechas, mismos parámetros.

**Qué "v2" se usa acá (experimentos 1 y 2):** el v2 con la ANA del mismo día, como `bt_v2.csv`. Así no se puede emitir: la ANA llega con 1 o 2 días de atraso, y desde la corrección del 16/12/2026 el v2 que se emite la usa atrasada. La comparación v2 contra v2 + lluvia es pareja (las dos con la ANA al día), pero los errores absolutos de estas tablas son algo menores que los del v2 que se emite.

**Regla (fijada antes):** plazo principal 15 días; pasa si el MAE baja en subidas rápidas (d10 > 1 m al emitir) **y** en crecidas (≥ 4,5 m al emitir) en al menos 2 de los 3 últimos bloques, y en el total ninguna otra combinación plazo × situación empeora más de 2 cm.

**No pasó:** mejoró las dos situaciones a la vez en 1 de 3 bloques, y en subidas rápidas a 30 días empeoró 3,9 cm.

| Bloque | Situación (15 días) | n | v2 (cm) | con lluvia, realista (cm) |
|---|---|---|---|---|
| 2010–14 | crecida | 325 | 24,4 | 24,2 |
| 2010–14 | subida rápida | 64 | 50,8 | 51,8 |
| 2015–19 | crecida | 696 | 31,6 | 31,0 |
| 2015–19 | subida rápida | 75 | 76,1 | 73,2 |
| 2020–26 | crecida | 42 | 17,1 | 15,6 |
| 2020–26 | subida rápida | 117 | 52,7 | 56,7 |

En todo el backtest, a 15 días con todas las fechas, empeora 1,0 cm (IC 95% bootstrap de trozos de 90 días: +0,5 a +1,4). Tablas completas en `resultados/experimento1/`.

## Experimento 2: v2 + 3 variables de lluvia — NO PASÓ

Fijado antes de correrlo. Hipótesis: la lluvia ayuda a anticipar subidas que todavía no empezaron. Variables: anomalía de 15 días en Paraguay oriental aguas arriba de Asunción, de 30 días en los afluentes del sur y de 30 días aguas arriba de Porto Murtinho. Subida rápida medida en la **fecha proyectada** (el río sube > 1 m en los 10 días previos).

**Regla:** pasa si en el bloque 2020–26 baja el MAE a 15 días en esas subidas con el IC bootstrap (trozos de 90 días) sin incluir el cero, y si en el total (todas las fechas, cada plazo) no empeora más de 1 cm.

**No pasó:** en 2020–26 (132 fechas, 12 trozos de 90 días) el MAE a 15 días pasó de 133,3 a 137,5 cm (+4,2; IC −1,1 a +9,3). La condición del total sí se cumplió (peor caso +0,5 cm a 30 días). Con la lluvia final en vez de la preliminar habría dado −0,7 cm (IC −9,8 a +7,2): el error de la preliminar pesa. En todo el backtest, −0,8 cm (IC −3,6 a +1,7). Tablas en `resultados/experimento2/`.

Nota: todos los modelos subestiman muchísimo esas subidas (sesgo de −133 cm a 15 días): v2 casi no anticipa subidas que todavía no empezaron, con o sin lluvia.
Ese dato (error del v2 a 15 días en esas subidas, todo el backtest) se muestra en la página, en el texto de cautela de la proyección experimental. Hasta el 16/12/2026 salía de acá (`exportar_web.py`, 1,33 m con la ANA al día); desde la corrección sale del backtest con la ANA atrasada 1 día con la misma definición (`experimentos/correccion_ana/exportar_web.py` → `data/processed/corto_subidas_nuevas.csv`, 1,38 m).

## Pico de temporada (solo análisis)

El modelo original (logística El Niño + nivel de Asunción al 9/12, ~9% mejor que la frecuencia histórica con El Niño) no estaba en el repo; `pico_temporada.py` lo reimplementa (decisiones en el encabezado). Desde 1904 da una mejora de 10,4% (6 m) y 9,9% (7 m), coherente con el ~9%.

| 1981–2025 (45 temporadas) | > 6 m (11 temporadas) | > 7 m (8) |
|---|---|---|
| Base vs frecuencia con El Niño | 15,4% mejor (IC de la diferencia de Brier incluye el cero) | 12,3% mejor (incluye el cero) |
| (a) + anomalía oct–nov cabecera norte | 3,8% **peor** que la base | 6,0% peor |
| (b) + anomalía oct–nov aguas arriba de Murtinho | 1,9% peor | 5,1% peor |

Ninguna mejora, y los intervalos incluyen el cero. La lluvia de oct–nov está correlacionada 0,44 con el nivel al 9/12, que ya está en el modelo. Con 45 temporadas y 8–11 eventos la muestra no alcanza para concluir que la lluvia no sirva; sí alcanza para decir que no hay señal visible.

## Reproducir

Entorno aparte (`.venv-lluvia`, mismas versiones que `requirements.txt` + `xarray netCDF4 geopandas shapely pyogrio rasterio matplotlib pyarrow`). Desde la raíz, con `PYTHONPATH=experimentos/lluvia` para los últimos tres:

```
python experimentos/lluvia/descargar_chirps.py CARPETA          # ~3,7 GB bajados de a un año; quedan ~160 MB de recortes
python experimentos/lluvia/zonas.py hybas_sa_lev07_v1c.shp ne_50m_admin_0_countries.shp data/raw/lluvia/zonas.geojson mapa.png
python experimentos/lluvia/medias_zonas.py CARPETA data/raw/lluvia/zonas.geojson data/raw/lluvia APARTE
python experimentos/lluvia/backtest_lluvia.py data/raw/lluvia/prelim_vs_final.csv SALIDA     # ~4 min
python experimentos/lluvia/evaluar.py SALIDA/bt_lluvia.csv experimentos/lluvia/resultados/experimento1
python experimentos/lluvia/experimento2.py data/raw/lluvia/prelim_vs_final.csv SALIDA        # ~3 min
python experimentos/lluvia/pico_temporada.py data/raw/lluvia/prelim_vs_final.csv experimentos/lluvia/resultados/pico_temporada
```

El v2 recalculado acá difiere en promedio 2,3 cm del `bt_v2.csv` publicado (datos de la ANA corregidos desde entonces y otra máquina); la comparación es pareja porque v2 y v2 + lluvia salen de la misma corrida.
