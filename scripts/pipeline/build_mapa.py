# build_mapa.py — insumos del mapa de zonas bajas de Asunción (web/data/terreno_asuncion.json).
# Se corre a mano (no es parte de la actualización diaria). Requiere rasterio y scipy, que no están en requirements.txt:
#   python -m venv /tmp/venv-mapa && /tmp/venv-mapa/bin/pip install rasterio scipy pandas
#   /tmp/venv-mapa/bin/python scripts/pipeline/build_mapa.py [--cero 53.32] [--dem fabdem|glo30] [--salida RUTA]
#
# Terreno: Copernicus DEM GLO-30 (COP-DEM_GLO-30-DGED), cuadro S26 W058, tileVersion 01, procesamiento MCP_MOS_V5.44, copia pública
#   de AWS (s3://copernicus-dem-30m, archivos del 9/5/2022). Es un modelo de SUPERFICIE (incluye edificios y árboles), alturas
#   referidas al geoide EGM2008, celdas de 1" (~31 x 28 m). Radar TanDEM-X: tomas que cubren el recorte del 13/7/2011 (río en
#   Asunción 4,20 m) y del 14/9/2012 (1,54 m). Exactitud vertical absoluta del cuadro (contra ICESat): LE90 1,71 m, LE68 1,40 m.
#   El cauce y las lagunas están APLANADOS en la edición (máscara WBM/EDM): el río figura a 54,0 m, que no es una medición.
# Cauce permanente: celdas de río editadas (WBM = 3) más las que se ven con agua en Sentinel-2 del 27/10/2024 (río en −1,42 m,
#   cerca del mínimo histórico), NDWI > 0 en al menos la mitad de la celda. No cuentan en los km² "bajo el agua".
# Lado: componente de tierra que contiene el centro de Asunción = lado Asunción; el resto (Chaco'i, Villa Hayes, islas) = lado Chaco.
#   Las celdas de agua toman el lado de la tierra más cercana.
# FABDEM (por defecto desde el 12/12/2026): Copernicus con edificios y árboles quitados, V1-2, Universidad de Bristol/Fathom,
#   CC BY-NC-SA 4.0 (NO comercial; lo derivado va con la misma licencia: web/data/LICENSE-terreno.md). --dem glo30 usa el
#   Copernicus original (licencia que permite uso comercial). Se lee el cuadro S26W058 directo del zip oficial (data.bris.ac.uk) sin bajar el zip entero.
# Rellenos posteriores al terreno: data/mapa/relleno_costaneras.geojson (OpenStreetMap, ver experimentos/mapa/relleno_osm.py).
#   Esas celdas se marcan "sin datos": no se pintan ni cuentan en los km²; para la conexión con el río se usa la altura del DEM.
# Cero del hidrómetro: 53,32 m sobre EGM2008 = 54,107 m "NMM" (CEMIT-UNA/DMH/FIUNA, 28/9/2024) − 0,79 m (NMM − EGM2008 en el
#   punto RM #2 de la DISERGEMIL, un solo punto: puede tener un error de algunos decímetros). Ver experimentos/mapa/README.md.
import argparse, base64, json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.windows import from_bounds
from rasterio.features import rasterize
from scipy import ndimage

RAIZ = Path(__file__).resolve().parents[2]
CACHE = RAIZ / 'data' / 'raw' / 'terreno'
SALIDA = RAIZ / 'data' / 'processed' / 'terreno_asuncion.json'   # la cadena diaria lo copia a web/data (antes se escribía directo ahí
# y la copia vieja de data/processed pisó el mapa publicado el 12/12/2026)
W, S, E, N = -57.70, -25.37, -57.54, -25.22
AWS = 'https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_S26_00_W058_00_DEM/'
DEM = AWS + 'Copernicus_DSM_COG_10_S26_00_W058_00_DEM.tif'
WBM = AWS + 'AUXFILES/Copernicus_DSM_COG_10_S26_00_W058_00_WBM.tif'
FABDEM = ('/vsizip//vsicurl/https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/'
          'S30W060-S20W050_FABDEM_V1-2.zip/S26W058_FABDEM_V1-2.tif')
