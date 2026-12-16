# Crecidas del río Paraguay en Asunción

Dashboard de datos públicos sobre las crecidas del río Paraguay en Asunción (1904–hoy): comparación con grandes crecidas, efecto de El Niño, escenarios por años parecidos, estado de la cuenca (Mato Grosso → confluencia con el Paraná), proyección experimental a 3–30 días y mapa de zonas bajas.

**Link:** https://alanhlopez.github.io/crecidas-rio-paraguay/ — se publica sola después de cada corrida de `actualizar` (cada 2 horas, de 6 a 22 h de Paraguay), vía `.github/workflows/pages.yml`.

Análisis de datos hecho por no especialistas. No reemplaza los avisos de la DMH, la SEN ni la Municipalidad.

## Cómo funciona

### Cada cuánto se actualiza

El workflow `actualizar` (`.github/workflows/actualizar.yml`) corre 9 veces por día, cada 2 horas: 6:17, 8:17, 10:17, 12:17, 14:17, 16:17, 18:17, 20:17 y 22:17 de Paraguay. Son muchas corridas porque la DMH no publica a horario fijo.

**Quién lo dispara:** un trabajo de [cron-job.org](https://cron-job.org) que llama a la API de GitHub (`workflow_dispatch`) con un token *fine-grained* con permiso solo de Actions en este repo. **El token vence el 11/12/2027**: hay que renovarlo y cargarlo en los dos trabajos de cron-job.org antes de esa fecha. El cron propio de GitHub queda de respaldo: en diciembre de 2026 casi nunca se disparó (en sus primeras 24 horas se disparó 1 vez de 7, unas 7 horas tarde). Si el disparador externo y el cron coinciden, las corridas se ponen en fila y la segunda no hace commit si no hay datos nuevos.

Cada corrida:

1. **Descarga.** DMH: Asunción y otras 10 estaciones de Paraguay, revisando los últimos 7 días por si hubo correcciones. ANA: las 9 estaciones de Brasil que usa el modelo, solo días completos (hora de Brasil), también revisando 7 días.
2. **Recalcula.** Crecidas y crecida en curso, trayectorias, máximos anuales, escenarios por años parecidos y estado de la cuenca (percentil de cada estación contra todos los años).
3. **Proyección congelada del 8/12/2026** (la publicada en X): solo se le agrega el nivel real de cada día; nunca se modifica.
4. **Proyección diaria.** Cuando llega un dato nuevo de Asunción, emite una sola proyección para esa fecha en `data/forecasts/AAAA-MM-DD.json`, con la máquina y las versiones con que se calculó; nunca se sobrescribe. Compara las proyecciones guardadas contra lo que pasó a 1, 3, 7, 15 y 30 días (tabla "¿cuánto está acertando?").
5. **Textos.** Pone las fechas de actualización y comprueba que sigan siendo ciertas las 8 frases de `web/index.html` que dependen de los datos (`data-afirma`, condiciones en `pipeline/estado.py`).
6. **Publicación.** Hace commit solo si cambió algo. Al terminar bien, el workflow `pages` publica `web/` en GitHub Pages (GitHub puede tardar hasta ~10 minutos más en mostrar los datos nuevos).

### Si algo falla

- **Una fuente no responde:** se sigue con los datos anteriores, queda un aviso en la corrida y se reintenta 2 horas después.
- **La cadena falla:** no se publica nada y la página queda como estaba; la próxima corrida (2 horas después) lo vuelve a intentar.
- **Aviso diario** (`resumen-diario`, 23:40 de Paraguay; también lo dispara cron-job.org, con el cron de GitHub de respaldo): abre un solo *issue* (llega por mail) si fallaron todas las corridas del día, si falló la última publicación de la página o si el último dato de Asunción tiene 2 días o más (la DMH publicó todos los días desde 2024). Si todo anduvo, no manda nada. Para no recibir además un mail por cada corrida fallida: GitHub → Settings → Notifications → System → Actions.
- **Una frase deja de ser cierta:** la página la marca "(dato a revisar)" y se abre un *issue* en el repo (llega por mail). Hay que reescribirla a mano.
- **Una estación de Brasil viene atrasada:** la página lo dice debajo de la proyección diaria.

### Lo que no se actualiza solo (a propósito)

- El backtest, las bandas y la calibración se corren a mano, solo si se cambia el método, y mostrando el antes y el después (ver "Archivos estáticos").
- El modelo se reentrena cada día con los datos nuevos, pero con el mismo método y la misma configuración. Cambiar el método requiere backtest.
- El workflow `reemitir` (manual) recalcula la proyección de una fecha pasada para comprobar que sale igual; no reemplaza nada publicado.
- Las proyecciones se emiten siempre en GitHub (Linux): el modelo da resultados distintos según la plataforma y las versiones de las librerías (hasta ~20 cm a 15 días). La del 10/12/2026 se emitió en una Mac.

### Detalles

- Si cambiás un `.js` o el CSS, subí el número `?v=` en `index.html` para que los navegadores no sigan usando la versión vieja.
- Si corrés la cadena en una Mac, no subas la diferencia de 1 cm en `cuenca_series.csv`: es redondeo de la plataforma; vale la versión que calcula GitHub.
- GitHub apaga los workflows programados si el repo pasa 60 días sin actividad; mientras la DMH publique, los commits automáticos lo evitan. Eso solo afecta al cron de respaldo: el disparador externo (`workflow_dispatch`) sigue andando.
- La publicación (`pages`) fallaba a veces con «No artifacts named "github-pages"» (la API no veía todavía el paquete recién subido). Desde el 11/12/2026 sube y publica en dos trabajos separados. Si vuelve a pasar: no sirve *Re-run* (encuentra dos paquetes); hay que lanzar `pages` de nuevo (Actions → pages → Run workflow).
- **Reproducir: la emisión oficial es la de GitHub Actions (Linux).** En otra plataforma, con los mismos datos y las mismas versiones de las librerías, puede diferir: hasta 17 cm en la prueba del 16/12/2026 (macOS contra la emitida). Cada proyección de `data/forecasts/` guarda el sha256 de cada archivo que usó (`archivos_entrada`), y cada corrida en que cambian los datos crudos agrega una línea a `data/entradas/registro.jsonl` con la huella de todos (la fecha de descarga de una versión es la primera corrida en que aparece). El backtest deja `<salida>.entradas.json` al lado. El `bt_v2.csv` publicado es anterior a esto: el v2 recalculado hoy difiere ~2,3 cm en promedio y no se puede saber cuánto es por datos y cuánto por máquina.
- **Corrientes (Paraná):** ANA 68100000 hasta el 17/5/2024 y, desde ahí, Prefectura Naval Argentina vía INA (`data/raw/ina/`, `pipeline/descargar_ina.py`; misma escala que la ANA). Hasta el 11/12/2026 ese tramo era una reconstrucción con Itá Corá y Humaitá (error medio 31 cm); ahora solo rellena días pasados sin dato. Ver `experimentos/corrientes/README.md`.
- **Fuentes secundarias, una vez por día y sin bloquear la cadena:** INA (desde las 14:00; una consulta para las 10 series) y Lumajava (desde las 8:00; portada con las 39 estaciones + páginas de las 18 que no tienen otra fuente, en `data/raw/lumajava/`). `pipeline/control_lumajava.py` compara Lumajava con DMH, ANA e INA y marca filas `repetido`/`salto` (`data/processed/lumajava_*.csv`). Si fallan, el resumen de la corrida dice `ina: AVISO` o `lumajava: AVISO`.
- **Estaciones automáticas de la DMH** (`pipeline/descargar_dmh_automaticas.py`, desde el 13/12/2026): la página solo muestra la última lectura y no publica historia, así que cada corrida guarda lo que muestra en `data/raw/dmh_automaticas/lecturas.csv` (Jejuí en Liberación, Aguaray, Ypané en la RN 3, Tebicuary, Ypacaraí y otras). No entra al modelo ni a la página todavía; si falla, la cadena sigue (`dmh_automaticas: AVISO`).
- **Planilla de la ANNP** (`pipeline/descargar_annp.py`, desde el 14/12/2026): "Nivel de los Ríos", lectura de las 07:15, en PDF en Google Drive (índice en annp.gov.py, desde el 2/1/2025). Es la que republica la DMH (mismos valores en las estaciones de Paraguay) y trae además Coímbra, San Antonio (Cuiabá), Río Yguazú, Pdte. Franco y Capanema. Se guarda en `data/raw/annp/niveles.csv` (los PDF quedan solo en la copia local); la variación viene sin signo. No se usa todavía. Los anuarios hidrográficos de la ANNP 2024 y 2025 no mencionan cambios de regla en Bahía Negra (Paso de Patria no está en su red); los de 2021 y 2022 no tienen link en la página y el de 2023 no figura.
- **Pronósticos de la DMH** (`pipeline/descargar_dmh_pronosticos.py`): boletín hidrológico semanal e informes de crecidas, en `data/raw/dmh_pronosticos/`. Necesita `pdftotext` (poppler).
- **Lluvia (CHIRPS):** probada en diciembre de 2026 y descartada (ver `experimentos/lluvia/README.md`). Si se vuelve a usar: es CHIRPS v2.0; si v2 deja de actualizarse, migrar todo a v3 (historia y preliminar) y repetir el backtest, sin mezclar versiones.

## Estructura

```
data/raw/asuncion/      Nivel diario del Puerto de Asunción (DMH 2000086218), 1904–hoy
data/raw/estaciones/    Estaciones de la ANA (Brasil) y estaciones paraguayas (ANA hasta 2024 + DMH desde abr-2024). <código ANA>_<nombre>.csv
data/raw/parana/        Estaciones DMH del Paraná y la confluencia + Corrientes extendida (ver docs/LEEME_parana.txt)
data/raw/otros/         Ladário 1900–2026, índice ONI (NOAA)
data/raw/lluvia/        Lluvia diaria por zona (CHIRPS v2.0, 1981–hoy) y zonas.geojson; solo para experimentos/lluvia (no la usa la cadena)
data/entradas/          registro.jsonl: huella de los datos crudos en cada corrida que los cambia
data/processed/         Salidas de la cadena (crecidas, trayectorias, análogos, cuenca, modelo, backtests)
scripts/pipeline/       Cadena de datos (ver orden abajo); rutas en rutas.py
scripts/modelo/         Modelo experimental LightGBM (v1, v2 = elegido + emitir_v2.py, v3 = prueba del remanso, descartada)
scripts/notebook/       Registro de lo que se corrió (notebook.ipynb, log.md)
data/forecasts/         Una proyección por día (nunca se borra ni se sobrescribe)
web/                    Página estática (d3) + dash-shim.js + datasets.json + web/data/
.github/workflows/      actualizar (cada 2 h), pages (publicación), resumen-diario (aviso), reemitir y probar-fuentes (manuales)
docs/                   Notas de las fuentes
experimentos/           Pruebas de método descartadas o en curso, con código y resultados (lluvia/: descartada)
```

## Entorno

```
brew install libomp                      # solo macOS: OpenMP para LightGBM
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements.txt -e .
uv pip install --python .venv/bin/python -r requirements-lluvia.txt   # opcional: monitoreo de lluvia (rasterio, eccodes)
```

## Cadena de actualización

```
.venv/bin/python -m pipeline.actualizar
```

Descarga (`descargar_dmh`, `descargar_ana`; se saltea con `--sin-descarga`) y después corre, en orden: `corrientes` (extiende Corrientes con Itá Corá + Humaitá) → `ev` (`eventos.csv`) → `prep` (`trayectorias.csv`, `crecidas.csv` con `estado` y `el_nino`, `anual.csv`) → `build_proy` (`analogos.csv`, `proyeccion.json`) → `cuenca` (`cuenca_estado.csv`, `cuenca_series.csv`) → `corto` (completa `observado` en la proyección congelada) → `modelo.registrar` (proyección del día en `data/forecasts/`, `registro_eval.csv`, `registro_resumen.csv`, `corto_ultima.json`) → `estado` (`estado.json`, `afirmaciones.csv`) → `entradas` (`data/entradas/registro.jsonl`) → copia a `web/data/` los archivos que pide `web/datasets.json`.

**Proyección experimental congelada.** `data/processed/corto_proyeccion.json` (y `corto_indicadores.csv`) se emitieron el 8/12/2026 con datos hasta ese día y no se recalculan: la cadena solo completa `observado`. `python -m modelo.emitir_v2 --hasta AAAA-MM-DD --salida CARPETA` reemite la proyección con los datos hasta una fecha (celda 11 del notebook pasada a script).

**Archivos estáticos** (resultado de una prueba de método; no se regeneran en la cadena diaria): `bt_v2.csv`, `bt_v3.csv` (backtests del modelo: `python -m modelo.proy_corto_v2`, ~6 min), `bt_v2_ana1.csv` (backtest de referencia de la página desde el 16/12/2026, con la ANA atrasada 1 día: `python -m modelo.proy_corto_v2 data/processed/bt_v2_ana1.csv --atraso-ana 1`), `corto_metricas.csv`, `corto_prueba.csv`, `backtest.csv` (`pipeline/bt.py`), `bandas_todas.csv` y `temporadas.csv` (`pipeline/bands.py`), `calibracion.csv`, `corto_subidas_nuevas.csv` (error del v2 en subidas posteriores a la emisión: `experimentos/lluvia/exportar_web.py`), `terreno_asuncion.json` (`pipeline/build_mapa.py`, necesita el DEM). `anio_actual.csv` y `envolvente.csv` no los usa la página.

## Ver la página

```
cd web && python3 -m http.server 8000   # abrir http://localhost:8000
```

## Fuentes

- DMH (Paraguay): https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php y `vermas_convencional.php?code=<código>&page=<n>` (15 filas por página).
- ANA (Brasil): HidroSerieHistorica / DadosHidrometeorologicos en https://telemetriaws1.ana.gov.br/ServiceANA.asmx
- NOAA ONI, OpenStreetMap / OpenFreeMap (mapa de fondo y rellenos de las costaneras).
- Terreno del mapa de zonas bajas: **FABDEM** (Universidad de Bristol / Fathom, derivado de Copernicus GLO-30), licencia
  **CC BY-NC-SA 4.0: no comercial**. El archivo del terreno y el mapa van con esa licencia (`web/data/LICENSE-terreno.md`); el
  resto del repo no cambia. **Si alguna vez se usa en un trabajo pago, hay que cambiar a GLO-30**
  (`scripts/pipeline/build_mapa.py --dem glo30`) o conseguir una licencia comercial de Fathom.
