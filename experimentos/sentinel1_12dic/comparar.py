"""Agua observada por radar (Sentinel-1, 12/12/2026) contra nuestro mapa de zonas bajas a 6,38 m (14/12/2026). Experimento
aparte: no toca la web. Reglas fijadas ANTES de correrlo:
- Escena: S1C_IW_GRDH_1SDV_20261212T092000_20261212T092025_010739_0157E5, versión RTC (gamma0 corregido por terreno, 10 m) de
  Microsoft Planetary Computer; se lee solo el recorte del mapa. Pasada descendente, 09:20 UTC (06:20 en Paraguay); la DMH
  leyó 6,38 m ese día (lectura de la mañana).
- Grilla: la del mapa (Copernicus 1", ~31 x 28 m, recorte W −57,70 S −25,37 E −57,54 N −25,22). Gamma0 lineal promediado en
  cada celda y pasado a dB.
- Agua en el radar: VV (dB) por debajo del umbral de Otsu calculado en todo el recorte. VH se informa aparte con su propio Otsu.
- Cauce permanente (se saca de las dos máscaras): JRC Global Surface Water "seasonality" = 12 meses (agua todo el año) en más
  de la mitad de la celda, unido al cauce del mapa (WBM = 3 o Sentinel-2 27/10/2024). También se sacan los rellenos de las
  costaneras (sin altura en el mapa).
- Mapa: celdas con altura ≤ cero + 6,38 m (53,32 + 6,38 = 59,70 m EGM2008) conectadas al cauce por vecinas en cruz, igual que
  web/mapa.js. Con GLO-30 y con FABDEM.
- Métrica (la de asuncionyelrio.com): área marcada por los dos / área marcada por alguno. Se informan además el área de cada
  uno y cuánto marca solo cada uno.
- Zonas (ESA WorldCover 2021, 10 m, fracción en cada celda ≥ 0,5): barrios densos = construido (50); vegetación = árboles (10),
  arbustos (20) o humedal herbáceo (90); abierto = el resto. Se informa también solo el lado Asunción.
Uso: <python con rasterio y scipy> experimentos/sentinel1_12dic/comparar.py SALIDA_DIR [UMBRAL_VV_DB]
(UMBRAL_VV_DB: solo para la prueba de sensibilidad; el resultado principal es con Otsu)
"""
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
import requests
from rasterio.warp import Resampling, reproject
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from pipeline import build_mapa as BM  # noqa: E402

STAC = 'https://planetarycomputer.microsoft.com/api/stac/v1'
ESCENA = 'S1C_IW_GRDH_1SDV_20261212T092000_20261212T092025_010739_0157E5_rtc'
NIVEL, CERO = 6.38, 53.32


def firmar(coleccion, href):
    tok = requests.get(f'https://planetarycomputer.microsoft.com/api/sas/v1/token/{coleccion}', timeout=60).json()['token']
    return href + ('&' if '?' in href else '?') + tok


def item(coleccion, ident=None):
    if ident: return requests.get(f'{STAC}/collections/{coleccion}/items/{ident}', timeout=60).json()
    r = requests.post(f'{STAC}/search', json={'collections': [coleccion], 'intersects': {'type': 'Point', 'coordinates': [-57.62, -25.29]}, 'limit': 5}, timeout=60).json()
    return r['features'][0]


def a_grilla(href, ny, nx, rs, dtype='float32', nodata=None):
    d = np.full((ny, nx), np.nan if dtype == 'float32' else 0, dtype)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
        with rasterio.open(href) as s:
            reproject(rasterio.band(s, 1), d, src_transform=s.transform, src_crs=s.crs, dst_crs='EPSG:4326', src_nodata=nodata if nodata is not None else s.nodata,
                      dst_transform=rasterio.transform.from_bounds(BM.W, BM.S, BM.E, BM.N, nx, ny), resampling=rs)
    return d


def fraccion(href, ny, nx, clases, k=3):
    """Fracción de cada celda con alguna de las `clases` (se remuestrea a k×k subceldas por vecino más cercano)."""
    d = a_grilla(href, ny * k, nx * k, Resampling.nearest, 'uint8', 0)
    return np.isin(d, clases).reshape(ny, k, nx, k).mean(axis=(1, 3))


def otsu(x):
    x = x[np.isfinite(x)]; h, b = np.histogram(x, 256); c = (b[:-1] + b[1:]) / 2; w = np.cumsum(h); m = np.cumsum(h * c)
    mu = m[-1] / w[-1]; s = (mu * w - m) ** 2 / (w * (w[-1] - w) + 1e-9); return float(c[np.nanargmax(s)])


