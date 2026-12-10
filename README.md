# Crecidas del río Paraguay en Asunción

Dashboard de datos públicos sobre las crecidas del río Paraguay en Asunción (1904–hoy): comparación con grandes crecidas, efecto de El Niño, escenarios por años parecidos, estado de la cuenca (Mato Grosso → confluencia con el Paraná), proyección experimental a 3–30 días y mapa de zonas bajas.

**Link:** https://alanhlopez.github.io/crecidas-rio-paraguay/ — se publica sola después de cada corrida de `actualizar` (cada 2 horas, de 6 a 22 h de Paraguay), vía `.github/workflows/pages.yml`.

Análisis de datos hecho por no especialistas. No reemplaza los avisos de la DMH, la SEN ni la Municipalidad.

## Estructura

```
data/raw/asuncion/      Nivel diario del Puerto de Asunción (DMH 2000086218), 1904–hoy
data/raw/estaciones/    Estaciones de la ANA (Brasil) y estaciones paraguayas (ANA hasta 2024 + DMH desde abr-2024). <código ANA>_<nombre>.csv
data/raw/parana/        Estaciones DMH del Paraná y la confluencia + Corrientes extendida (ver docs/LEEME_parana.txt)
data/raw/otros/         Ladário 1900–2026, índice ONI (NOAA)
data/processed/         Salidas de la cadena (crecidas, trayectorias, análogos, cuenca, modelo, backtests)
scripts/pipeline/       Cadena de datos (ver orden abajo); rutas en rutas.py
scripts/modelo/         Modelo experimental LightGBM (v1, v2 = elegido + emitir_v2.py, v3 = prueba del remanso, descartada)
scripts/notebook/       Registro de lo que se corrió (notebook.ipynb, log.md)
web/                    Página estática (d3) + dash-shim.js + datasets.json + web/data/
docs/                   Notas de las fuentes
```

## Entorno

```
brew install libomp                      # solo macOS: OpenMP para LightGBM
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements.txt -e .
```

## Cadena de actualización

```
.venv/bin/python -m pipeline.actualizar
```

Corre, en orden: `corrientes` (extiende Corrientes con Itá Corá + Humaitá) → `ev` (`eventos.csv`) → `prep` (`trayectorias.csv`, `crecidas.csv` con `estado` y `el_nino`, `anual.csv`) → `build_proy` (`analogos.csv`, `proyeccion.json`) → `cuenca` (`cuenca_estado.csv`, `cuenca_series.csv`) → `corto` (completa `observado` en la proyección congelada) → copia a `web/data/` los archivos que pide `web/datasets.json`.

**Proyección experimental congelada.** `data/processed/corto_proyeccion.json` (y `corto_indicadores.csv`) se emitieron el 8/12/2026 con datos hasta ese día y no se recalculan: la cadena solo completa `observado`. `python -m modelo.emitir_v2 --hasta AAAA-MM-DD --salida CARPETA` reemite la proyección con los datos hasta una fecha (celda 11 del notebook pasada a script).

**Archivos estáticos** (resultado de una prueba de método; no se regeneran en la cadena diaria): `bt_v2.csv`, `bt_v3.csv` (backtests del modelo: `python -m modelo.proy_corto_v2`, ~6 min), `corto_metricas.csv`, `corto_prueba.csv`, `backtest.csv` (`pipeline/bt.py`), `bandas_todas.csv` y `temporadas.csv` (`pipeline/bands.py`), `calibracion.csv`, `terreno_asuncion.json` (`pipeline/build_mapa.py`, necesita el DEM). `anio_actual.csv` y `envolvente.csv` no los usa la página.

## Ver la página

```
cd web && python3 -m http.server 8000   # abrir http://localhost:8000
```

## Fuentes

- DMH (Paraguay): https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php y `vermas_convencional.php?code=<código>&page=<n>` (15 filas por página).
- ANA (Brasil): HidroSerieHistorica / DadosHidrometeorologicos en https://telemetriaws1.ana.gov.br/ServiceANA.asmx
- NOAA ONI, Copernicus DEM GLO-30 (terreno), OpenStreetMap (mapa de fondo).
