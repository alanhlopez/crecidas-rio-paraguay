# Crecidas del río Paraguay en Asunción

Dashboard de datos públicos sobre las crecidas del río Paraguay en Asunción (1904–hoy): comparación con grandes crecidas, efecto de El Niño, escenarios por años parecidos, estado de la cuenca (Mato Grosso → confluencia con el Paraná), proyección experimental a 3–30 días y mapa de zonas bajas.

Análisis de datos hecho por no especialistas. No reemplaza los avisos de la DMH, la SEN ni la Municipalidad.

## Estructura

```
data/raw/asuncion/      Nivel diario del Puerto de Asunción (DMH 2000086218), 1904–hoy
data/raw/estaciones/    Estaciones de la ANA (Brasil) y estaciones paraguayas (ANA hasta 2024 + DMH desde abr-2024). <código ANA>_<nombre>.csv
data/raw/parana/        Estaciones DMH del Paraná y la confluencia + Corrientes extendida (ver docs/LEEME_parana.txt)
data/raw/otros/         Ladário 1900–2026, índice ONI (NOAA)
data/processed/         Salidas de la cadena (crecidas, trayectorias, análogos, cuenca, modelo, backtests)
scripts/pipeline/       Cadena de datos (ver orden abajo)
scripts/modelo/         Modelo experimental LightGBM (v1, v2 = elegido, v3 = prueba del remanso, descartada)
scripts/notebook/       Registro de lo que se corrió (notebook.ipynb, log.md)
web/                    Página estática (d3) + dash-shim.js + datasets.json + web/data/
docs/                   Notas de las fuentes
```

## Cadena de actualización (hoy, manual)

Desde la raíz, con los scripts que esperan correr en su carpeta (`scripts/pipeline/` usa rutas relativas a `rio/` en la versión original: ver PROMPT_CLAUDE_CODE.md, tarea 1):

1. Agregar el último dato de Asunción a `data/raw/asuncion/nivel_rio_asuncion_1904_2026.csv` y de las estaciones DMH a sus CSV.
2. `corrientes.py`: extiende Corrientes con Itá Corá + Humaitá.
3. `ev.py` → `eventos.csv`; `prep.py` → `trayectorias.csv`, `crecidas.csv`, `anual.csv`. Ojo: hay que volver a poner las columnas `estado` y `el_nino` (crecidas) y `el_nino` (trayectorias), que prep.py no genera.
4. `build_proy.py` (con `proy.py`, `enso.py`) → `analogos.csv`, `proyeccion.json`.
5. `cuenca.py` → `cuenca_estado.csv`, `cuenca_series.csv`.
6. Proyección experimental: la del 8/12/2026 queda congelada en `corto_proyeccion.json`; a cada día nuevo se le completa `observado`.
7. Copiar las salidas a `web/data/`.

## Ver la página

```
cd web && python3 -m http.server 8000   # abrir http://localhost:8000
```

## Fuentes

- DMH (Paraguay): https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php y `vermas_convencional.php?code=<código>&page=<n>` (15 filas por página).
- ANA (Brasil): HidroSerieHistorica / DadosHidrometeorologicos en https://telemetriaws1.ana.gov.br/ServiceANA.asmx
- NOAA ONI, Copernicus DEM GLO-30 (terreno), OpenStreetMap (mapa de fondo).