def main(out, umbral=None):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    wbm = BM.leer(BM.WBM); ny, nx = wbm.shape
    geo = json.load(open(BM.RELLENO))
    rell = rasterio.features.rasterize([(f['geometry'], 1) for f in geo['features']], out_shape=(ny, nx),
                                       transform=rasterio.transform.from_bounds(BM.W, BM.S, BM.E, BM.N, nx, ny), dtype='uint8').astype(bool)
    cauce = ((wbm == 3) | (BM.agua_s2(ny, nx) >= 0.5)) & ~rell
    tierra = wbm == 0; lab, _ = ndimage.label(tierra)
    r0, c0 = int((BM.N - BM.CENTRO[0]) / (BM.N - BM.S) * ny), int((BM.CENTRO[1] - BM.W) / (BM.E - BM.W) * nx)
    _, (ri, ci) = ndimage.distance_transform_edt(~tierra, return_indices=True); asu = (lab == lab[r0, c0])[ri, ci]
    # radar
    it = item('sentinel-1-rtc', ESCENA); P = it['properties']
    vv = a_grilla(firmar('sentinel-1-rtc', it['assets']['vv']['href']), ny, nx, Resampling.average)
    vh = a_grilla(firmar('sentinel-1-rtc', it['assets']['vh']['href']), ny, nx, Resampling.average)
    vvdb, vhdb = 10 * np.log10(np.where(vv > 0, vv, np.nan)), 10 * np.log10(np.where(vh > 0, vh, np.nan))
    tvv, tvh = otsu(vvdb), otsu(vhdb)
    if umbral is not None: tvv = float(umbral)
    # JRC permanente y WorldCover
    g = item('jrc-gsw'); perm = fraccion(firmar('jrc-gsw', g['assets']['seasonality']['href']), ny, nx, [12]) > 0.5
    wc = item('esa-worldcover'); href_wc = firmar('esa-worldcover', wc['assets']['map']['href'])
    f_ed, f_veg = fraccion(href_wc, ny, nx, [50]), fraccion(href_wc, ny, nx, [10, 20, 90])
    zona = np.where(f_ed >= 0.5, 'barrios densos', np.where(f_veg >= 0.5, 'vegetación', 'abierto'))
    excl = perm | cauce | rell | ~np.isfinite(vvdb)
    radar = {'VV': (vvdb < tvv) & ~excl, 'VH': (vhdb < tvh) & ~excl}
    km2 = 30.87 * 30.87 * np.cos(np.radians((BM.N + BM.S) / 2)) / 1e6
    lim = CERO + NIVEL; filas = []
    for dem, url in [('GLO-30', BM.DEM), ('FABDEM', BM.FABDEM)]:
        a = BM.leer(url).astype('float32'); q = np.clip(np.round((a - 50.0) * 10), 0, 255); qlim = (lim - 50) * 10 + 1e-6
        bajo = q <= qlim; semilla = cauce & bajo
        con, _ = ndimage.label(bajo, structure=[[0, 1, 0], [1, 1, 1], [0, 1, 0]]); ids = np.unique(con[semilla]); ids = ids[ids > 0]
        modelo = np.isin(con, ids) & ~excl
        for pol, R in radar.items():
            for zn in ['todo', 'barrios densos', 'vegetación', 'abierto']:
                for lado in ['todo el recorte', 'lado Asunción']:
                    m = (np.ones_like(asu) if zn == 'todo' else zona == zn) & (asu if lado == 'lado Asunción' else True)
                    A, B = modelo & m, R & m; u, i = (A | B).sum(), (A & B).sum()
                    filas.append(dict(terreno=dem, polarizacion=pol, zona=zn, recorte=lado, coincidencia_pct=round(100 * i / u, 1) if u else None,
                                      modelo_km2=round(A.sum() * km2, 2), radar_km2=round(B.sum() * km2, 2), ambos_km2=round(i * km2, 2),
                                      solo_modelo_km2=round((A & ~B).sum() * km2, 2), solo_radar_km2=round((B & ~A).sum() * km2, 2)))
        np.save(out / f'modelo_{dem}.npy', modelo)
    np.save(out / 'radar_VV.npy', radar['VV'])
    import pandas as pd
    R = pd.DataFrame(filas); R.to_csv(out / 'comparacion.csv', index=False)
    info = dict(escena=it['id'], fecha_utc=P.get('datetime'), plataforma=P.get('platform'), orbita=P.get('sat:orbit_state'), orbita_relativa=P.get('sat:relative_orbit'),
                polarizaciones=P.get('sar:polarizations'), producto='RTC gamma0 (Planetary Computer)', umbral_vv_db=round(tvv, 2), umbral_vh_db=round(tvh, 2),
                nivel_m=NIVEL, cero_m=CERO, cota_agua_m=lim, celdas=int(ny * nx), celdas_excluidas_cauce_permanente=int(excl.sum()),
                zonas_km2={z: round(float((zona == z).sum() * km2), 2) for z in ['barrios densos', 'vegetación', 'abierto']})
    json.dump(info, open(out / 'escena.json', 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(info, ensure_ascii=False, indent=1))
    print(R[R.recorte == 'todo el recorte'].to_string(index=False))
    print(R[(R.recorte == 'lado Asunción') & (R.zona == 'todo')].to_string(index=False))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
