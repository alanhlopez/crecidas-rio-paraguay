"""Capa web de agua vista por Sentinel-1 (12/12/2026) para un recorte, en la grilla de 1" de Copernicus (14/12/2026).
- Mismo procesamiento que comparar.py y el MISMO umbral (VV < −9,13 dB, el Otsu del recorte de Asunción): no se recalcula para
  otro recorte, para que la capa sea comparable con la validación.
- Sin agua permanente: JRC GSW estacionalidad 12 meses (más de la mitad de la celda) y celdas de río de Copernicus (WBM = 3).
- Filtro de ruido (pedido el 14/12): grupos de celdas de agua conectadas (8 vecinas) de menos de 5 celdas (~0,43 ha) que caen en
  zona urbana (ESA WorldCover 2021: construido ≥ 50% de la celda) se sacan. Se informa el área sacada.
Uso: <python con rasterio y scipy> radar_capa.py OESTE SUR ESTE NORTE SALIDA.json [--informe-asuncion]
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import Resampling
from rasterio.windows import from_bounds
from scipy import ndimage

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI)); sys.path.insert(0, str(AQUI.parents[1] / 'scripts'))
import comparar as C  # noqa: E402
from pipeline import build_mapa as BM  # noqa: E402

UMBRAL, MIN_CELDAS = -9.13, 5


def main(w, s, e, n, salida):
    w, s, e, n = map(float, (w, s, e, n))
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', AWS_NO_SIGN_REQUEST='YES'):
        with rasterio.open(BM.WBM) as src:
            win = from_bounds(w, s, e, n, src.transform).round_offsets().round_lengths(); wbm = src.read(1, window=win)
            w, n = src.transform * (win.col_off, win.row_off); e, s = src.transform * (win.col_off + win.width, win.row_off + win.height)
    ny, nx = wbm.shape; BM.W, BM.S, BM.E, BM.N = w, s, e, n   # a_grilla y fraccion usan los límites de build_mapa
    it = C.item('sentinel-1-rtc', C.ESCENA)
    vv = C.a_grilla(C.firmar('sentinel-1-rtc', it['assets']['vv']['href']), ny, nx, Resampling.average)
    vvdb = 10 * np.log10(np.where(vv > 0, vv, np.nan))
    g = C.item('jrc-gsw'); perm = C.fraccion(C.firmar('jrc-gsw', g['assets']['seasonality']['href']), ny, nx, [12]) > 0.5
    wc = C.item('esa-worldcover'); urb = C.fraccion(C.firmar('esa-worldcover', wc['assets']['map']['href']), ny, nx, [50]) >= 0.5
    agua = (vvdb < UMBRAL) & ~perm & (wbm != 3) & np.isfinite(vvdb)
    lab, k = ndimage.label(agua, structure=np.ones((3, 3)))
    tam = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, k + 1)); urb_lab = ndimage.maximum(urb, lab, index=np.arange(1, k + 1))
    sacar = np.isin(lab, np.arange(1, k + 1)[(tam < MIN_CELDAS) & (urb_lab > 0)]) & urb
    filtrada = agua & ~sacar
    km2 = 30.87 * 30.87 * np.cos(np.radians((n + s) / 2)) / 1e6
    info = dict(oeste=round(w, 6), sur=round(s, 6), este=round(e, 6), norte=round(n, 6), ancho=nx, alto=ny, umbral_db=UMBRAL,
                agua_km2=round(agua.sum() * km2, 2), sacado_por_filtro_km2=round(sacar.sum() * km2, 2), grupos_sacados=int(len(np.unique(lab[sacar]))),
                agua_filtrada_km2=round(filtrada.sum() * km2, 2), agua_urbana_km2=round((agua & urb).sum() * km2, 2))
    b = np.packbits(np.concatenate([filtrada.ravel(), np.zeros((-filtrada.size) % 8, bool)]), bitorder='little')
    doc = dict(ancho=nx, alto=ny, oeste=info['oeste'], sur=info['sur'], este=info['este'], norte=info['norte'], fecha='2026-12-12', hora_py='06:20',
               nivel_puerto_m=6.38, escena=it['id'], plataforma='Sentinel-1C', polarizacion='VV', umbral_db=UMBRAL, agua_b64=base64.b64encode(b.tobytes()).decode(),
               meta=[{"label": "Qué es", "value": "Celdas con agua según el radar del satélite Sentinel-1C el 12/12/2026 a las 06:20 (hora de Paraguay), con el río en 6,38 m en Asunción. Sin el agua permanente (JRC Global Surface Water: agua los 12 meses) ni el cauce."},
                     {"label": "Método", "value": f"Retrodispersión VV corregida por terreno (RTC, Microsoft Planetary Computer), promediada en celdas de ~30 m; agua si queda por debajo de {UMBRAL:.2f} dB (umbral de Otsu del recorte de Asunción). Se sacan grupos de menos de {MIN_CELDAS} celdas (~0,4 ha) en zona urbana (ESA WorldCover 2021): ruido. Ver experimentos/sentinel1_12dic/."},
                     {"label": "Límites", "value": "El radar no ve el agua entre edificios ni bajo árboles: en barrios densos y con vegetación marca menos agua de la que hay."},
                     {"label": "Fuente", "value": "Contiene datos modificados de Copernicus Sentinel (2026), procesados por ESA y Microsoft Planetary Computer; JRC Global Surface Water; ESA WorldCover 2021."},
                     {"label": "Codificación", "value": "agua_b64: 1 bit por celda (8 por byte, la primera en el bit bajo), filas de norte a sur."}])
    json.dump(doc, open(salida, 'w'), ensure_ascii=False)
    print(json.dumps(info, ensure_ascii=False))


if __name__ == '__main__':
    main(*sys.argv[1:6])