RELLENO = RAIZ / 'data' / 'mapa' / 'relleno_costaneras.geojson'
S2 = 'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/21/J/VN/2024/10/S2A_21JVN_20241027_1_L2A/'
CENTRO = (-25.29, -57.60)  # punto en tierra del lado Asunción
PUERTO = (-25.27590, -57.64137)  # regla principal del puerto (lat, lon)
TERRENO = {'fabdem': "FABDEM V1-2 (Copernicus GLO-30 2021_1 con edificios y árboles quitados; Hawker et al. 2022, Universidad de Bristol y Fathom), cuadro S26W058. Licencia CC BY-NC-SA 4.0. Alturas sobre el geoide EGM2008."}
LICENCIA = ('produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided '
            'under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus '
            'programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.')


def leer(url):
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', AWS_NO_SIGN_REQUEST='YES'):
        with rasterio.open(url) as s:
            return s.read(1, window=from_bounds(W, S, E, N, s.transform))   # GLO-30 y FABDEM comparten grilla


def agua_s2(ny, nx):
    """Fracción de cada celda con agua (NDWI > 0) en Sentinel-2 del 27/10/2024, en la grilla del DEM (3x3 píxeles de 10 m)."""
    out = {}
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', AWS_NO_SIGN_REQUEST='YES'):
        for b in ['B03', 'B08']:
            with rasterio.open(S2 + b + '.tif') as s:
                d = np.zeros((ny * 3, nx * 3), 'float32')
                reproject(rasterio.band(s, 1), d, src_transform=s.transform, src_crs=s.crs, dst_crs='EPSG:4326',
                          dst_transform=rasterio.transform.from_bounds(W, S, E, N, nx * 3, ny * 3), resampling=Resampling.nearest)
                out[b] = d
    nd = (out['B03'] - out['B08']) / (out['B03'] + out['B08'] + 1e-6)
    return (nd > 0).reshape(ny, 3, nx, 3).mean(axis=(1, 3))


