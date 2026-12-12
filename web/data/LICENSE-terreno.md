# Licencia del terreno y del mapa de zonas bajas

Esta licencia vale **solo** para:

- `web/data/terreno_asuncion.json` (alturas del terreno, cauce, lados y rellenos que usa el mapa), y
- el mapa de zonas bajas que la página dibuja con ese archivo (capa de agua y colores por nivel).

El resto del repositorio no cambia de licencia por esto.

## Licencia: CC BY-NC-SA 4.0

Terreno: FABDEM (Hawker et al., Universidad de Bristol / Fathom), derivado de Copernicus GLO-30, licencia CC BY-NC-SA 4.0.
El mapa de zonas bajas se publica bajo la misma licencia:
[Creative Commons Atribución-NoComercial-CompartirIgual 4.0 Internacional](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es).

- **Atribución:** citar FABDEM, Copernicus y este proyecto.
- **No comercial:** no se puede usar con fines comerciales. Para un uso comercial hay que rehacer el archivo con Copernicus
  GLO-30 (`python scripts/pipeline/build_mapa.py --dem glo30`) o pedir una licencia comercial a Fathom.
- **Compartir igual:** lo que se derive de estos archivos se distribuye con la misma licencia.

## Fuentes y avisos obligatorios

- FABDEM V1-2: Hawker, L., Uhe, P., Paulo, L., Sosa, J., Savage, J., Sampson, C. y Neal, J. (2022). *A 30 m global map of
  elevation with forests and buildings removed.* Environmental Research Letters, 17(2), 024016.
  Datos: https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/
- FABDEM is produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018
  provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus
  programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.
- Cauce permanente: Sentinel-2 L2A del 27/10/2024 (Copernicus Sentinel data 2024).
- Rellenos posteriores al terreno: © colaboradores de OpenStreetMap, ODbL (`data/mapa/relleno_costaneras.geojson`).

## Sin garantía

Es un cálculo experimental, no un mapa oficial de riesgo. Las decisiones de evacuación las toman la Secretaría de
Emergencia Nacional (SEN) y la Municipalidad de Asunción.
