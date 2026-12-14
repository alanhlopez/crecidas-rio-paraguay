"""Sentinel-2 (13/12/2026, base 13/11/2026) contra el mapa a 6,63 m y contra Sentinel-1 (12/12); y, solo de contexto, superficie
con agua alrededor del Jejuí Guazú y del Aguaray Guazú (San Pedro). Experimento aparte (14/12/2026). Reglas fijadas antes:
- Escenas L2A de Planetary Computer, pasada 13:47 UTC (10:47 en Paraguay), órbita relativa 24, cuadros 21JVN y 21JVM (Asunción).
  Asunción: 13/11 = 1,92 m, 13/12 = 6,63 m (DMH).
- Agua: MNDWI = (B03 − B11)/(B03 + B11) > 0 (umbral fijo, el usual; no se ajusta). B11 (SWIR, 20 m) es útil en L2A.
  Se calcula en subceldas de ~10 m y una celda del mapa es agua si lo es más de la mitad de sus subceldas válidas.
- Nubes: SCL 3 (sombra), 8, 9 (nube) y 10 (cirro), o sin dato → subcelda inválida; celda inválida si más de la mitad lo es.
  Las celdas inválidas quedan afuera de toda comparación.
- Cauce permanente, zonas, mapa y métrica: los mismos de comparar.py (JRC estacionalidad 12, WorldCover 2021, vecinas en cruz).
- S2 vs S1: en las celdas válidas para los dos (S1: el mapa de agua VV con Otsu de comparar.py), cuánto ve uno que el otro no.
  Son 30 horas de diferencia y el río subió 25 cm: algo de agua nueva en S2 es esperable.
- Ríos de contexto: franja de 3 km a cada lado del cauce (OpenStreetMap, osm_rios_2026-12-14.json; Aguaray Guazú solo el de
  San Pedro, al este de −57,3°), grilla de ~30 m; agua MNDWI > 0 en la celda (reflectancias promediadas), sin JRC permanente.
  Se informa km² de agua y % de la franja sin dato por nubes en cada fecha.
Uso: <python con rasterio, scipy, shapely, pyproj> experimentos/sentinel1_12dic/s2.py RESULTADOS_S1 SALIDA
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject
from scipy import ndimage
from shapely.geometry import LineString, mapping
from shapely.ops import transform, unary_union
import pyproj

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI)); sys.path.insert(0, str(AQUI.parents[1] / 'scripts'))
import comparar as C  # noqa: E402
from pipeline import build_mapa as BM  # noqa: E402

FECHAS = {'2026-12-13': 6.63, '2026-11-13': 1.92}
NUBE = [3, 8, 9, 10]


def items(fecha, bbox):
    W, S, E, N = bbox
    r = requests.post(f'{C.STAC}/search', json={'collections': ['sentinel-2-l2a'], 'datetime': f'{fecha}T00:00:00Z/{fecha}T23:59:59Z', 'limit': 50,
                      'intersects': {'type': 'Polygon', 'coordinates': [[[W, S], [E, S], [E, N], [W, N], [W, S]]]}}, timeout=60).json()
    return r['features']


def leer_banda(href, tr, shape, rs):
    d = np.full(shape, np.nan, 'float32')
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
        with rasterio.open(href) as s:
            reproject(rasterio.band(s, 1), d, src_transform=s.transform, src_crs=s.crs, dst_crs='EPSG:4326', src_nodata=0, dst_nodata=np.nan,
                      dst_transform=tr, resampling=rs)
    return d


def mosaico(fecha, bbox, shape, rs_ref):
    """B03, B11 y SCL en la grilla (los cuadros se completan entre sí). Devuelve mndwi y máscara de nube/sin dato."""
    W, S, E, N = bbox; tr = rasterio.transform.from_bounds(W, S, E, N, shape[1], shape[0])
    b3 = np.full(shape, np.nan, 'float32'); b11 = b3.copy(); scl = b3.copy(); usados = []
    for it in items(fecha, bbox):
        a = it['assets']; usados.append((it['id'], it['properties'].get('eo:cloud_cover')))
        x3 = leer_banda(C.firmar('sentinel-2-l2a', a['B03']['href']), tr, shape, rs_ref)
        x11 = leer_banda(C.firmar('sentinel-2-l2a', a['B11']['href']), tr, shape, rs_ref)
        xs = leer_banda(C.firmar('sentinel-2-l2a', a['SCL']['href']), tr, shape, Resampling.mode)
        m = np.isnan(b3) & np.isfinite(x3) & np.isfinite(x11) & np.isfinite(xs) & ~np.isin(xs, NUBE)
        b3[m], b11[m], scl[m] = x3[m], x11[m], xs[m]
        m2 = np.isnan(scl) & np.isfinite(xs); scl[m2] = xs[m2]   # nube en este cuadro y nada mejor en otro
    mndwi = (b3 - b11) / (b3 + b11)
    invalido = ~np.isfinite(mndwi) | np.isin(scl, NUBE)
    return mndwi, invalido, usados


def asuncion(res_s1, out):
    wbm = BM.leer(BM.WBM); ny, nx = wbm.shape; k = 3; bbox = (BM.W, BM.S, BM.E, BM.N)
    geo = json.load(open(BM.RELLENO))
    rell = rasterize([(f['geometry'], 1) for f in geo['features']], out_shape=(ny, nx), transform=rasterio.transform.from_bounds(*bbox, nx, ny), dtype='uint8').astype(bool)
    cauce = ((wbm == 3) | (BM.agua_s2(ny, nx) >= 0.5)) & ~rell
    tierra = wbm == 0; lab, _ = ndimage.label(tierra)
    r0, c0 = int((BM.N - BM.CENTRO[0]) / (BM.N - BM.S) * ny), int((BM.CENTRO[1] - BM.W) / (BM.E - BM.W) * nx)
    _, (ri, ci) = ndimage.distance_transform_edt(~tierra, return_indices=True); asu = (lab == lab[r0, c0])[ri, ci]
    g = C.item('jrc-gsw'); perm = C.fraccion(C.firmar('jrc-gsw', g['assets']['seasonality']['href']), ny, nx, [12]) > 0.5
    wc = C.item('esa-worldcover'); hw = C.firmar('esa-worldcover', wc['assets']['map']['href'])
    f_ed, f_veg = C.fraccion(hw, ny, nx, [50]), C.fraccion(hw, ny, nx, [10, 20, 90])
    zona = np.where(f_ed >= 0.5, 'barrios densos', np.where(f_veg >= 0.5, 'vegetación', 'abierto'))
    excl = perm | cauce | rell
    km2 = 30.87 * 30.87 * np.cos(np.radians((BM.N + BM.S) / 2)) / 1e6
    agua, inval, usados = {}, {}, {}
    for f in FECHAS:
        m, inv, usados[f] = mosaico(f, bbox, (ny * k, nx * k), Resampling.nearest)
        valid = ~inv; w = (m > 0) & valid
        nval = valid.reshape(ny, k, nx, k).sum(axis=(1, 3)); nw = w.reshape(ny, k, nx, k).sum(axis=(1, 3))
        inval[f] = nval < (k * k) / 2; agua[f] = (nw > nval / 2) & ~inval[f] & ~excl
    dem = {'GLO-30': BM.DEM, 'FABDEM': BM.FABDEM}; mod = {}
    for d, url in dem.items():
        a = BM.leer(url).astype('float32'); q = np.clip(np.round((a - 50.0) * 10), 0, 255)
        for f, nv in FECHAS.items():
            bajo = q <= ((C.CERO + nv) - 50) * 10 + 1e-6; con, _ = ndimage.label(bajo, structure=[[0, 1, 0], [1, 1, 1], [0, 1, 0]])
            ids = np.unique(con[cauce & bajo]); ids = ids[ids > 0]; mod[(d, f)] = np.isin(con, ids) & ~excl
    s1 = np.load(Path(res_s1) / 'radar_VV.npy')
    filas = []
    def fila(**kw): filas.append(kw)
    for zn in ['todo', 'barrios densos', 'vegetación', 'abierto']:
        for lado in ['todo el recorte', 'lado Asunción']:
            msk = (np.ones_like(asu) if zn == 'todo' else zona == zn) & (asu if lado == 'lado Asunción' else True)
            for f in FECHAS:
                v = msk & ~inval[f]
                for d in dem:
                    A, B = mod[(d, f)] & v, agua[f] & v; u, i = (A | B).sum(), (A & B).sum()
                    fila(comparacion=f'mapa {d} vs S2 {f}', zona=zn, recorte=lado, coincidencia_pct=round(100 * i / u, 1) if u else None,
                         a_km2=round(A.sum() * km2, 2), b_km2=round(B.sum() * km2, 2), ambos_km2=round(i * km2, 2), solo_a_km2=round((A & ~B).sum() * km2, 2), solo_b_km2=round((B & ~A).sum() * km2, 2),
                         sin_dato_nubes_km2=round((msk & inval[f]).sum() * km2, 2))
            v = msk & ~inval['2026-12-13']; A, B = s1 & v, agua['2026-12-13'] & v; u, i = (A | B).sum(), (A & B).sum()
            fila(comparacion='S1 12/12 vs S2 13/12', zona=zn, recorte=lado, coincidencia_pct=round(100 * i / u, 1) if u else None, a_km2=round(A.sum() * km2, 2),
                 b_km2=round(B.sum() * km2, 2), ambos_km2=round(i * km2, 2), solo_a_km2=round((A & ~B).sum() * km2, 2), solo_b_km2=round((B & ~A).sum() * km2, 2),
                 sin_dato_nubes_km2=round((msk & inval['2026-12-13']).sum() * km2, 2))
    R = pd.DataFrame(filas); R.to_csv(out / 's2_asuncion.csv', index=False)
    return R, usados


def rios(out):
    d = json.load(open(AQUI / 'osm_rios_2026-12-14.json')); lin = {'Jejuí Guazú': [], 'Aguaray Guazú (San Pedro)': []}
    for e in d['elements']:
        n = (e.get('tags', {}).get('name') or ''); gs = [e['geometry']] if e.get('geometry') else [m['geometry'] for m in e.get('members', []) if m.get('geometry')]
        for g in gs:
            if len(g) < 2: continue
            L = LineString([(p['lon'], p['lat']) for p in g])
            if 'Jejuí Guazú' in n: lin['Jejuí Guazú'].append(L)
            elif 'Aguaray' in n and L.bounds[0] > -57.3: lin['Aguaray Guazú (San Pedro)'].append(L)
    a_utm = pyproj.Transformer.from_crs(4326, 32721, always_xy=True).transform; a_geo = pyproj.Transformer.from_crs(32721, 4326, always_xy=True).transform
    franjas = {k: transform(a_geo, transform(a_utm, unary_union(v)).buffer(3000)) for k, v in lin.items()}
    W, S, E, N = unary_union(list(franjas.values())).bounds; paso = 0.0003; nx, ny = int((E - W) / paso) + 1, int((N - S) / paso) + 1
    tr = rasterio.transform.from_bounds(W, S, E, N, nx, ny); bbox = (W, S, E, N)
    g = C.item('jrc-gsw'); perm = np.zeros((ny, nx), bool)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
        with rasterio.open(C.firmar('jrc-gsw', g['assets']['seasonality']['href'])) as s:
            x = np.zeros((ny, nx), 'uint8'); reproject(rasterio.band(s, 1), x, src_transform=s.transform, src_crs=s.crs, dst_crs='EPSG:4326', dst_transform=tr, resampling=Resampling.nearest)
            perm = x == 12
    celda = (paso * 111320) * (paso * 111320 * np.cos(np.radians((N + S) / 2))) / 1e6
    filas = []; usados = {}
    for f in FECHAS:
        m, inv, usados[f] = mosaico(f, bbox, (ny, nx), Resampling.average)
        for k, fr in franjas.items():
            z = rasterize([(mapping(fr), 1)], out_shape=(ny, nx), transform=tr, dtype='uint8').astype(bool)
            w = (m > 0) & ~inv & ~perm & z
            filas.append(dict(rio=k, fecha=f, franja_km2=round(z.sum() * celda, 1), agua_km2=round(w.sum() * celda, 1),
                              sin_dato_nubes_pct=round(100 * (z & inv).sum() / z.sum(), 1)))
    R = pd.DataFrame(filas); R.to_csv(out / 's2_rios.csv', index=False)
    return R, usados


def main(res_s1, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    A, u1 = asuncion(res_s1, out); B, u2 = rios(out)
    json.dump({'asuncion': u1, 'rios': u2}, open(out / 's2_escenas.json', 'w'), indent=1)
    pd.set_option('display.width', 250)
    print(A[A.recorte == 'todo el recorte'].to_string(index=False)); print(A[(A.recorte == 'lado Asunción') & (A.zona == 'todo')].to_string(index=False))
    print(B.to_string(index=False)); print(json.dumps({'asuncion': u1, 'rios': u2}, indent=0)[:1500])


if __name__ == '__main__':
    main(*sys.argv[1:])