def b64(a):
    return base64.b64encode(np.ascontiguousarray(a, 'uint8').tobytes()).decode()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--cero', type=float, default=53.32)
    ap.add_argument('--dem', choices=['fabdem', 'glo30'], default='fabdem'); ap.add_argument('--salida', default=str(SALIDA))
    ap.add_argument('--recorte', nargs=4, type=float, metavar=('OESTE', 'SUR', 'ESTE', 'NORTE'), help='otro recorte (por defecto el de Asunción)')
    ap.add_argument('--radio-km', type=float, default=None, help='calcular el agua solo hasta esta distancia del puerto (fuera: sin datos)')
    args = ap.parse_args(); cero = args.cero
    global W, S, E, N
    if args.recorte: W, S, E, N = args.recorte
    wbm = leer(WBM); a = leer(DEM if args.dem == 'glo30' else FABDEM).astype('float32'); ny, nx = a.shape
    assert a.shape == wbm.shape, (a.shape, wbm.shape)
    geo = json.load(open(RELLENO))
    rell = rasterize([(f['geometry'], 1) for f in geo['features']], out_shape=(ny, nx),
                     transform=rasterio.transform.from_bounds(W, S, E, N, nx, ny), dtype='uint8').astype(bool)
    q = np.clip(np.round((a - 50.0) * 10), 0, 255).astype('uint8')
    cauce = ((wbm == 3) | (agua_s2(ny, nx) >= 0.5)) & ~rell
    tierra = wbm == 0; lab, _ = ndimage.label(tierra)
    r0, c0 = int((N - CENTRO[0]) / (N - S) * ny), int((CENTRO[1] - W) / (E - W) * nx)
    asu_t = lab == lab[r0, c0]
    _, (ri, ci) = ndimage.distance_transform_edt(~tierra, return_indices=True)
    asu = asu_t[ri, ci]
    clase = cauce.astype('uint8') | (asu.astype('uint8') << 1)          # bit 0: cauce permanente; bit 1: lado Asunción
    flat = np.concatenate([clase.ravel(), np.zeros((-clase.size) % 4, 'uint8')]).reshape(-1, 4)
    packed = flat[:, 0] | (flat[:, 1] << 2) | (flat[:, 2] << 4) | (flat[:, 3] << 6)   # 4 celdas por byte
    rb = np.packbits(np.concatenate([rell.ravel(), np.zeros((-rell.size) % 8, bool)]), bitorder='little')
    lat_c = (N + S) / 2
    meta = [
        {"label": "Terreno", "value": TERRENO[args.dem]} if args.dem == 'fabdem' else {"label": "Terreno", "value": "Copernicus DEM GLO-30 (COP-DEM_GLO-30-DGED), cuadro S26 W058, tileVersion 01, procesamiento MCP_MOS_V5.44 (copia pública de AWS, archivos del 9/5/2022). Modelo de superficie: incluye edificios y árboles. Alturas sobre el geoide EGM2008."},
        {"label": "Tomas del radar", "value": "TanDEM-X, 13/7/2011 (río en Asunción 4,20 m) y 14/9/2012 (1,54 m)."},
        {"label": "Exactitud vertical", "value": "LE90 1,71 m y LE68 1,40 m para el cuadro, contra 11.794 puntos ICESat (terreno abierto). En zonas con edificios o árboles el error es mayor y casi siempre hacia arriba." + (" FABDEM corrige estadísticamente edificios y vegetación; puede quedar bajo de más en algunos puntos." if args.dem == "fabdem" else "")},
        {"label": "Cauce permanente", "value": "Río aplanado en la edición del DEM (máscara WBM) más el agua visible en Sentinel-2 del 27/10/2024 (río en −1,42 m)."},
        {"label": "Cero del hidrómetro", "value": f"{cero:.2f} m sobre el geoide EGM2008. Convertido desde la medición CEMIT-UNA/DMH/FIUNA 2024 (54,107 m NMM) con un único punto de referencia (RM #2 de la DISERGEMIL, NMM − EGM2008 = 0,79 m); puede tener un error de algunos decímetros."},
        {"label": "Rellenos posteriores", "value": "Costanera Norte, Costanera Sur y bahía (polígonos de OpenStreetMap, data/mapa/relleno_costaneras.geojson): sin datos de altura, no se pintan ni cuentan en la superficie."},
        {"label": "Licencia del terreno", "value": ("Terreno: FABDEM (Hawker et al., Universidad de Bristol / Fathom), derivado de Copernicus GLO-30, licencia CC BY-NC-SA 4.0. El mapa de zonas bajas se publica bajo la misma licencia. Ver web/data/LICENSE-terreno.md. " if args.dem == "fabdem" else "") + LICENCIA},
        {"label": "Codificación", "value": "alturas_b64: uint8 por celda, altura = 50 + valor/10 m; 255 = 75,5 m o más. clases_b64: 2 bits por celda (4 por byte, la primera en los bits bajos): bit 0 cauce permanente, bit 1 lado Asunción. relleno_b64: 1 bit por celda (8 por byte, la primera en el bit bajo), 1 = relleno posterior al terreno. Filas de norte a sur."},
    ]
    extra = {"radio_km": args.radio_km, "centro_radio": [PUERTO[1], PUERTO[0]]} if args.radio_km else {}
    if args.radio_km:
        meta.append({"label": "Área calculada", "value": f"Solo hasta {args.radio_km:g} km del puerto de Asunción: el cálculo supone el agua horizontal al nivel del puerto y el río tiene pendiente, así que el error crece con la distancia. No se pudo estimar la pendiente con confianza (no hay ceros de regla en un sistema comparable para Villeta, Puerto Pilcomayo ni Concepción)."})
    json.dump({"ancho": nx, "alto": ny, "oeste": W, "sur": S, "este": E, "norte": N, "cero_hidrometrico_msnm": cero, **extra,
               "celda_m2": round(30.87 * 30.87 * float(np.cos(np.radians(lat_c))), 1),
               "alturas_b64": b64(q), "clases_b64": b64(packed), "relleno_b64": b64(rb), "meta": meta},
              open(args.salida, 'w'), ensure_ascii=False)
    print(f'{args.dem}: {nx} x {ny} celdas; cauce permanente {cauce.sum()}; lado Asunción {asu.sum()}; relleno {rell.sum()}; cero {cero}')


if __name__ == '__main__':
    main()
